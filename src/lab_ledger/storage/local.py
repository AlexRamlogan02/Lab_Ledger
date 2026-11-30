import json
import os
import re
import tempfile
import warnings
from pathlib import Path
from typing import Any

from lab_ledger.exceptions import RunNotFoundError, WorkspaceError

_RUN_ID_PATTERN = re.compile(
    r"[a-z0-9]+(?:-[a-z0-9]+)*-\d{8}T\d{6}Z-[0-9a-f]{8}(?:-\d+)?\Z"
)


def validate_run_id(run_id: str) -> None:
    if not _RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError(f"Invalid run ID: {run_id!r}")


class LocalStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.runs_dir = self.root / "runs"

    def create(self, run_id: str, state: dict[str, Any]) -> None:
        validate_run_id(run_id)
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        (self.runs_dir / run_id).mkdir(exist_ok=False)
        self.save(run_id, state)

    def load(self, run_id: str) -> dict[str, Any]:
        state_path = self._state_path(run_id)
        try:
            with state_path.open(encoding="utf-8") as state_file:
                state = json.load(state_file)
        except FileNotFoundError as error:
            raise RunNotFoundError(f"Run {run_id!r} was not found.") from error
        except (OSError, json.JSONDecodeError) as error:
            raise WorkspaceError(f"Could not read state for run {run_id!r}.") from error
        if not isinstance(state, dict):
            raise WorkspaceError(f"State for run {run_id!r} must be a JSON object.")
        return state

    def save(self, run_id: str, state: dict[str, Any]) -> None:
        state_path = self._state_path(run_id)
        if not state_path.parent.is_dir():
            raise RunNotFoundError(f"Run {run_id!r} was not found.")

        for attempt in range(2):
            try:
                self._write_state_once(state_path, state)
                return
            except OSError:
                if attempt == 1:
                    warnings.warn(
                        f"Could not persist run {run_id!r} after two attempts; "
                        "the latest state was not saved.",
                        RuntimeWarning,
                        stacklevel=2,
                    )
                    raise

    @staticmethod
    def _write_state_once(state_path: Path, state: dict[str, Any]) -> None:
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=state_path.parent,
                prefix=".state-",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_path = Path(temp_file.name)
                json.dump(
                    state,
                    temp_file,
                    ensure_ascii=False,
                    sort_keys=True,
                    indent=2,
                    allow_nan=False,
                )
                temp_file.write("\n")
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_path, state_path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def list_run_ids(self) -> list[str]:
        if not self.runs_dir.exists():
            return []
        return sorted(
            state_path.parent.name for state_path in self.runs_dir.glob("*/state.json")
        )

    def _state_path(self, run_id: str) -> Path:
        validate_run_id(run_id)
        return self.runs_dir / run_id / "state.json"
