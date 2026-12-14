"""Generate and safely execute read-only PostgreSQL queries from questions.

Optional dependencies: ``pip install sqlglot openai``.
Configuration: the key file at ``config.OPENAI_API_KEY_FILE_PATH``,
``config.PSYCOPG_QUERY_ONLY_CONNECTION_INFO``, and optional ``NLQ_MODEL``.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable

import psycopg
from core import config
from psycopg import rows

MAX_ROWS = 100
STATEMENT_TIMEOUT_MS = 5_000
API_TIMEOUT_SECONDS = 30
DATABASE_CONNECT_TIMEOUT_SECONDS = 5
DEFAULT_MODEL = "gpt-4.1-mini"

SCHEMA_CONTEXT = """
Existing PostgreSQL schema in public:
- movies(movie_id, title, release_year, summary, country_code, source,
  external_id, embedding)
- genres(genre_id, genre_name)
- movie_genres(movie_id, genre_id)
- people(person_id, name, born, died)
- credits(movie_id, person_id, role)
- countries(country_code, country_name, continent)
- users(user_id, user_name)
- user_feedback(user_id, movie_id, liked)

Relationships: movie_genres.movie_id -> movies.movie_id;
movie_genres.genre_id -> genres.genre_id; credits.movie_id -> movies.movie_id;
credits.person_id -> people.person_id; movies.country_code -> countries.country_code;
user_feedback.movie_id -> movies.movie_id; user_feedback.user_id -> users.user_id.
There are no declared foreign keys, so use these documented relationships when
joining. credits.role is 'A' for actor and 'D' for director. Movie country is
stored as a country code. Recommendations use average cosine similarity to
liked and disliked movie embeddings, with score = pos_factor * pos_sim -
neg_factor * neg_sim; the standard factors are 1.0 and 0.5. The cold-start
fallback ranks movies by smoothed global like rate.
""".strip()

SYSTEM_PROMPT = f"""You are a PostgreSQL SQL query generator. Generate PostgreSQL-compatible
SQL only as the sql field in the requested JSON object. Generate one read-only
SELECT query. WITH is allowed only when every CTE is read-only. Never generate
INSERT, UPDATE, DELETE, MERGE, DROP, ALTER, CREATE, TRUNCATE, SELECT INTO,
row-locking clauses, or any other data-changing statement. Use only the public
tables and columns listed below and their documented relationships. Do not
invent tables, columns, relationships, or constraints. Respect the documented
business conventions. When LIMIT is used for a ranking, add deterministic
ordering. If the request cannot reasonably be translated using this schema,
return status=error and sql=null. Never claim that a query has been executed.

Return exactly a JSON object with either:
{{"status":"success","sql":"SELECT ...","explanation":"Brief explanation."}}
or
{{"status":"error","sql":null,"explanation":"Brief reason."}}

