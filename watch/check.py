"""Weekly check of the public OpenRouter model list for TypeSafe Jev entries.

Reads watch/pinned.json, fetches https://openrouter.ai/api/v1/models (public, no key),
and writes watch/status.json. Never opens issues, never sends anything anywhere.
Standard library only. Always exits 0; problems are recorded in status.json.
"""
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PINNED = os.path.join(HERE, "pinned.json")
STATUS = os.path.join(HERE, "status.json")
URL = "https://openrouter.ai/api/v1/models"
MAX_BYTES = 20_000_000
MAX_ENTRIES = 200
ID_RE = re.compile(r"^~?typesafe/[A-Za-z0-9._:-]{1,80}$")
PRICE_RE = re.compile(r"^[0-9.]{1,24}$")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch():
    last = ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(URL, headers={"User-Agent": "jev-model-watch"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("response too large")
            return json.loads(raw.decode("utf-8")), ""
        except Exception as e:  # network, size or JSON error
            last = type(e).__name__
            time.sleep(20)
    return None, last


def price(v):
    s = str(v)
    return s if PRICE_RE.match(s) else "invalid"


def pick(models):
    out = {}
    data = models.get("data") if isinstance(models, dict) else None
    if not isinstance(data, list):
        return out
    for m in data:
        if not isinstance(m, dict):
            continue
        mid = m.get("id")
        if not isinstance(mid, str) or not ID_RE.match(mid):
            continue
        pr = m.get("pricing") if isinstance(m.get("pricing"), dict) else {}
        ctx = m.get("context_length")
        out[mid] = {
            "prompt": price(pr.get("prompt", "")),
            "completion": price(pr.get("completion", "")),
            "context_length": ctx if isinstance(ctx, int) and not isinstance(ctx, bool) else None,
        }
        if len(out) >= MAX_ENTRIES:
            break
    return out


def write(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def main():
    with open(PINNED, encoding="utf-8") as f:
        pinned = json.load(f)
    known = pinned.get("known") or {}
    status = {"last_checked": now(), "pinned_model": pinned.get("pinned_model", "")}

    data, err = fetch()
    if data is None:
        status.update({"result": "fetch failed", "error": err})
        write(STATUS, status)
        return

    seen = pick(data)
    status["pinned_listed"] = status["pinned_model"] in seen

    if not known:
        pinned["known"] = seen
        pinned["seeded_at"] = status["last_checked"]
        write(PINNED, pinned)
        status.update({"result": "seeded", "count": len(seen)})
        write(STATUS, status)
        return

    added = sorted(k for k in seen if k not in known)
    removed = sorted(k for k in known if k not in seen)
    changed = {k: {"was": known[k], "now": seen[k]} for k in seen if k in known and seen[k] != known[k]}
    status.update({
        "result": "changed" if (added or removed or changed) else "same",
        "added": added,
        "removed": removed,
        "changed": changed,
    })
    write(STATUS, status)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("Result: %s; added %d, removed %d, changed %d; pinned listed: %s\n"
                    % (status["result"], len(added), len(removed), len(changed), status["pinned_listed"]))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        write(STATUS, {"last_checked": now(), "result": "error", "error": type(e).__name__})
    sys.exit(0)
