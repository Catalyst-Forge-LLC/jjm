"""Paired, offline AnyJev assertion trial. Both renderings share the same checkpoint."""
import gc
import json
import sys
from pathlib import Path

from jjm.contract import ASSERTION_OUTCOMES, load_request
from jjm.engine import evaluate
from jjm.profiles import load_profiles

ROOT = Path(__file__).resolve().parents[1]


def run(profile_path):
    profiles = load_profiles(profile_path)
    base = profiles["local"]
    if base.adapter_name != "anyjev-hf" or base.config["allow_download"]:
        raise ValueError("Use an offline anyjev-hf profile")
    if "assertion_style" in base.config or profiles["plain"].config != {**base.config, "assertion_style": "plain"}:
        raise ValueError("Only the rendering may change")
    del profiles, base
    template = json.loads((ROOT / "examples/export-completed.json").read_text())
    template.update(scope_id="trial.assertions", timeout_ms=180000)
    criterion = template["criteria"][0]
    criterion.update(id="claim", required_evidence_ids=[], accept_outcomes=[])
    groups = json.loads(Path(__file__).with_name("assertion-cases.json").read_text(encoding="utf-8"))
    for profile_id in ("local", "plain"):
        trial = load_profiles(profile_path)[profile_id]
        template["profile_id"] = profile_id
        style = trial.config.get("assertion_style", "default")
        matrix = [[0] * 3 for _ in range(3)]
        outcomes = []
        for number, (record, *claims) in enumerate(groups, 1):
            if len(claims) != 3:
                raise ValueError("Expected three claims")
            template["state"].update(id=f"case-{number}", content=record)
            predictions = []
            for label, claim in enumerate(claims):
                criterion["question"] = claim
                template["request_id"] = f"case-{number}-{label}"
                request = load_request(json.dumps(template).encode())
                result = evaluate(request, {profile_id: trial})["results"][0]
                if not result["prediction"]:
                    raise RuntimeError(result["acceptance"])
                predicted = result["prediction"]["selected"]
                matrix[label][ASSERTION_OUTCOMES.index(predicted)] += 1
                predictions.append(predicted)
            outcomes.append(predictions)
        print(json.dumps(dict(style=style, matrix=matrix, correct=sum(matrix[k][k] for k in range(3)),
                              model=trial.adapter().model_identity(), outcomes=outcomes)), flush=True)
        del trial
        gc.collect()


if __name__ == "__main__":
    run(*sys.argv[1:])
