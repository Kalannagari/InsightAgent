"""Recognize the standard all-time delivery leaderboard; custom slices use the SQL agent."""

import re
from pathlib import Path


def leaderboard(question: str) -> str | None:
    clause = re.split(r",?\s+and\s+", question.casefold(), maxsplit=1)[0].strip(" ?.!")
    if not re.fullmatch(
        r"(?:which|what) (?:customer )?state (?:has|had) the slowest (?:average )?deliver(?:ies|y times?)",
        clause,
    ):
        return None
    return Path(__file__).with_name("delivery.sql").read_text().strip()


def review_request(question: str) -> bool:
    return bool(re.search(r"\b(reviews?|complain\w*|customers? (?:say|said))\b", question, re.I))
