import json
import sys
from pathlib import Path
import httpx

if __name__ == "__main__":
    key = next(
        line.split("=", 1)[1]
        for line in Path(".env").read_text().splitlines()
        if line.startswith("API_KEY=")
    )
    with httpx.Client(base_url="http://127.0.0.1:8787", headers={"X-API-Key": key}, timeout=None) as http:
        r = http.post(
            "/eval/run",
            json={"kind": sys.argv[1], "config": json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}},
        )
        r.raise_for_status()
        print(http.get("/eval/runs/" + r.json()["run_id"]).json())
