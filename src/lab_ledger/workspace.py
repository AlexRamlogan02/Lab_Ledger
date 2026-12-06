import re
import unicodedata
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from lab_ledger.config import JSONConfig, JSONValue, hash_config, normalize_json_value
from lab_ledger.exceptions import (
    ConfigMismatchError,
    RunStateError,
    WorkspaceError,
)
from lab_ledger.storage.local import LocalStorage

_STATE_VERSION = 1


class Workspace:
    def __init__(self, path: str | Path = "workspace") -> None:
        self.path = Path(path)
        self._storage = LocalStorage(self.path)

    def start_run(self, project: str, config: Mapping[str, object]) -> "Run":
        project_slug = _project_slug(project)
        normalized = normalize_json_value(config)
        if not isinstance(normalized, dict):
            raise TypeError("Configuration must be a mapping with string keys.")
        config_digest = hash_config(normalized)
        duplicate_of = self._find_duplicate(config_digest)
        now = datetime.now(timezone.utc)
        created_at = now.isoformat(timespec="microseconds").replace("+00:00", "Z")
        timestamp = now.strftime("%Y%m%dT%H%M%SZ")
        base_run_id = f"{project_slug}-{timestamp}-{config_digest[:8]}"

        collision_counter = 0
        while True:
            run_id = base_run_id
            if collision_counter:
                run_id = f"{base_run_id}-{collision_counter}"
            state: dict[str, Any] = {
                "schema_version": _STATE_VERSION,
                "run_id": run_id,
                "project": project,
                "created_at": created_at,
                "config": normalized,
                "config_hash": config_digest,
                "duplicate": duplicate_of is not None,
                "duplicate_of": duplicate_of,
                "status": "running",
                "checkpoints": {},
                "completed_units": {},
            }
            try:
                self._storage.create(run_id, state)
            except FileExistsError:
                collision_counter += 1
                continue
            return Run(run_id, state, self._storage)

    def resume(self, run_id: str, config: Mapping[str, object]) -> "Run":
        state = self.get_run_state(run_id)
        expected_hash = hash_config(config)
        if state["config_hash"] != expected_hash:
            raise ConfigMismatchError(
                f"Cannot resume run {run_id!r}: configuration hash differs "
                f"(saved {state['config_hash']}, supplied {expected_hash})."
            )
        if state["status"] != "running":
            raise RunStateError(f"Cannot resume run {run_id!r}: it is not running.")
        return Run(run_id, state, self._storage)

    def get_run_state(self, run_id: str) -> dict[str, Any]:
        state = self._storage.load(run_id)
        self._validate_state(run_id, state)
        return state

    def list_run_states(self, project: str) -> list[dict[str, Any]]:
        states = [
            self.get_run_state(run_id)
            for run_id in self._storage.list_run_ids()
        ]
        matching = [state for state in states if state["project"] == project]
        return sorted(
            matching,
            key=lambda state: (
                datetime.fromisoformat(state["created_at"].replace("Z", "+00:00")),
                state["run_id"],
            ),
        )

    def _find_duplicate(self, config_digest: str) -> str | None:
        for run_id in self._storage.list_run_ids():
            state = self._storage.load(run_id)
            self._validate_state(run_id, state)
            if state["config_hash"] == config_digest:
                return run_id
        return None

    @staticmethod
    def _validate_state(run_id: str, state: dict[str, Any]) -> None:
        required_fields = {
            "schema_version",
            "run_id",
            "project",
            "created_at",
            "config",
            "config_hash",
            "duplicate",
            "duplicate_of",
            "status",
            "checkpoints",
            "completed_units",
        }
        if not required_fields.issubset(state):
            raise WorkspaceError(f"State for run {run_id!r} is missing required fields.")
        if state["schema_version"] != _STATE_VERSION or state["run_id"] != run_id:
            raise WorkspaceError(f"State for run {run_id!r} has an unsupported format.")
        if not isinstance(state["config"], dict):
            raise WorkspaceError(f"Configuration for run {run_id!r} is invalid.")
        if state["config_hash"] != hash_config(state["config"]):
            raise WorkspaceError(f"Configuration hash for run {run_id!r} is invalid.")
        if state["status"] not in {"running", "finished"}:
            raise WorkspaceError(f"Status for run {run_id!r} is invalid.")
        if not isinstance(state["checkpoints"], dict) or not isinstance(
            state["completed_units"], dict
        ):
            raise WorkspaceError(f"Checkpoint state for run {run_id!r} is invalid.")


class Run:
    def __init__(
        self,
        run_id: str,
        state: dict[str, Any],
        storage: LocalStorage,
    ) -> None:
        self.run_id = run_id
        self._state = state
        self._storage = storage

    @property
    def config(self) -> JSONConfig:
        value = normalize_json_value(self._state["config"])
        if not isinstance(value, dict):
            raise WorkspaceError(f"Configuration for run {self.run_id!r} is invalid.")
        return value

    @property
    def config_hash(self) -> str:
        return self._state["config_hash"]

    @property
    def duplicate(self) -> bool:
        return self._state["duplicate"]

    @property
    def duplicate_of(self) -> str | None:
        return self._state["duplicate_of"]

    @property
    def status(self) -> str:
        return self._state["status"]

    @property
    def completed_units(self) -> dict[str, JSONValue]:
        value = normalize_json_value(self._state["completed_units"])
        if not isinstance(value, dict):
            raise WorkspaceError(f"Completed units for run {self.run_id!r} are invalid.")
        return value

    def checkpoint(self, name: str, value: object) -> None:
        self._ensure_running()
        _validate_label(name, "checkpoint name")
        normalized = normalize_json_value(value)
        updated_state = dict(self._state)
        updated_state["checkpoints"] = {
            **self._state["checkpoints"],
            name: normalized,
        }
        self._persist(updated_state)

    def iterate(
        self,
        unit_id: str,
        callback: Callable[[], object],
    ) -> JSONValue:
        self._ensure_running()
        _validate_label(unit_id, "unit ID")
        if not callable(callback):
            raise TypeError("Callback must be callable.")
        completed = self._state["completed_units"]
        if unit_id in completed:
            return normalize_json_value(completed[unit_id])

        result = normalize_json_value(callback())
        updated_state = dict(self._state)
        updated_state["completed_units"] = {**completed, unit_id: result}
        self._persist(updated_state)
        return result

    def finish(self, output: object) -> None:
        self._ensure_running()
        normalized = normalize_json_value(output)
        updated_state = dict(self._state)
        updated_state["output"] = normalized
        updated_state["status"] = "finished"
        self._persist(updated_state)

    def _ensure_running(self) -> None:
        if self._state["status"] != "running":
            raise RunStateError(f"Run {self.run_id!r} is already finished.")

    def _persist(self, state: dict[str, Any]) -> None:
        self._storage.save(self.run_id, state)
        self._state = state


def _project_slug(project: str) -> str:
    if not isinstance(project, str) or not project.strip():
        raise ValueError("Project name must be a non-empty string.")
    ascii_name = (
        unicodedata.normalize("NFKD", project)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")[:40].strip("-")
    if not slug:
        raise ValueError("Project name must contain at least one ASCII letter or digit.")
    return slug


def _validate_label(value: str, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label.capitalize()} must be a non-empty string.")
