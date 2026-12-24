import re
import pandas as pd
from commonlib.sql.mysqlUtil import getConnection


class StatisticsRepository:
    def _apply_date_filter(self, query: str, start_date: str = None, end_date: str = None) -> tuple[str, list]:
        conditions = []
        params = []
        if start_date:
            conditions.append("created >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("created <= %s")
            params.append(end_date)

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)

            # Find GROUP BY case-insensitively
            match = re.search(r"\s+group\s+by\s+", query, re.IGNORECASE)
            if match:
                start_idx = match.start()
                query = query[:start_idx] + where_clause + query[start_idx:]
            else:
                query += where_clause

        return query, params

    def get_history_stats_df(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        query = """
            SELECT
                CONVERT(created, DATE) as dateCreated,
                SUM(applied) as applied,
                SUM(discarded) as discarded,
                SUM(interview + interview_rh + interview_tech + interview_technical_test) as interview
            FROM jobs
            GROUP BY dateCreated
            ORDER BY dateCreated
        """
        query, params = self._apply_date_filter(query, start_date, end_date)
        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_sources_by_date_df(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        if not start_date or not end_date:
            query = """
                SELECT
                    date(created) as dateCreated,
                    count(*) as total,
                    COALESCE(web_page, 'Other') as source
                FROM jobs
                GROUP BY dateCreated, COALESCE(web_page, 'Other')
                ORDER BY dateCreated
            """
            params = []
        else:
            query = """
                WITH RECURSIVE date_range AS (
                    SELECT CAST(%s AS DATE) as dateCreated
                    UNION ALL
                    SELECT DATE_ADD(dateCreated, INTERVAL 1 DAY) FROM date_range WHERE dateCreated < CAST(%s AS DATE)
                ),
                job_counts AS (
                    SELECT date(created) as dateCreated, COALESCE(web_page, 'Other') as source, COUNT(*) as total
                    FROM jobs
                    WHERE created >= %s AND created <= %s
                    GROUP BY dateCreated, COALESCE(web_page, 'Other')
                )
                SELECT
                    d.dateCreated,
                    COALESCE(j.source, 'Other') as source,
                    COALESCE(j.total, 0) as total
                FROM date_range d
                LEFT JOIN job_counts j ON d.dateCreated = j.dateCreated
                ORDER BY d.dateCreated
            """
            params = [start_date, end_date, start_date, end_date + " 23:59:59"]
        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_sources_by_hour_df(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        query = """
            SELECT
                HOUR(created) AS hour,
                COALESCE(web_page, 'Other') as source,
                COUNT(*) AS total
            FROM jobs
            GROUP BY HOUR(created), COALESCE(web_page, 'Other')
            ORDER BY source, hour
        """
        query, params = self._apply_date_filter(query, start_date, end_date)
        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_sources_by_weekday_df(self, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        query = """
            SELECT
                DAYOFWEEK(created) AS weekday,
                COALESCE(web_page, 'Other') AS source,
                COUNT(*) AS total
            FROM jobs
            GROUP BY weekday, COALESCE(web_page, 'Other')
            ORDER BY weekday, source
        """
        query, params = self._apply_date_filter(query, start_date, end_date)
        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_skill_demand_rows(self, start_date: str = None, end_date: str = None) -> list[dict]:
        query = "SELECT id, required_technologies, optional_technologies FROM jobs"
        query, params = self._apply_date_filter(query, start_date, end_date)
        cnx = getConnection()
        try:
            df = pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()
        return df.where(pd.notnull(df), None).to_dict(orient='records')
