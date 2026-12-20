import pytest

from trials.desk_gate import replay


def test_agreement_rule_against_equal_volume_and_threshold():
    labels = {1:"health", 2:"business", 3:"technology", 4:"business"}
    title = {1:("health", .70), 2:("health", .90), 3:("technology", .69), 4:("business", .71)}
    richer = {1:("health", .70), 2:("entertainment", .99), 3:("technology", .88), 4:("business", .67)}
    result = replay(labels, title, richer, labels)
    assert result["both"]["correct"] == 4 and result["both"]["calls"] == 3
    assert result["context"]["calls"] == 1
    assert result["matched_count"]["calls"] == 3
    assert result["matched_count"]["losses"] == [2]
    with pytest.raises(ValueError):
        replay(labels, title, richer, {1:"health"})
