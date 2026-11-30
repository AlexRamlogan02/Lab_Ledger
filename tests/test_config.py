import pytest

from lab_ledger.config import canonicalize_config, hash_config


def test_config_hash_is_independent_of_mapping_order() -> None:
    first = {"alpha": 1, "nested": {"x": True, "y": (2, 3)}}
    second = {"nested": {"y": [2, 3], "x": True}, "alpha": 1}

    assert canonicalize_config(first) == canonicalize_config(second)
    assert hash_config(first) == hash_config(second)


def test_config_normalizes_numbers_and_sorts_sets_but_preserves_lists() -> None:
    config = {"integer": 1.0, "features": {"beta", "alpha"}, "ordered": [2, 1]}

    assert canonicalize_config(config) == (
        '{"features":["alpha","beta"],"integer":1,"ordered":[2,1]}'
    )
    assert hash_config({"value": 1}) == hash_config({"value": 1.0})


@pytest.mark.parametrize(
    "config",
    [
        {"not-json": object()},
        {"not-finite": float("nan")},
        {1: "non-string key"},
    ],
)
def test_config_rejects_non_json_values(config: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        canonicalize_config(config)  # type: ignore[arg-type]
