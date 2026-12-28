#!/usr/bin/env python3
"""Fetch the full OpenRouter model list and dump it as openrouter-YYMMDD.json."""
import json
import os
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPDIR = os.path.join(BASE, "snapshots")
URL = "https://openrouter.ai/api/v1/models"


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "model-tracker/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    data = fetch()
    models = data["data"]
    from datetime import datetime
    date = datetime.now().strftime("%y%m%d")
    out = os.path.join(SNAPDIR, f"openrouter-{date}.json")
    with open(out, "w") as f:
        json.dump({"date": date, "provider": "openrouter", "count": len(models),
                   "models": models}, f, indent=1)
    print(f"{out}: {len(models)} models")


if __name__ == "__main__":
    main()