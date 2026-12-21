from datetime import date

import pytest

from trials import rules_local as local


def sample():
    groups = {name: [[i, "crime", "2018-01-01", "a"*64, ""] for i in ids]
              for name, ids in zip(local.GROUPS, [[9, 3], [5], [8]], strict=True)}
    counts = dict(politics=2758, crime=1050, disasters=811, sports=553)
    manifest = dict(train_n=5172, counts={"train": counts}, **groups)
    data = dict(manifest=local.fingerprint(manifest), rendering=local.RENDERING_DIGEST,
                python="3.12", sklearn="1.9", fit_ns=20, available=5172, fitted=4137, warm_ns=10,
                groups={k: [[r[0], 0, [.25]*4, 5] for r in items] for k, items in groups.items()})
    return manifest, data


def test_title_only_and_exact_order(monkeypatch):
    pytest.importorskip("sklearn")
    train = [(100+i, date(2010, 1, 1), f"{option} sample {i}", option)
             for i, option in enumerate(list(local.OPTIONS)*5)]
    manifest, _ = sample()
    manifest.update(train_n=len(train), counts={"train": dict.fromkeys(local.OPTIONS, 5)})
    groups = {key: [(i, date.fromisoformat(day), f"Story {i}", label) for i, label, day, *_ in manifest[key]]
              for key in local.GROUPS}
    calls = []

    def capture(profiles, profile, template, article):
        assert profile == "title" and profiles[profile].adapter_name == "tfidf"
        assert template["criteria"] == [local.CRITERION]
        assert len(article) == 3  # No label, no lead.
        calls.append(article)
        return [article[0], 0, [.25]*4, 11]

    monkeypatch.setattr(local.verify_grid, "call", capture)
    data = local.run(train, groups, None, local.fingerprint(manifest))
    assert calls == [train[0][:3]] + [row[:3] for items in groups.values() for row in items]
    assert data["available"] == 20 and data["fitted"] == 16
    assert list(local.audit(data, manifest)["discovery"]) == [9, 3]


def test_real_holdout_counts_and_original_row_identity():
    manifest, data = sample()
    index = local.audit(data, manifest)
    assert index["discovery"][9] is data["groups"]["discovery"][0]


@pytest.mark.parametrize("change", [
    lambda d: d.update(manifest="other"), lambda d: d.update(rendering="other"),
    lambda d: d.update(fit_ns=True), lambda d: d.update(warm_ns=0),
    lambda d: d.update(fitted=4138), lambda d: d.update(available=5171),
    lambda d: d.update(failure="TimeoutError"), lambda d: d["groups"].pop("validation"),
    lambda d: d["groups"]["test"].clear(), lambda d: d["groups"]["discovery"].reverse(),
    lambda d: d["groups"]["test"][0].__setitem__(1, 1),
    lambda d: d["groups"]["test"][0][2].__setitem__(0, float("nan")),
])
def test_reject_changed_metadata_or_rows(change):
    manifest, data = sample()
    change(data)
    with pytest.raises(ValueError):
        local.audit(data, manifest)
