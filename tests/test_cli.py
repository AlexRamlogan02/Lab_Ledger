import json
import subprocess
from pathlib import Path
from typing import Any, get_type_hints

import pytest

from lab_ledger.cli import history, main, process
from lab_ledger.reviews import ReportReviewIndex
from lab_ledger.workspace import Workspace


def test_review_index_save_annotations_resolve() -> None:
    hints = get_type_hints(ReportReviewIndex._save)
    assert hints["reviews"] == list[dict[str, Any]]


def _write_committed_notebook(repo: Path) -> Path:
    notebook = repo / "examples" / "clean.ipynb"
    notebook.parent.mkdir(parents=True)
    notebook.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "code",
                        "execution_count": 1,
                        "outputs": [
                            {
                                "output_type": "stream",
                                "name": "stdout",
                                "text": "synthetic output\n",
                            }
                        ],
                        "source": ["print('synthetic')\n"],
                    }
                ],
                "metadata": {},
                "nbformat": 4,
                "nbformat_minor": 5,
            }
        ),
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test User"],
        check=True,
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "clean notebook", "-q"],
        check=True,
    )
    return notebook


def test_review_changes_state_without_editing_report(tmp_path) -> None:
    reports = tmp_path / "workspace" / "reports"
    reports.mkdir(parents=True)
    report = reports / "report-sample.md"
    report.write_text("Draft content\n", encoding="utf-8")
    index = ReportReviewIndex(tmp_path / "workspace")

    pending = index.register_pending(
        report,
        {"submission_id": "submission-1", "execution_status": "ran without errors"},
    )
    before = report.read_bytes()
    reviewed, changed = index.review(report)

    assert pending["status"] == "pending"
    assert changed
    assert reviewed["status"] == "reviewed"
    assert reviewed["reviewed_at"]
    assert report.read_bytes() == before

    repeated, changed_again = index.review(report)
    assert not changed_again
    assert repeated["reviewed_at"] == reviewed["reviewed_at"]

    report.write_text("Edited after review\n", encoding="utf-8")
    assert index.list()[0]["status"] == "pending"
    reviewed_again, changed_after_edit = index.review(report)
    assert changed_after_edit
    assert reviewed_again["status"] == "reviewed"
    assert report.read_text(encoding="utf-8") == "Edited after review\n"


def test_review_rejects_missing_or_outside_report(tmp_path) -> None:
    index = ReportReviewIndex(tmp_path / "workspace")

    with pytest.raises(FileNotFoundError, match="does not exist"):
        index.review("missing.md")
    with pytest.raises(ValueError, match="inside"):
        index.review(tmp_path / "outside.md")


def test_process_links_finished_run_and_history_tracks_review(tmp_path, capsys) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    notebook = _write_committed_notebook(repo)
    workspace_path = tmp_path / "workspace"
    run = Workspace(workspace_path).start_run("synthetic-project", {"seed": 12})
    run.finish({"score": 0.75})

    report = process(str(notebook), str(workspace_path), run.run_id)
    report_before = report.read_bytes()
    rows = history("synthetic-project", str(workspace_path))

    assert len(rows) == 1
    assert rows[0]["run_id"] == run.run_id
    assert rows[0]["run_status"] == "finished"
    assert rows[0]["notebook"] == "examples/clean.ipynb"
    assert rows[0]["execution_status"] == "ran without errors"
    assert rows[0]["review_status"] == "pending"
    assert f"**Run ID:** `{run.run_id}`" in report.read_text(encoding="utf-8")

    assert main(["review", str(report), "--workspace", str(workspace_path)]) == 0
    assert "Reviewed:" in capsys.readouterr().out
    assert report.read_bytes() == report_before
    assert history("synthetic-project", str(workspace_path))[0][
        "review_status"
    ] == "reviewed"

    assert main(
        ["history", "synthetic-project", "--workspace", str(workspace_path)]
    ) == 0
    output = capsys.readouterr().out
    assert run.run_id in output
    assert "reviewed" in output
    assert "examples/clean.ipynb" in output


def test_process_rejects_link_to_unfinished_run(tmp_path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    notebook = _write_committed_notebook(repo)
    workspace_path = tmp_path / "workspace"
    run = Workspace(workspace_path).start_run("synthetic-project", {"seed": 12})

    with pytest.raises(ValueError, match="unfinished run"):
        process(str(notebook), str(workspace_path), run.run_id)


def test_history_is_project_scoped_and_orders_linked_submissions(tmp_path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    notebook = _write_committed_notebook(repo)
    workspace_path = tmp_path / "workspace"
    workspace = Workspace(workspace_path)
    first = workspace.start_run("synthetic-project", {"seed": 1})
    first.finish({"score": 0.1})
    first_report = process(str(notebook), str(workspace_path), first.run_id)
    second = workspace.start_run("synthetic-project", {"seed": 2})
    second.finish({"score": 0.2})
    process(str(notebook), str(workspace_path), second.run_id)
    process(str(notebook), str(workspace_path))
    other = workspace.start_run("other-project", {"seed": 3})

    rows = history("synthetic-project", str(workspace_path))

    assert [row["run_id"] for row in rows] == [first.run_id, second.run_id]
    assert rows[0]["review_status"] == "pending"
    assert rows[1]["review_status"] == "pending"
    other_rows = history("other-project", str(workspace_path))
    assert other_rows[0]["run_id"] == other.run_id
    assert other_rows[0]["review_status"] == "not submitted"
    assert first_report.exists()


def test_cli_history_reports_empty_project(capsys, tmp_path) -> None:
    assert main(["history", "missing", "--workspace", str(tmp_path)]) == 0
    assert "No run history found for project 'missing'." in capsys.readouterr().out
