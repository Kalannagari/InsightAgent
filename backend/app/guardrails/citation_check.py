import json
import re

NOT_FOUND = "I could not find this in the available documents or data."


def issues(draft: str, evidence: list[dict]) -> list[str]:
    if draft.strip() == NOT_FOUND:
        return []
    problems = []
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n+", draft.strip()):
        if not sentence.strip():
            continue
        refs = [int(n) for n in re.findall(r"\[(\d+)\]", sentence)]
        if not refs or any(i < 1 or i > len(evidence) for i in refs):
            problems.append("Missing or invalid citation in " + sentence)
            continue
        content = " ".join(
            json.dumps(evidence[i - 1].get("rows", evidence[i - 1].get("passage", "")), ensure_ascii=False)
            for i in refs
        )
        for number in re.findall(
            r"(?<!\w)\d+(?:\.\d+)?", re.sub(r"\[\d+\]", "", sentence).replace(",", "")
        ):
            if not re.search(r"(?<![\d.])" + re.escape(number) + r"(?![\d.])", content):
                problems.append("Unsupported number " + number)
    return problems or ([] if draft.strip() else ["Empty draft"])
