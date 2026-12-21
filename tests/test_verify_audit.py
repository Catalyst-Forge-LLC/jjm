"""Exercise the frozen schedule with fabricated weights. No prediction files are used."""
import json

import pytest

from trials import verify_audit as audit, verify_grid as grid


@pytest.fixture
def manifest():
    return json.loads(grid.MANIFEST.read_bytes())


def row(uid, line):
    return [uid, line, [0.1, 0.2, 0.5, 0.2], 12]


def synthetic(manifest, local):
    data = dict(manifest=grid.FROZEN, rendering=grid.RENDERING_DIGEST, python="3.12", warm_ns=100)
    if local:
        data.update(sklearn="1.9", fits={"title": dict(ns=20, available=7372, fitted=5897),
                                         "passage": dict(ns=30, available=7368, fitted=5894)})
        for group in ("calibration", "test"):
            data[group] = [[uid, 5, [row(uid, 0)] + [row(uid, line) for line, _ in lines]]
                           for uid, _, _, _, lines in manifest[group]]
    else:
        data.update(model=grid.DIGEST, version="1", system="test", runs=[])
        for group, slot, pairs in grid.schedule(manifest):
            rows = [row(uid, line) for uid, line in pairs]
            data["runs"].append(dict(group=group, slot=slot, rows=rows, ns=12*len(rows)))
    return data


def test_full_indexes_agree_and_retain_title_only_articles(manifest):
    server, cpu = synthetic(manifest, False), synthetic(manifest, True)
    remote, local = audit.audit_grid(server, manifest), audit.audit_local(cpu, manifest)
    assert remote == local
    for group in ("calibration", "test"):
        assert list(local[group]) == [a[0] for a in manifest[group]]
        for item, article in zip(cpu[group], manifest[group], strict=True):
            assert list(local[group][item[0]]) == [0] + [i for i, _ in article[4]]
            for r in item[2]:
                assert local[group][r[0]][r[1]] is r
    assert sum(len(lines) == 1 for lines in remote["calibration"].values()) == 1
    for run in server["runs"]:
        for r in run["rows"]:
            assert remote[run["group"]][r[0]][r[1]] is r


@pytest.mark.parametrize("weights", [
    [0.5, 0.5], [0, 0, 0, 0], [0.2, -0.1, 0.8, 0.1], [True, 0, 0, 0],
    ["1", 0, 0, 0], [float("inf"), 0, 0, 0], [float("nan"), 0, 0, 0],
])
def test_invalid_distributions(weights):
    with pytest.raises(ValueError):
        audit.check_row([40, 0, weights, 1], 40, 0)


@pytest.mark.parametrize("local,mutate", [
    (False, lambda d: d.update(failure="TimeoutError")),
    (False, lambda d: d.update(model="other")),
    (False, lambda d: d.update(version="  ")),
    (False, lambda d: d["runs"].pop()),
    (False, lambda d: d["runs"].reverse()),
    (False, lambda d: d["runs"][0].update(slot=False)),
    (False, lambda d: d["runs"][0].update(ns=7)),
    (False, lambda d: d["runs"][0]["rows"].reverse()),
    (False, lambda d: d["runs"][-1]["rows"].pop()),
    (False, lambda d: d["runs"][1].update(failure=None)),
    (False, lambda d: d["runs"][0]["rows"][0].__setitem__(1, False)),
    (False, lambda d: d["runs"][0]["rows"][0].__setitem__(3, 12.0)),
    (True, lambda d: d.update(rendering="different")),
    (True, lambda d: d.update(manifest="other")),
    (True, lambda d: d.update(python=3.12)),
    (True, lambda d: d.update(warm_ns=True)),
    (True, lambda d: d["fits"]["title"].update(fitted=5897.0)),
    (True, lambda d: d["fits"]["passage"].update(available=7372)),
    (True, lambda d: d["test"].reverse()),
    (True, lambda d: d["test"][0].__setitem__(1, 0)),
    (True, lambda d: d["calibration"][0][2].pop()),
    (True, lambda d: d["test"][0][2].reverse()),
])
def test_invalid_evidence_is_rejected(manifest, local, mutate):
    data = synthetic(manifest, local)
    mutate(data)
    with pytest.raises(ValueError):
        (audit.audit_local if local else audit.audit_grid)(data, manifest)


@pytest.mark.parametrize("local", [False, True])
def test_changed_manifest_is_rejected(manifest, local):
    data = synthetic(manifest, local)
    manifest["test"][0][4].clear()
    with pytest.raises(ValueError, match="Manifest"):
        (audit.audit_local if local else audit.audit_grid)(data, manifest)
