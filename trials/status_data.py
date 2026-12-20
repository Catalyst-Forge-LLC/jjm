"""Freeze the inputs for the public incident-phase test. Never include bulletin text in the manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
HOSTS = {
    "Cloudflare": "www.cloudflarestatus.com", "GitHub": "www.githubstatus.com",
    "OpenAI": "status.openai.com", "Reddit": "www.redditstatus.com", "Twilio": "status.twilio.com",
}
CUTOFF = datetime(2026, 12, 12, tzinfo=timezone.utc)
OPTIONS = {
    "investigating": "Investigating. The issue or cause is under investigation.",
    "identified": "Identified. The problem has been isolated and work on remediation is underway.",
    "monitoring": "Monitoring. A fix or mitigation is in place and recovery is being watched.",
    "resolved": "Resolved. The provider declares the incident over.",
}
QUESTION = "What phase of the incident does this status update communicate?"
CRITERION = {"id": "phase", "version": "1", "kind": "choice", "question": QUESTION,
             "required_evidence_ids": [], "accept_outcomes": [],
             "options": [{"id": k, "description": v} for k, v in OPTIONS.items()]}
MANIFEST = HERE / "status-manifest.json"


def instant(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing offset")
    return stamp.astimezone(timezone.utc)


def split(feeds):
    rows = []
    stats = dict(incidents=0, updates=0, overlaps=0, empty=0, repeats=0)
    for provider, feed in feeds.items():
        for incident in feed["incidents"]:
            updates = incident["incident_updates"]
            stats["incidents"] += 1
            stats["updates"] += len(updates)
            start = min([instant(incident["created_at"])] + [instant(u["created_at"]) for u in updates])
            if start < CUTOFF and any(instant(u["updated_at"]) >= CUTOFF for u in updates):
                stats["overlaps"] += len(updates)
                continue
            for u in updates:
                if not u["body"].strip():
                    stats["empty"] += 1
                    continue
                if u["status"] not in OPTIONS or u["incident_id"] != incident["id"]:
                    raise ValueError("Unrecognized phase or broken incident link")
                rows.append(dict(provider=provider, incident=incident["id"], update=u["id"],
                                 stamp=u["created_at"], body=u["body"], label=u["status"]))
    seen, train, test = set(), [], []
    for row in sorted(rows, key=lambda r: (instant(r["stamp"]), r["provider"], r["update"])):
        key = " ".join(row["body"].split()).casefold()
        if key in seen:
            stats["repeats"] += 1
            continue
        seen.add(key)
        (train if instant(row["stamp"]) < CUTOFF else test).append(row)
    return train, test, stats


def dataset(directory):
    raw = {p: (Path(directory) / (host + "-20.json")).read_bytes() for p, host in HOSTS.items()}
    train, test, stats = split({p: json.loads(b) for p, b in raw.items()})
    manifest = {"cutoff": CUTOFF.isoformat(), "counts": stats, "criterion": CRITERION,
                "sources": {p: hashlib.sha256(b).hexdigest() for p, b in raw.items()}}
    for key, items in (("train", train), ("test", test)):
        manifest[key] = dict(count=len(items), incidents=len({(r["provider"], r["incident"]) for r in items}),
                             digest=hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest())
    return train, test, manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(dataset(args.directory)[2], indent=2))
