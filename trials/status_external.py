"""Unseen providers, without an explicit phase token. This is a stress test, not a temporal replay."""
import hashlib
import json
import re
from pathlib import Path

from trials.status_data import HERE, OPTIONS, dataset, instant

EXTRA = {"Discord": "discordstatus.com", "Dropbox": "status.dropbox.com", "npm": "status.npmjs.org",
         "Atlassian": "status.atlassian.com", "Zoom": "status.zoom.us", "Vercel": "www.vercel-status.com"}
EXTRA_MANIFEST = HERE / "status-external.json"
WORD = re.compile(r"\b(" + "|".join(OPTIONS) + r")\b", re.IGNORECASE)


def literal(body):
    found = {w.lower() for w in WORD.findall(body)}
    return next(iter(found)) if len(found) == 1 else "investigating"


def external(directory):
    train, original, primary = dataset(directory)
    seen = {" ".join(r["body"].split()).casefold() for r in train + original}
    sources, counts, rows = {}, {}, []
    for provider, host in EXTRA.items():
        raw = (Path(directory) / (host + "-20.json")).read_bytes()
        sources[provider] = hashlib.sha256(raw).hexdigest()
        incidents = json.loads(raw)["incidents"]
        eligible = []
        for event in sorted(incidents, key=lambda i: hashlib.sha256(i["id"].encode()).digest()):
            for u in sorted(event["incident_updates"], key=lambda u: (instant(u["created_at"]), u["id"])):
                key = " ".join(u["body"].split()).casefold()
                if key and key not in seen and not WORD.search(key) and u["status"] in OPTIONS:
                    seen.add(key)
                    eligible.append(dict(provider=provider, incident=event["id"], update=u["id"],
                                         stamp=u["created_at"], body=u["body"], label=u["status"]))
                    break
        counts[provider] = len(eligible)
        rows.extend(eligible[:20])
    manifest = dict(sources=sources, eligible=counts, train=primary["train"], criterion=primary["criterion"],
                    test=dict(count=len(rows), incidents=len(rows),
                              digest=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()))
    return train, rows, manifest


if __name__ == "__main__":
    import sys
    print(json.dumps(external(sys.argv[1])[2], indent=2))
