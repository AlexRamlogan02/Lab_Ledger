from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from lab_ledger.diffs import find_git_root, notebook_at_commit


class SubmissionIndex:
    def __init__(self, root: str | Path) -> None:
        self.path = Path(root) / "submissions.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, submissions: list[dict[str, Any]]) -> None:
        temp = self.path.with_suffix(".tmp")
        temp.write_text(
            json.dumps(submissions, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temp.replace(self.path)

    def prior_for(self, notebook: str) -> dict[str, Any] | None:
        matches = [item for item in self.list() if item["notebook"] == notebook]
        return matches[-1] if matches else None

    def record(
        self,
        notebook: str | Path,
        *,
        run_id: str | None = None,
        project: str | None = None,
    ) -> dict[str, Any]:
        if (run_id is None) != (project is None):
            raise ValueError("A linked submission requires both run ID and project.")

        path = Path(notebook).resolve()
        repo = find_git_root(path)
        relative = path.relative_to(repo).as_posix()
        status = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain", "--", relative],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        commit = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%H", "--", relative],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        if not commit:
            raise ValueError(f"No committed version exists for {relative}.")

        prior = self.prior_for(relative)
        data = notebook_at_commit(path, commit)
        metadata = data.get("metadata", {})
        lab_metadata = metadata.get("lab_ledger", {})
        snapshot = {
            "submission_id": uuid4().hex,
            "notebook": relative,
            "commit": commit,
            "run_id": run_id,
            "project": project,
            "config": lab_metadata.get("config"),
            "output": lab_metadata.get("output"),
            "submitted_at": datetime.now(timezone.utc)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z"),
            "has_uncommitted_changes": bool(status),
        }
        submissions = self.list()
        submissions.append(snapshot)
        self.save(submissions)
        return {**snapshot, "prior_commit": prior["commit"] if prior else None}
