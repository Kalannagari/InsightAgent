import pytest
from app.guardrails.sql_validator import validate
from app.guardrails.citation_check import issues
from app.retrieval.loaders import chunks, pages
from app.retrieval.pipeline import fuse
from eval.metrics import retrieval


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "SELECT * FROM orders",
        "SELECT order_id FROM orders",
        "SELECT * FROM pg_catalog.pg_class",
        "SELECT count(*) FROM orders; SELECT count(*) FROM orders",
        "SELECT pg_sleep(1) FROM orders",
        "SELECT count(*) INTO stolen FROM orders",
        "SELECT customers FROM customers",
        "SELECT customer_unique_id AS x FROM customers",
    ],
)
def test_unsafe_sql(sql):
    with pytest.raises(ValueError):
        validate(sql)


def test_aggregation():
    assert validate("SELECT count(*) FROM orders LIMIT 999") == "SELECT COUNT(*) FROM shop.orders LIMIT 200"


def test_parser():
    assert pages("a.txt", b"abc") == [(1, "abc")]
    assert chunks("a b c d e", "fixed", 3, 1) == ["a b c", "c d e"]
    assert chunks("one\n\ntwo", "semantic") == ["one", "two"]


def test_metrics():
    assert retrieval(["a", "b"], {"b"})["mrr"] == 0.5
    assert fuse([[{"ref_id": "x"}, {"ref_id": "y"}], [{"ref_id": "y"}]])[0]["ref_id"] == "y"
    assert not issues("The count was 2 [1].", [{"rows": [[2]]}])
    assert issues("The count was 3 [1].", [{"rows": [[2]]}])
    assert issues("Claim [2].", [{"passage": "text"}])
