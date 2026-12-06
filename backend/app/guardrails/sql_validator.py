"""Accept a deliberately small reporting dialect and render canonical PostgreSQL."""

from app.domain.errors import UnsafeSQLError
from sqlglot import exp, parse
from sqlglot.errors import ParseError

TABLES = set(
    "orders order_items order_reviews order_payments customers products sellers geolocation product_category_translation".split()
)
FUNCTIONS = set(
    "COUNT AVG SUM MIN MAX ROUND ABS COALESCE CAST EXTRACT DATE_TRUNC TIMESTAMP_TRUNC NULLIF LOWER UPPER DATEDIFF".split()
)
SENSITIVE = {
    "customer_id",
    "customer_unique_id",
    "order_id",
    "seller_id",
    "review_id",
    "customer_zip_code_prefix",
    "seller_zip_code_prefix",
    "geolocation_zip_code_prefix",
    "geolocation_lat",
    "geolocation_lng",
    "review_comment_message",
    "review_comment_title",
}


def validate(sql: str) -> str:
    try:
        statements = parse(sql, read="postgres")
    except ParseError as error:
        raise UnsafeSQLError("Invalid SQL syntax") from error
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise UnsafeSQLError("Only one SELECT is supported")
    query = statements[0]
    tables = list(query.find_all(exp.Table))
    if not tables or any(t.name not in TABLES or t.db not in ("", "shop") or t.catalog for t in tables):
        raise UnsafeSQLError("Use only approved shop tables")
    aliases = {t.alias_or_name for t in tables}
    if any(t.alias_column_names for t in tables):
        raise UnsafeSQLError("Table column alias lists are unsupported")
    for table in tables:
        table.set("db", exp.to_identifier("shop"))
    for node in query.walk():
        if isinstance(
            node,
            (
                exp.Into,
                exp.Lock,
                exp.With,
                exp.Subquery,
                exp.Dot,
                exp.Window,
                exp.Offset,
                exp.Collate,
                exp.Parameter,
            ),
        ):
            raise UnsafeSQLError("Unsupported reporting expression")
        if isinstance(node, exp.Func) and node.sql_name() not in FUNCTIONS:
            raise UnsafeSQLError("Unsupported reporting function")
        if isinstance(node, exp.Cast) and node.to.sql(dialect="postgres").upper() not in {
            "DATE",
            "TIMESTAMP",
            "DECIMAL",
            "INT",
            "BIGINT",
            "DOUBLE PRECISION",
            "REAL",
        }:
            raise UnsafeSQLError("Unsupported cast")
        if isinstance(node, exp.Star) and not isinstance(node.parent, exp.Count):
            raise UnsafeSQLError("Name the requested columns")
        if isinstance(node, exp.Column):
            if (
                node.name in aliases
                or node.name in {"ctid", "tableoid", "xmin", "xmax", "cmin", "cmax"}
                or node.db
                or node.catalog
            ):
                raise UnsafeSQLError("Unsupported column")
            if node.name.lower() in SENSITIVE:
                parent = node.parent
                if isinstance(parent, exp.Count) or (
                    isinstance(parent, exp.Distinct) and isinstance(parent.parent, exp.Count)
                ):
                    continue
                if not (
                    isinstance(parent, exp.EQ)
                    and isinstance(parent.left, exp.Column)
                    and isinstance(parent.right, exp.Column)
                    and parent.left.name == parent.right.name
                    and isinstance(parent.parent, exp.Join)
                ):
                    raise UnsafeSQLError("Sensitive columns are available only as join keys")
    limit = query.args.get("limit")
    size = 200
    if limit:
        val = limit.expression
        if not isinstance(val, exp.Literal) or not val.is_int or int(val.this) < 0:
            raise UnsafeSQLError("Use an integer limit")
        size = min(size, int(val.this))
    return query.limit(size).sql(dialect="postgres")
