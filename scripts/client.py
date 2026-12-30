"""Read completed camera results using the standard library."""

import json
from urllib.request import urlopen
import sys
import re


def get(path):
    with urlopen("http://127.0.0.1:9000/api/v1/" + path, timeout=5) as r:
        return json.load(r)


if __name__ == "__main__":
    run = sys.argv[1] if len(sys.argv) > 1 else "door"
    if not re.fullmatch(r"[a-z0-9_-]+", run):
        raise SystemExit("Check run ID")
    print(get("health"))
    print(get("cameras"))
    root = f"runs/{run}/"
    status = get(root)
    print(status)
    if status["status"] == "complete":
        for e in get(root + "events"):
            print(f"{e['t']:7.2f}s  {e['kind']:10}  {e['detail']}")
        print(get(root + "metrics")[-1])