Database schema context (include this in every independent request):
{SCHEMA_CONTEXT}
"""

TABLE_COLUMNS: dict[str, set[str]] = {
    "movies": {
        "movie_id",
        "title",
        "release_year",
        "summary",
        "country_code",
        "source",
        "external_id",
        "embedding",
    },
    "genres": {"genre_id", "genre_name"},
    "movie_genres": {"movie_id", "genre_id"},
    "people": {"person_id", "name", "born", "died"},
    "credits": {"movie_id", "person_id", "role"},
    "countries": {"country_code", "country_name", "continent"},
    "users": {"user_id", "user_name"},
    "user_feedback": {"user_id", "movie_id", "liked"},
}

# SQL functions are denied by default. These built-ins are deterministic or
# read-only and commonly needed for filtering and aggregation.
SAFE_FUNCTIONS = {
    "abs",
    "avg",
    "btrim",
    "cast",
    "ceil",
    "ceiling",
    "coalesce",
    "concat",
    "count",
    "date_part",
    "date_trunc",
    "extract",
    "floor",
    "greatest",
    "least",
    "length",
    "lower",
    "max",
    "min",
    "nullif",
    "round",
    "substring",
    "sum",
    "trim",
    "upper",
}

SYSTEM_RETRY_PROMPT = """Correct the previous PostgreSQL query using the same schema and
read-only restrictions. Return the same JSON format. Do not claim execution.
"""


class SQLValidationError(ValueError):
    """The generated SQL could not be proven safe and in scope."""


def _error_result(
    question: str,
    category: str,
    message: str,
    *,
    sql_text: str | None = None,
    explanation: str = "",
) -> dict[str, Any]:
    return {
        "question": question,
        "status": "error",
        "sql": sql_text,
        "explanation": explanation,
        "results": None,
        "error": {"category": category, "message": message},
    }


def _api_key_path() -> Path:
    """Resolve the configured key path relative to the Project2 directory."""
    path = Path(config.OPENAI_API_KEY_FILE_PATH).expanduser()
    if not path.is_absolute():
        path = Path(__file__).resolve().parent / path
    return path


def _read_api_key() -> str:
    path = _api_key_path()
    if not path.is_file():
        raise RuntimeError(
            f"OpenAI API key file not found: {path}. Create this file and put "
            "your OpenAI API key in it."
        )
    api_key = path.read_text(encoding="utf-8").strip()
    if not api_key:
        raise RuntimeError(
            f"OpenAI API key file is empty: {path}. Add your OpenAI API key."
        )
    return api_key


def _openai_client() -> Any:
    api_key = _read_api_key()
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError(
            "Missing OpenAI SDK. Install it with: pip install openai"
        ) from exc
    return OpenAI(api_key=api_key, timeout=API_TIMEOUT_SECONDS, max_retries=0)


def _request_generation(
    question: str,
    *,
    previous_sql: str | None = None,
    database_error: str | None = None,
) -> dict[str, Any]:
    """Request structured JSON from the LLM; the model never gets DB access."""
    client = _openai_client()
    from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAIError

    prompt = f"User question:\n{question}"
    system_prompt = SYSTEM_PROMPT
    if previous_sql is not None:
        system_prompt += "\n\n" + SYSTEM_RETRY_PROMPT
        prompt += (
            f"\n\nPrevious generated SQL:\n{previous_sql}"
            f"\n\nSanitized PostgreSQL error:\n{database_error}"
        )
    try:
        response = client.chat.completions.create(
            model=os.environ.get("NLQ_MODEL", DEFAULT_MODEL),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except APITimeoutError as exc:
        raise TimeoutError("LLM request timed out.") from exc
    except (APIConnectionError, APIStatusError, OpenAIError) as exc:
        raise RuntimeError(f"LLM API request failed ({type(exc).__name__}).") from exc

    try:
        raw = response.choices[0].message.content
        payload = json.loads(raw or "")
    except (AttributeError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("The LLM returned invalid or empty JSON.") from exc

    if not isinstance(payload, dict):
        raise ValueError("The LLM JSON response must be an object.")
    if set(payload) != {"status", "sql", "explanation"}:
        raise ValueError(
            "The LLM response must contain exactly status, sql, and explanation."
        )
    status = payload.get("status")
    explanation = payload.get("explanation")
    sql_text = payload.get("sql")
    if status not in {"success", "error"} or not isinstance(explanation, str):
        raise ValueError(
            "The LLM response is missing valid status or explanation fields."
        )
    if status == "error":
        if sql_text is not None:
            raise ValueError("An error response must set sql to null.")
    elif not isinstance(sql_text, str) or not sql_text.strip():
        raise ValueError(
            "A successful LLM response must contain a non-empty SQL string."
        )
    return {"status": status, "sql": sql_text, "explanation": explanation.strip()}


def _source_columns(source: Any, exp: Any) -> set[str] | None:
    """Return known output columns for a table or derived SELECT scope."""
    if isinstance(source, exp.Table):
        table_name = source.name.lower()
        return TABLE_COLUMNS.get(table_name)
    selections = getattr(source, "expression", None)
    if not isinstance(selections, exp.Select):
        return None
    names: set[str] = set()
    for item in selections.expressions:
        if isinstance(item, exp.Star) or item.find(exp.Star):
            return None
        alias = item.alias_or_name
        if not alias:
            return None
        names.add(alias.lower())
    return names


def _validate_sql(sql_text: str) -> str:
    """Parse and conservatively validate one read-only query using SQLGlot."""
    try:
        import sqlglot
        from sqlglot import exp
        from sqlglot.errors import ParseError
        from sqlglot.optimizer.scope import traverse_scope
    except ImportError as exc:
        raise SQLValidationError(
            "Missing SQLGlot. Install it with: pip install sqlglot"
        ) from exc

    try:
        statements = sqlglot.parse(sql_text, read="postgres")
    except ParseError as exc:
        raise SQLValidationError("SQL could not be parsed as PostgreSQL.") from exc
    if len(statements) != 1 or statements[0] is None:
        raise SQLValidationError("Exactly one SQL statement is required.")
    tree = statements[0]
    allowed_roots = (exp.Select, exp.Union, exp.Intersect, exp.Except)
    if not isinstance(tree, allowed_roots):
        raise SQLValidationError(
            "Only SELECT queries and read-only WITH queries are allowed."
        )

    forbidden_names = {
        "Alter",
        "Attach",
        "Command",
        "Commit",
        "Copy",
        "Create",
        "Delete",
        "Detach",
        "Drop",
        "Execute",
        "Grant",
        "Insert",
        "Into",
        "Lock",
        "Merge",
        "Pragma",
        "Revoke",
        "Rollback",
        "Set",
        "Transaction",
        "TruncateTable",
        "Update",
        "Use",
    }
    for node in tree.walk():
        if type(node).__name__ in forbidden_names:
            raise SQLValidationError(
                f"Unsupported or unsafe SQL construct: {type(node).__name__}."
            )
        if isinstance(node, exp.Func):
            is_anonymous = isinstance(node, exp.Anonymous)
            function_name = (
                node.name.lower() if is_anonymous else node.sql_name().lower()
            )
            if is_anonymous and isinstance(node.parent, exp.Dot):
                raise SQLValidationError("Schema-qualified functions are not allowed.")
            if function_name not in SAFE_FUNCTIONS and not (
                isinstance(node, exp.Condition) and not is_anonymous
            ):
                raise SQLValidationError(
                    f"SQL function is not allowed: {function_name}."
                )
        if isinstance(node, exp.Placeholder):
            raise SQLValidationError(
                "Query parameters are not accepted from generated SQL."
            )
        if isinstance(node, exp.Table) and (
            node.catalog or (node.db and node.db.lower() != "public")
        ):
            raise SQLValidationError("Only tables in the public schema are allowed.")

    allowed_table_seen = False
    try:
        scopes = list(traverse_scope(tree))
    except Exception as exc:
        raise SQLValidationError("Query scope could not be validated safely.") from exc
    if not scopes:
        raise SQLValidationError("Query scope could not be validated safely.")

    for scope in scopes:
        sources = scope.sources
        for alias, source in sources.items():
            if isinstance(source, exp.Table):
                name = source.name.lower()
                if name not in TABLE_COLUMNS:
                    raise SQLValidationError(
                        f"Table is outside the allowed schema: {name}."
                    )
                allowed_table_seen = True
            elif not hasattr(source, "expression"):
                raise SQLValidationError(
                    "Table functions and unknown query sources are not allowed."
                )

        source_aliases = {str(alias).lower(): src for alias, src in sources.items()}
        for column in scope.columns:
            name = column.name.lower()
            if name == "*":
                continue
            qualifier = column.table.lower() if column.table else ""
            if qualifier:
                source = source_aliases.get(qualifier)
                if source is None:
                    # A correlated reference is conservatively rejected.
                    raise SQLValidationError(
                        f"Unknown or out-of-scope table alias: {qualifier}."
                    )
                columns = _source_columns(source, exp)
                if columns is None or name not in columns:
                    raise SQLValidationError(
                        f"Unknown or unverifiable column: {qualifier}.{name}."
                    )
            else:
                matches = 0
                unknown_derived_source = False
                for source in sources.values():
                    columns = _source_columns(source, exp)
                    if columns is None:
                        unknown_derived_source = True
                    elif name in columns:
                        matches += 1
                if matches != 1:
                    reason = "ambiguous" if matches > 1 else "unknown"
                    if unknown_derived_source:
                        reason = "unverifiable"
                    raise SQLValidationError(f"Unqualified column is {reason}: {name}.")

    if not allowed_table_seen:
        raise SQLValidationError(
            "The query must read at least one allowed application table."
        )

    return tree.sql(dialect="postgres")


def _safe_database_error(exc: psycopg.Error) -> tuple[str, str, bool]:
    """Return category, minimal retry message, and whether correction is allowed."""
    state = getattr(exc, "sqlstate", None)
    if state == "57014":
        return "query_timeout", "Query exceeded the 5-second statement timeout.", False
    if isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError)):
        return "database_connection", "Database connection failed.", False
    if state == "42501":
        return (
            "permission_denied",
            "Database permission denied (SQLSTATE 42501).",
            False,
        )
    retryable_states = {"42601", "42703", "42702", "42P01", "42804", "42883", "42P10"}
    if state in retryable_states:
        primary = (
            getattr(getattr(exc, "diag", None), "message_primary", None)
            or "SQL execution error"
        )
        primary = re.sub(r"[\r\n\x00]+", " ", str(primary))[:240]
        primary = re.sub(r"'[^']*'", "'…'", primary)
        return "query_error", f"PostgreSQL error (SQLSTATE {state}): {primary}", True
    if state and state.startswith("08"):
        return "database_connection", "Database connection failed.", False
    return "database_error", "The database rejected the query.", False


def _execute_read_only(sql_text: str) -> list[dict[str, Any]]:
    """Execute in a read-only transaction and fetch at most MAX_ROWS + 1."""
    with psycopg.connect(
        config.PSYCOPG_QUERY_ONLY_CONNECTION_INFO,
        connect_timeout=DATABASE_CONNECT_TIMEOUT_SECONDS,
    ) as connection:
        with connection.transaction():
            with connection.cursor() as setup_cursor:
                setup_cursor.execute("SET TRANSACTION READ ONLY")
                setup_cursor.execute(
                    f"SET LOCAL statement_timeout = '{STATEMENT_TIMEOUT_MS}ms'"
                )
                setup_cursor.execute("SET LOCAL search_path = pg_catalog, public")
            with connection.cursor(
                name="nlq_read_only", row_factory=rows.tuple_row
            ) as cursor:
                cursor.execute(sql_text)
                description = cursor.description
                if description is None:
                    raise SQLValidationError("The query did not return a result set.")
                column_names = [item.name for item in description]
                fetched = cursor.fetchmany(MAX_ROWS + 1)
                return [dict(zip(column_names, row)) for row in fetched]


def natural_language_query(
    user_question: str,
    *,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Generate, validate, and execute one read-only SQL query.

    Returns question, status, SQL, explanation, results, and structured error
    information. At most one SQL correction request is made for selected
    PostgreSQL syntax/schema errors.
    """
    question = user_question.strip() if isinstance(user_question, str) else ""
    if not question:
        return _error_result("", "input_error", "Please provide a non-empty question.")
    if progress:
        progress("Generating SQL with the LLM (request timeout: 30 seconds)...")
    try:
        generated = _request_generation(question)
    except TimeoutError as exc:
        return _error_result(question, "llm_timeout", str(exc))
    except RuntimeError as exc:
        category = (
            "llm_configuration"
            if "not set" in str(exc) or "Missing" in str(exc)
            else "llm_api"
        )
        return _error_result(question, category, str(exc))
    except ValueError as exc:
        return _error_result(question, "llm_response", str(exc))

    if generated["status"] == "error":
        return {
            "question": question,
            "status": "unprocessable",
            "sql": None,
            "explanation": generated["explanation"],
            "results": None,
            "error": None,
        }

    current_sql = generated["sql"]
    explanation = generated["explanation"]
    for attempt in range(2):
        if progress:
            progress("Validating generated SQL...")
        try:
            validated_sql = _validate_sql(current_sql)
        except SQLValidationError as exc:
            return _error_result(
                question,
                "sql_validation",
                str(exc),
                sql_text=current_sql,
                explanation=explanation,
            )
        try:
            if progress:
                progress("Executing the query in a read-only transaction...")
            result_rows = _execute_read_only(validated_sql)
            truncated = len(result_rows) > MAX_ROWS
            result_rows = result_rows[:MAX_ROWS]
            return {
                "question": question,
                "status": "success",
                "sql": current_sql,
                "explanation": explanation,
                "results": result_rows,
                "truncated": truncated,
                "error": None,
            }
        except psycopg.Error as exc:
            category, safe_message, can_retry = _safe_database_error(exc)
            if attempt == 0 and can_retry:
                try:
                    if progress:
                        progress("Asking the LLM for one SQL correction...")
                    correction = _request_generation(
                        question,
                        previous_sql=current_sql,
                        database_error=safe_message,
                    )
                except (RuntimeError, TimeoutError, ValueError) as llm_exc:
                    error_category = (
                        "llm_timeout"
                        if isinstance(llm_exc, TimeoutError)
                        else "sql_correction"
                    )
                    return _error_result(
                        question,
                        error_category,
                        str(llm_exc),
                        sql_text=current_sql,
                        explanation=explanation,
                    )
                if correction["status"] == "error":
                    return _error_result(
                        question,
                        "sql_correction",
                        correction["explanation"],
                        sql_text=current_sql,
                        explanation=explanation,
                    )
                current_sql = correction["sql"]
                explanation = correction["explanation"]
                continue
            return _error_result(
                question,
                category,
                safe_message,
                sql_text=current_sql,
                explanation=explanation,
            )
        except SQLValidationError as exc:
            return _error_result(
                question,
                "sql_validation",
                str(exc),
                sql_text=current_sql,
                explanation=explanation,
            )
        except Exception as exc:
            return _error_result(
                question,
                "database_connection" if isinstance(exc, OSError) else "database_error",
                "Could not connect to or execute the query against PostgreSQL.",
                sql_text=current_sql,
                explanation=explanation,
            )

    return _error_result(
        question, "database_error", "Query execution failed.", sql_text=current_sql
    )


def main() -> int:
    """Prompt for a question and run one read-only database query."""
    try:
        _read_api_key()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        question = input("Ask a question about the movie database: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("No question was provided.", file=sys.stderr)
        return 2
    if not question:
        print("Please enter a natural-language question.", file=sys.stderr)
        return 2

    result = natural_language_query(
        question,
        progress=lambda message: print(message, flush=True),
    )
    print(f"Question: {result['question']}")
    print(f"Status: {result['status']}")
    if result.get("explanation"):
        print(f"Explanation: {result['explanation']}")
    if result.get("sql"):
        print("Generated SQL:")
        print(result["sql"])
    if result.get("results") is not None:
        print("Results:")
        print(json.dumps(result["results"], indent=2, ensure_ascii=False, default=str))
        if result.get("truncated"):
            print(f"Showing the first {MAX_ROWS} rows.")
    if result.get("error"):
        print(
            f"Error ({result['error']['category']}): {result['error']['message']}",
            file=sys.stderr,
        )
    return 0 if result["status"] in {"success", "unprocessable"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
