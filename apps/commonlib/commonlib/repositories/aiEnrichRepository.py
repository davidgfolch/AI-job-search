from commonlib.sql.mysqlUtil import MysqlUtil
from commonlib.sql.filter_config_selector import FilterConfigSelector
from commonlib.sqlUtil import emptyToNone, maxLen, updateFieldsQuery

from commonlib.ai.ai_helpers import MAX_AI_ENRICH_ERROR_LEN, RETRY_ERROR_PREFIX, TOO_LONG_CONTEXT_REASON
from commonlib.company.company_normalizer import UNSPECIFIED_COMPANY
from commonlib.findLastDuplicated import find_last_duplicated
from commonlib.modality_extractor import modalities_to_db
from commonlib.observability import get_logger
from commonlib.skill.skill_names import is_auto_registerable_skill_name, split_skill_names

logger = get_logger("commonlib.repositories.aiEnrichRepository")
REGISTER_INFERRED_SKILL_QUERY = "INSERT IGNORE INTO job_skills (name, ai_enriched, verified) VALUES (%s, 0, 0)"

class AiEnrichRepository:
    PENDING_ENRICHMENT_QUERY = """SELECT id 
                   FROM jobs
                   WHERE (ai_enriched IS NULL OR not ai_enriched) and
                   (ai_enrich_error IS NULL OR ai_enrich_error = '') and
                   not (COALESCE(ignored,0) or COALESCE(discarded,0) or COALESCE(closed,0))
                   ORDER BY created desc"""

    def __init__(self, mysql: MysqlUtil):
        self.mysql = mysql
        self._job_configs: dict[int, str] = {}

    # Enrichment Queries
    def count_pending_enrichment(self) -> int:
        query = """SELECT count(id) 
                   FROM jobs
                   WHERE (ai_enriched IS NULL OR not ai_enriched) and
                   (ai_enrich_error IS NULL OR ai_enrich_error = '') and
                   not (COALESCE(ignored,0) or COALESCE(discarded,0) or COALESCE(closed,0))
                   ORDER BY created desc"""
        return self.mysql.count(query)

    def iter_pending_enrichment_batches(self):
        """Yield pending job-id batches, watched filter-configuration matches first.

        The first watched configuration is drained until it yields nothing; every later
        one is drained one job at a time, always re-checking the earlier configurations.
        Once every configuration is exhausted the remaining pending jobs are yielded in
        `created desc` in chunks of 10.
        """
        selector = FilterConfigSelector(self.mysql)
        self._job_configs = selector.job_configs
        for _, ids in selector.iter_batches():
            yield ids
        while True:
            rows = self.mysql.fetchAll(f"{self.PENDING_ENRICHMENT_QUERY} LIMIT %s", (10,))
            ids = [row[0] for row in (rows or [])]
            if not ids:
                break
            yield ids

    def config_for_job(self, id: int) -> str | None:
        """Name of the watched configuration that prioritised this job, if any."""
        return self._job_configs.get(id)
        
    def get_job_to_enrich(self, id: int):
        from commonlib.sql.filter_config_selector import FilterConfigSelector
        selector = FilterConfigSelector(self.mysql)
        configs = selector.load_configs()
        fc_totals = [{"config": config["name"], "matched": len(selector.match_ids(config["filters"]))} for config in configs] if configs else []
        logger.info("job.filter_config", job_id=id, config=self._job_configs.get(id) or "NONE", fc_totals=fc_totals)
        query = """
            SELECT id, title, markdown, company, salary, location
            FROM jobs
            WHERE id=%s and (ai_enriched IS NULL OR not ai_enriched)
            and (ai_enrich_error IS NULL OR ai_enrich_error = '')
            and not (COALESCE(ignored,0) or COALESCE(discarded,0) or COALESCE(closed,0))
            ORDER BY created desc"""
        return self.mysql.fetchOne(query, id)

    def get_enrichment_error_id_retry(self) -> int | None:
        query = f"""
            SELECT id FROM jobs 
            WHERE ai_enrich_error IS NOT NULL AND ai_enrich_error != '' 
            AND ai_enrich_error NOT LIKE '{RETRY_ERROR_PREFIX}%'
            AND ai_enrich_error != '{TOO_LONG_CONTEXT_REASON}'
            AND created > DATE_SUB(NOW(), INTERVAL 2 DAY)
            ORDER BY created DESC LIMIT 1"""
        rows = self.mysql.fetchAll(query)
        return rows[0][0] if rows else None

    def get_job_to_retry(self, id: int):
        query = """
            SELECT id, title, markdown, company, salary, location
            FROM jobs
            WHERE id=%s"""
        return self.mysql.fetchOne(query, id)

    def update_enrichment(self, id: int, salary, required_tech, optional_tech, modality, hybrid_info):
        """Save enrichment: salary/modality/hybrid_info are assigned directly so grounding can clear stale bad values;
        technologies keep COALESCE because they are merged or may be unavailable."""
        query = """
            UPDATE jobs SET
                salary=%s,
                required_technologies=COALESCE(%s, required_technologies),
                optional_technologies=COALESCE(%s, optional_technologies),
                modality=%s,
                hybrid_info=%s,
                ai_enriched=1,
                ai_enrich_error=NULL
            WHERE id=%s"""
        params = maxLen(emptyToNone(
                        (salary,
                         required_tech,
                         optional_tech,
                         modalities_to_db(modality),
                         hybrid_info,
                         id)),
                        (200, 1000, 1000, 32, 500, None))
        self.mysql.updateFromAI(query, params)

    def register_inferred_skills(self, technologies) -> int:
        """Insert inferred technologies into `job_skills` as unverified rows when they do not exist yet."""
        added = 0
        for name in split_skill_names(technologies):
            if not is_auto_registerable_skill_name(name):
                continue
            if self.mysql.executeAndCommit(REGISTER_INFERRED_SKILL_QUERY, (name,)) > 0:
                added += 1
        return added

    def update_enrichment_error(self, id: int, error_msg: str, is_enrichment: bool):
        error_msg = error_msg[:MAX_AI_ENRICH_ERROR_LEN]
        fields = {'ai_enrich_error': error_msg, 'ai_enriched': False} if is_enrichment else {'cv_match_percentage': -1}
        query, params = updateFieldsQuery([id], fields)
        return self.mysql.executeAndCommit(query, params)

    def skip_enrichment(self, id: int, reason: str = TOO_LONG_CONTEXT_REASON) -> int:
        """Mark the job enriched without calling the model, so it leaves the pending queue for good."""
        fields = {'ai_enriched': True, 'ai_enrich_error': reason[:MAX_AI_ENRICH_ERROR_LEN]}
        query, params = updateFieldsQuery([id], fields)
        return self.mysql.executeAndCommit(query, params)

    def update_unspecified_company(self, id: int, company: str) -> None:
        """Fills the company of a job saved as unspecified, never overwriting an already known company."""
        query = f"""UPDATE jobs SET company=%s
                    WHERE id=%s AND (company IS NULL OR TRIM(company)='' OR LOWER(TRIM(company))='{UNSPECIFIED_COMPANY}')"""
        params = maxLen(emptyToNone((company, id)), (200, None))
        self.mysql.updateFromAI(query, params)

    def refresh_duplicated_of(self, id: int, title: str, company: str) -> None:
        """Re-runs duplicate detection once the company is known, never overwriting an existing link."""
        duplicated_id = find_last_duplicated(self.mysql, title, company, exclude_id=id)
        if not duplicated_id:
            return
        query = "UPDATE jobs SET duplicated_id=%s WHERE id=%s AND duplicated_id IS NULL"
        self.mysql.updateFromAI(query, (duplicated_id, id))

    # CV Match Queries
    def count_pending_cv_match(self) -> int:
        query = """SELECT count(id) 
                   FROM jobs
                   WHERE cv_match_percentage is null and not (COALESCE(ignored,0) or COALESCE(discarded,0) or COALESCE(closed,0))
                   ORDER BY created desc"""
        return self.mysql.count(query)

    def get_pending_cv_match_ids(self, limit: int) -> list[int]:
        query = f"""SELECT id 
                   FROM jobs
                   WHERE cv_match_percentage is null and not (COALESCE(ignored,0) or COALESCE(discarded,0) or COALESCE(closed,0))
                   ORDER BY created desc LIMIT {limit}"""
        return [row[0] for row in self.mysql.fetchAll(query)]

    def get_job_to_match_cv(self, id: int):
        query = """
            SELECT id, title, markdown, company
            FROM jobs
            WHERE id=%s and cv_match_percentage is null and not (COALESCE(ignored,0) or COALESCE(discarded,0) or COALESCE(closed,0))
            ORDER BY created desc 
            """
        return self.mysql.fetchOne(query, id)

    def update_cv_match(self, id: int, percentage: int | None):
        query = """UPDATE jobs SET cv_match_percentage=%s WHERE id=%s"""
        params = maxLen(emptyToNone((percentage, id)), (None, None))
        self.mysql.updateFromAI(query, params)
