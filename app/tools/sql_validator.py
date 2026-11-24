
import re

from sqlalchemy import schema
import sqlglot
from sqlglot import exp


# Configuration
MAX_ROWS = 100

DANGEROUS_FUNCTIONS = {
    "LOAD_FILE",
    "SLEEP",
    "BENCHMARK",
    "GET_LOCK",
    "RELEASE_LOCK",
}


def extract_sql(response: str) -> str:
    """Extract SQL from Gemini's response."""

    match = re.search(
        r"```(?:sql)?\s*(.*?)```",
        response,
        re.IGNORECASE | re.DOTALL
    )

    if match:
        return match.group(1).strip()

    return response.strip()



def block_dangerous_functions(statement: exp.Query) -> exp.Query:
    """Block potentially dangerous SQL functions."""

    for func in statement.find_all(exp.Func):

        # Check both the actual function name and SQLGlot expression name.
        function_names = {
            func.name.upper(),
            func.sql_name().upper(),
        }

        for function_name in function_names:
            if function_name in DANGEROUS_FUNCTIONS:
                raise ValueError(
                    f"Use of dangerous function '{function_name}' is not allowed."
                )

    return statement



def enforce_row_limit(statement: exp.Query) -> exp.Query:
    """Enforce a maximum result row limit."""

    limit = statement.args.get("limit")

    # Add LIMIT when it is missing.
    if limit is None:
        return statement.limit(MAX_ROWS)

    # Get the existing LIMIT expression.
    limit_value = limit.expression

    # Accept only numeric LIMIT values.
    if isinstance(limit_value, exp.Literal) and limit_value.is_int:

        current_limit = int(limit_value.this)

        if current_limit > MAX_ROWS:
            statement = statement.limit(MAX_ROWS)

    else:
        raise ValueError(
            "Only numeric LIMIT values are allowed."
        )

    return statement


def validate_sql(sql: str, schema: dict = None) -> str:
    """Validate SQL and allow only safe read-only queries."""

    sql = extract_sql(sql)

    if not sql:
        raise ValueError("SQL query is empty.")

    # Parse SQL using MySQL dialect.
    try:
        statements = sqlglot.parse(sql, read="mysql")

    except sqlglot.errors.ParseError as error:
        raise ValueError(f"Invalid SQL syntax: {error}")

    # Remove empty statements.
    statements = [
        statement for statement in statements
        if statement is not None
    ]

    # Allow only one SQL statement.
    if len(statements) != 1:
        raise ValueError("Only one SQL statement is allowed.")

    statement = statements[0]

    # Allow only SELECT-based queries.
    if not isinstance(statement, exp.Query):
        raise ValueError("Only SELECT queries are allowed.")

    # Block SELECT INTO operations.
    if statement.find(exp.Into):
        raise ValueError("SELECT INTO is not allowed.")

    # Block locking queries.
    if statement.find(exp.Lock):
        raise ValueError("Locking queries are not allowed.")

    # Block dangerous functions.
    statement = block_dangerous_functions(statement)
    
    if schema:
        statement = validate_schema_references(statement, schema)

    # Enforce maximum result rows.
    statement = enforce_row_limit(statement)

    # Return normalized MySQL SQL.
    return statement.sql(dialect="mysql")


def validate_schema_references(
    statement: exp.Query,
    schema: dict
) -> exp.Query:
    """Validate table and column references, including table aliases."""

    valid_tables = {
        table.lower(): {
            column["name"].lower()
            for column in details["columns"]
        }
        for table, details in schema.items()
    }

    # Map table aliases to their actual table names.
    table_aliases = {}

    for table in statement.find_all(exp.Table):
        table_name = table.name.lower()

        if table_name not in valid_tables:
            raise ValueError(f"Unknown table: {table.name}")

        alias = table.alias

        if alias:
            table_aliases[alias.lower()] = table_name

        # Actual table name also works as a qualifier.
        table_aliases[table_name] = table_name

    # Validate column references.
    for column in statement.find_all(exp.Column):

        if column.is_star:
            continue

        column_name = column.name.lower()

        if column.table:
            reference = column.table.lower()

            # Resolve alias to actual table.
            table_name = table_aliases.get(reference)

            if not table_name:
                raise ValueError(f"Unknown table or alias: {reference}")

            if column_name not in valid_tables[table_name]:
                raise ValueError(
                    f"Unknown column '{column.name}' "
                    f"in table '{table_name}'"
                )

    return statement
