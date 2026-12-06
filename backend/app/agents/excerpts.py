"""Extract an attributable passage for a strongly overlapping document question."""

import re

STOP = set(
    "a an and are as at be can did do does for from how i in is it many me my of on or our show tell that the their this to was what when where which who will with within according".split()
)


def excerpt(question: str, evidence: list[dict]) -> str | None:
    words = set(re.findall(r"[\w]+", question.casefold())) - STOP
    if len(words) < 3:
        return None
    best = None
    score = 0.0
    for index, row in enumerate(evidence, 1):
        if row["type"] != "doc":
            continue
        passage = row["passage"].strip()
        found = set(re.findall(r"[\w]+", passage.casefold()))
        if any(w.isdigit() and w not in found for w in words):
            continue
        overlap = words & found
        fraction = len(overlap) / len(words)
        if len(overlap) >= 3 and fraction >= 0.55 and fraction > score:
            best = f"{passage} [{index}]"
            score = fraction
    return best
