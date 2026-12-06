from app.tools.delivery import leaderboard, review_request
from app.guardrails.sql_validator import validate


def test_supported_metric():
    q = "Which state has the slowest deliveries, and what do customers there complain about?"
    assert validate(leaderboard(q)).endswith("LIMIT 1")
    assert review_request(q)
    assert leaderboard("Which state had the slowest deliveries last year?") is None
