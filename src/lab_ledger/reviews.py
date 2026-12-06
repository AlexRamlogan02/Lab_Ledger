from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


class ReportReviewIndex:
    def __init__(self, workspace: str | Path) -> None:
        self.root = Path(workspace).resolve()
        self.reports_dir = self.root / "reports"
        self.path = self.root / "report_reviews.json"

    def list(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        reviews = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(reviews, list):
            raise ValueError(f"Review index {self.path} must contain a JSON list.")
        changed = False
        for record in reviews:
            if record.get("status") != "reviewed":
                continue
            try:
                report_path = self._resolve_report(record["path"], require_exists=True)
                current_digest = self._digest(report_path)
            except FileNotFoundError:
                current_digest = None
            if current_digest != record.get("reviewed_sha256"):
                record["status"] = "pending"
                record.pop("reviewed_at", None)
                record.pop("reviewed_sha256", None)
                changed = True
        if changed:
            self._save(reviews)
        return reviews

    def register_pending(
        self,
        report_file: str | Path,
        metadata: Mapping[str, object],
    ) -> dict[str, Any]:
        report_path = self._resolve_report(report_file, require_exists=True)
        relative_path = report_path.relative_to(self.root).as_posix()
        reviews = self.list()
        existing = next(
            (item for item in reviews if item.get("path") == relative_path),
            None,
        )
        if existing is not None:
            return existing

        record: dict[str, Any] = {
            "path": relative_path,
            "status": "pending",
            "created_at": datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
        }
        for key in (
            "submission_id",
            "run_id",
            "project",
            "notebook",
            "commit",
            "execution_status",
        ):
            record[key] = metadata.get(key)
        reviews.append(record)
        self._save(reviews)
        return record

    def review(self, report_file: str | Path) -> tuple[dict[str, Any], bool]:
        report_path = self._resolve_report(report_file, require_exists=True)
        relative_path = report_path.relative_to(self.root).as_posix()
        reviews = self.list()
        record = next(
            (item for item in reviews if item.get("path") == relative_path),
            None,
        )
        if record is None:
            record = {
                "path": relative_path,
                "status": "pending",
                "created_at": datetime.now(timezone.utc)
                .isoformat(timespec="seconds")
                .replace("+00:00", "Z"),
            }
            reviews.append(record)

        if record.get("status") == "reviewed":
            return record, False
        if record.get("status") != "pending":
            raise ValueError(
                f"Report {relative_path} has unsupported review status "
                f"{record.get('status')!r}."
            )

        record["status"] = "reviewed"
        record["reviewed_at"] = (
            datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        record["reviewed_sha256"] = self._digest(report_path)
        self._save(reviews)
        return record, True

    def _resolve_report(
        self,
        report_file: str | Path,
        *,
        require_exists: bool,
    ) -> Path:
        supplied = Path(report_file)
        if supplied.is_absolute():
            candidates = [supplied.resolve()]
        else:
            candidates = [
                supplied.resolve(),
                (self.root / supplied).resolve(),
                (self.reports_dir / supplied).resolve(),
            ]
        report_path = next(
            (
                candidate
                for candidate in candidates
                if candidate.is_relative_to(self.reports_dir)
            ),
            None,
        )
        if report_path is None:
            raise ValueError(f"Report must be inside {self.reports_dir}.")
        if require_exists and not report_path.is_file():
            raise FileNotFoundError(f"Report {report_path} does not exist.")
        return report_path

    def _save(self, reviews: list[dict[str, Any]]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(".tmp")
        temp_path.write_text(
            json.dumps(reviews, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(self.path)

    @staticmethod
    def _digest(report_path: Path) -> str:
        return hashlib.sha256(report_path.read_bytes()).hexdigest()
