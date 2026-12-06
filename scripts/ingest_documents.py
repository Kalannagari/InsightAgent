"""Index selected local PDFs/text and a deterministic, state-labelled Olist review sample."""

import csv
import io
import os
import tempfile
import zipfile
from pathlib import Path


def main():
    key = os.getenv("API_KEY") or next(
        v.split("=", 1)[1] for v in Path(".env").read_text().splitlines() if v.startswith("API_KEY=")
    )

    def upload(path):
        import httpx

        with path.open("rb") as f:
            r = httpx.post(
                "http://127.0.0.1:8787/ingest",
                headers={"X-API-Key": key},
                files={"file": (path.name, f)},
                timeout=300,
            )
            r.raise_for_status()
            print(path.name, r.json()["status"])

    for folder in [Path("data/documents")]:
        for path in sorted(folder.glob("*")):
            if path.suffix.lower() in {".pdf", ".txt"}:
                upload(path)
    archive = Path("data/raw/olist.zip")
    if not archive.exists():
        return
    with zipfile.ZipFile(archive) as z:

        def rows(name):
            with z.open("olist_" + name + "_dataset.csv") as f:
                yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))

        states = {r["customer_id"]: r["customer_state"] for r in rows("customers")}
        orders = {r["order_id"]: states.get(r["customer_id"]) for r in rows("orders")}
        grouped: dict[str, list[str]] = {}
        for r in rows("order_reviews"):
            state = orders.get(r["order_id"])
            comment = r["review_comment_message"].strip()
            if state and comment and len(grouped.setdefault(state, [])) < 4:
                grouped[state].append(f"Customer review from {state}: {comment}")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Olist customer reviews by state.csv"
            with path.open("w", newline="", encoding="utf-8") as out:
                writer = csv.writer(out)
                writer.writerow(["review_comment_message"])
                writer.writerows([v] for values in grouped.values() for v in values)
            upload(path)


if __name__ == "__main__":
    main()
