#!/usr/bin/env python3
"""Fetch Ollama cloud models + per-model details, dump ollama-YYMMDD.json.

Two steps:
  1. GET /api/tags            -> model list
  2. GET /api/show per model  -> capabilities, params, context (needs API key)
Plus the public /pricing page scraped for per-model input/cached/output prices.
"""
import html
import json
import os
import re
import urllib.request
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPDIR = os.path.join(BASE, "snapshots")
API = "https://ollama.com"


def get(url, api_key=None, headers=None):
    h = {"User-Agent": "Mozilla/5.0 (model-tracker)"}
    if api_key:
        h["Authorization"] = f"Bearer {api_key}"
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def post_json(url, body, api_key):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def fetch_pricing():
    """Scrape the /pricing page tables: {table: {model: {in, cache, out}}}."""
    page = get(f"{API}/pricing").decode()
    peak_idx = page.find("Peak pricing")

    def parse(chunk):
        out = {}
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", chunk, re.S):
            cells = [re.sub(r"<[^>]+>", "", c).strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
            if len(cells) == 4 and cells[0] and cells[0] != "Model":
                out[cells[0]] = {"in": cells[1], "cache": cells[2], "out": cells[3]}
        return out

    return {"standard": parse(page[:peak_idx]),
            "peak": parse(page[peak_idx:] if peak_idx != -1 else "")}


def main():
    api_key = os.environ.get("OLLAMA_API_KEY", "")
    date = datetime.now().strftime("%y%m%d")
    out_path = os.path.join(SNAPDIR, f"ollama-{date}.json")

    # Step 1: model list
    tags = json.loads(get(f"{API}/api/tags"))
    models = {m["name"]: m for m in tags["models"]}

    # Step 2: per-model details
    errors = {}
    for name in models:
        try:
            show = post_json(f"{API}/api/show", {"model": name}, api_key)
            models[name]["show"] = show
        except Exception as e:
            errors[name] = repr(e)

    # Pricing scrape
    try:
        pricing = fetch_pricing()
    except Exception as e:
        pricing = {}
        errors["pricing"] = repr(e)

    with open(out_path, "w") as f:
        json.dump({"date": date, "provider": "ollama", "count": len(models),
                   "models": models, "pricing": pricing, "errors": errors}, f, indent=1)
    print(f"{out_path}: {len(models)} models, {len(errors)} errors")
    if errors:
        for k, v in errors.items():
            print(f"  ERR {k}: {v}")


if __name__ == "__main__":
    main()