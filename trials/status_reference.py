"""Record keyword diagnostic and label alignment without saving the public source texts."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from trials.status_data import MANIFEST, dataset
from trials.status_external import EXTRA_MANIFEST, WORD, external, literal


def project(rows):
    return [{k: row[k] for k in ("provider", "incident", "update", "label")} for row in rows]


def identifiers(rows):
    return hashlib.sha256(json.dumps(project(rows), sort_keys=True).encode()).hexdigest()


def reference(directory, stress):
    train, rows, manifest = (external if stress else dataset)(directory)
    if manifest != json.loads((EXTRA_MANIFEST if stress else MANIFEST).read_bytes()):
        raise ValueError("Feed snapshot changed")
    if Counter(r["label"] for r in train).most_common(1)[0][0] != "investigating":
        raise ValueError("Training majority changed")
    return dict(identifiers=identifiers(rows), predictions=[literal(r["body"]) for r in rows],
                wordCounts=[len(set(WORD.findall(r["body"].lower()))) for r in rows])


if __name__ == "__main__":
    print(json.dumps({"primary": reference(Path(sys.argv[1]), False),
                      "stress": reference(Path(sys.argv[1]), True)}, separators=(",", ":")))
