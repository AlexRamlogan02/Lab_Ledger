import hashlib
import json
import math
from collections.abc import Mapping
from typing import TypeAlias

JSONValue: TypeAlias = (
    str | int | float | bool | None | list["JSONValue"] | dict[str, "JSONValue"]
)
JSONConfig: TypeAlias = dict[str, JSONValue]


def normalize_json_value(value: object) -> JSONValue:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite.")
        if value.is_integer():
            return int(value)
        return value
    if isinstance(value, Mapping):
        normalized: JSONConfig = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("JSON object keys must be strings.")
            normalized[key] = normalize_json_value(item)
        return normalized
    if isinstance(value, (set, frozenset)):
        normalized_items = [normalize_json_value(item) for item in value]
        return sorted(normalized_items, key=_set_sort_key)
    if isinstance(value, (list, tuple)):
        return [normalize_json_value(item) for item in value]
    raise TypeError(f"Value of type {type(value).__name__} is not JSON-compatible.")


def _set_sort_key(value: JSONValue) -> tuple[int, object]:
    if value is None:
        return (0, "")
    if isinstance(value, bool):
        return (1, value)
    if isinstance(value, (int, float)):
        return (2, value)
    if isinstance(value, str):
        return (3, value)
    canonical = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return (4, canonical)


def canonicalize_config(config: Mapping[str, object]) -> str:
    normalized = normalize_json_value(config)
    if not isinstance(normalized, dict):
        raise TypeError("Configuration must be a mapping with string keys.")
    return json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def hash_config(config: Mapping[str, object]) -> str:
    canonical = canonicalize_config(config)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
