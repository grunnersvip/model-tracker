#!/usr/bin/env python3
"""Fetch the list of models served by each supported provider.

Supported providers (run `fetch_models.py <provider>`, or all with `fetch_models.py all`):
  openrouter  https://openrouter.ai/api/v1/models
  nous        https://inference-api.nousresearch.com/v1/models (Nous Portal)

Each provider keeps its own separate files (files are prefixed with the provider
name except for openrouter, which keeps its historical unprefixed names):

Daily workflow per provider:
  1. Move the previous latest snapshot to the backup file (yesterday's json).
  2. Fetch the provider's models endpoint and write a fresh latest snapshot.
  3. Diff backup vs new and write the diff to a json file.

Files (in the script's directory):
  snapshots/<pfx>models-latest.json    newest list
  snapshots/<pfx>models-prev.json      yesterday's list (the backup)
  snapshots/<pfx>models-diff.json      diff between prev and latest
  database/<pfx>models-YYYYMMDD.json   dated copy of every daily snapshot

  <pfx> = "nous-" for nous, "" for openrouter (historical layout).
"""
import argparse
import json
import shutil
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent.parent
SNAP_DIR = MODELS_DIR / "snapshots"
DB_DIR = MODELS_DIR / "database"

# Fields tracked per model; a change in any of these shows up in the diff.
TRACKED = ("name", "created", "context_length", "architecture", "pricing",
           "top_provider", "supported_parameters")

PROVIDERS = {
    "ollama": {
        "api_url": "https://ollama.com/v1/models",
        "prefix": "ollama-",
    },
    "openrouter": {
        "api_url": "https://openrouter.ai/api/v1/models",
        "prefix": "openrouter-",
    },
    "nousportal": {
        "api_url": "https://inference-api.nousresearch.com/v1/models",
        "prefix": "nousportal-",
    },
}


def paths_for(provider):
    p = PROVIDERS[provider]["prefix"]
    return {"latest": SNAP_DIR / f"{p}models-latest.json",
            "prev": SNAP_DIR / f"{p}models-prev.json",
            "diff": SNAP_DIR / f"{p}models-diff.json"}


def fetch_models(api_url):
    req = urllib.request.Request(api_url, headers={"Accept": "application/json",
                                                   "User-Agent": "hermes-model-tracker/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    models = data.get("data", [])
    if not models:
        raise RuntimeError(f"{api_url} returned no models")
    return {m["id"]: {k: m.get(k) for k in TRACKED if k in m} for m in models}


def diff_models(old, new):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = []
    for mid in sorted(set(old) & set(new)):
        if old[mid] != new[mid]:
            fields = {k: {"before": old[mid].get(k), "after": new[mid].get(k)}
                      for k in set(old[mid]) | set(new[mid])
                      if old[mid].get(k) != new[mid].get(k)}
            changed.append({"id": mid, "fields": fields})
    return {"added": [{"id": mid, **new[mid]} for mid in added],
            "removed": [{"id": mid, **old[mid]} for mid in removed],
            "changed": changed}


def process(provider):
    api_url = PROVIDERS[provider]["api_url"]
    paths = paths_for(provider)
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    DB_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Backup yesterday's snapshot
    if paths["latest"].exists():
        shutil.move(paths["latest"], paths["prev"])
    prev = {}
    if paths["prev"].exists():
        try:
            prev = {m["id"]: {k: v for k, v in m.items() if k != "id"}
                    for m in json.loads(paths["prev"].read_text())["models"]}
        except (ValueError, KeyError, TypeError) as e:
            print(f"warning: unreadable previous snapshot ({e}); diff will show all as added", file=sys.stderr)

    # 2. Fetch and write the new snapshot
    models = fetch_models(api_url)
    now = datetime.now(timezone.utc)
    payload = {"generated_at": now.isoformat(), "provider": provider, "source": api_url,
               "count": len(models),
               "models": [{"id": mid, **fields} for mid, fields in models.items()]}
    paths["latest"].write_text(json.dumps(payload, indent=2))
    (DB_DIR / f"{PROVIDERS[provider]['prefix']}models-{now:%Y%m%d}.json").write_text(json.dumps(payload, indent=2))

    # 3. Diff
    result = diff_models(prev, models)
    gen_at = (json.loads(paths["prev"].read_text())["generated_at"]) if paths["prev"].exists() else None
    diff_payload = {"generated_at": now.isoformat(), "provider": provider, "source": api_url,
                    "compared_against": gen_at,
                    "previous_count": len(prev), "new_count": len(models),
                    "added_count": len(result["added"]), "removed_count": len(result["removed"]),
                    "changed_count": len(result["changed"]), **result}
    paths["diff"].write_text(json.dumps(diff_payload, indent=2))

    print(f"{provider}: {len(models)} models | +{len(result['added'])} added, "
          f"-{len(result['removed'])} removed, ~{len(result['changed'])} changed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("provider", nargs="?", default="openrouter",
                    choices=[*PROVIDERS, "all"], help="provider to fetch (default: openrouter)")
    args = ap.parse_args()
    targets = list(PROVIDERS) if args.provider == "all" else [args.provider]
    for t in targets:
        process(t)


if __name__ == "__main__":
    main()
