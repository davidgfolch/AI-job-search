import pandas as pd
from commonlib.sql.mysqlUtil import getConnection


class SnapshotsRepository:
    def get_history_stats_df(
        self, start_date: str = None, end_date: str = None
    ) -> pd.DataFrame:
        query = """
            SELECT
                CONVERT(snapshot_at, DATE) as dateCreated,
                SUM(applied) as applied,
                SUM(discarded) as discarded,
                SUM(interview + interview_rh + interview_tech + interview_technical_test) as interview
            FROM job_snapshots
            GROUP BY dateCreated
            ORDER BY dateCreated
        """
        conditions = []
        params = []
        if start_date:
            conditions.append("snapshot_at >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("snapshot_at <= %s")
            params.append(end_date)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_sources_by_date_df(
        self, start_date: str = None, end_date: str = None
    ) -> pd.DataFrame:
        query = """
            SELECT
                date(snapshot_at) as dateCreated,
                count(*) as total,
                COALESCE(web_page, 'Other') as source
            FROM job_snapshots
            GROUP BY dateCreated, COALESCE(web_page, 'Other')
            ORDER BY dateCreated
        """
        conditions = []
        params = []
        if start_date:
            conditions.append("snapshot_at >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("snapshot_at <= %s")
            params.append(end_date)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_sources_by_hour_df(
        self, start_date: str = None, end_date: str = None
    ) -> pd.DataFrame:
        query = """
            SELECT
                HOUR(snapshot_at) AS hour,
                COALESCE(max(web_page), 'Other') as source,
                COUNT(*) AS total
            FROM job_snapshots
            GROUP BY HOUR(snapshot_at), web_page
            ORDER BY web_page, hour
        """
        conditions = []
        params = []
        if start_date:
            conditions.append("snapshot_at >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("snapshot_at <= %s")
            params.append(end_date)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_sources_by_weekday_df(
        self, start_date: str = None, end_date: str = None
    ) -> pd.DataFrame:
        query = """
            SELECT
                DAYOFWEEK(snapshot_at) AS weekday,
                COALESCE(web_page, 'Other') AS source,
                COUNT(*) AS total
            FROM job_snapshots
            GROUP BY weekday, COALESCE(web_page, 'Other')
            ORDER BY weekday, source
        """
        conditions = []
        params = []
        if start_date:
            conditions.append("snapshot_at >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("snapshot_at <= %s")
            params.append(end_date)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()

    def get_snapshot_count_by_reason(self) -> pd.DataFrame:
        query = """
            SELECT snapshot_reason, COUNT(*) as count
            FROM job_snapshots
            GROUP BY snapshot_reason
            ORDER BY count DESC
        """
        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx)
        finally:
            cnx.close()

    def get_snapshot_count_by_platform(self) -> pd.DataFrame:
        query = """
            SELECT platform, COUNT(*) as count
            FROM job_snapshots
            GROUP BY platform
            ORDER BY count DESC
        """
        cnx = getConnection()
        try:
            return pd.read_sql(query, cnx)
        finally:
            cnx.close()

    def get_skill_demand_rows(self, start_date: str = None, end_date: str = None) -> list[dict]:
        query = "SELECT id, required_technologies, optional_technologies FROM job_snapshots"
        conditions = []
        params = []
        if start_date:
            conditions.append("original_created_at >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("original_created_at <= %s")
            params.append(end_date)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        cnx = getConnection()
        try:
            df = pd.read_sql(query, cnx, params=params)
        finally:
            cnx.close()
        return df.where(pd.notnull(df), None).to_dict(orient='records')
