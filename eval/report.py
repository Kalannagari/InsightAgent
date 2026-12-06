import json
from pathlib import Path


def report():
    lines = [
        "# Evaluation report",
        "",
        "Only owner-verified questions contribute to quality metrics.",
        "",
        "| Run | Kind | Configuration | Verified | Metrics |",
        "|---|---|---|---:|---|",
    ]
    for path in sorted(Path("eval/results").glob("*.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        lines.append(
            f"| [{r['run_id']}](../{path.as_posix()}) | {r['kind']} | {json.dumps(r['config'], sort_keys=True)} | {r['verified']} | {json.dumps(r['metrics']) if r['metrics'] else 'Awaiting verified items'} |"
        )
    Path("docs/eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    report()
