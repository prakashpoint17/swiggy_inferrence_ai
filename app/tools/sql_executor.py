
from sqlalchemy import text

from app.database.connection import engine
from app.tools.sql_validator import validate_sql

# Maximum query execution time: 10 seconds
QUERY_TIMEOUT_MS = 10000


def execute_sql(sql: str, schema: dict):
    """Validate and execute a read-only SQL query with timeout."""

    safe_sql = validate_sql(sql, schema)

    with engine.connect() as connection:

        # Configure MySQL session execution timeout.
        connection.execute(
            text(
                f"SET SESSION MAX_EXECUTION_TIME = {QUERY_TIMEOUT_MS}"
            )
        )

        result = connection.execute(text(safe_sql))

        columns = list(result.keys())
        rows = result.fetchall()

    return {
        "columns": columns,
        "rows": [dict(zip(columns, row)) for row in rows],
        "row_count": len(rows)
    }
