import json
import subprocess
from pathlib import Path

import pytest

from lab_ledger.diffs import code_diff, output_diff
from lab_ledger.report import generate_report
from lab_ledger.submissions import SubmissionIndex
from lab_ledger.summarize import build_mock_summary, check_summary_boundary
from lab_ledger.validity import check_notebook_outputs


def write_notebook(path: Path, *, execution_count, outputs) -> None:
    path.write_text(
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "code",
                        "execution_count": execution_count,
                        "outputs": outputs,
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


def test_notebook_output_statuses(tmp_path) -> None:
    clean = tmp_path / "clean.ipynb"
    errored = tmp_path / "errored.ipynb"
    unknown = tmp_path / "unknown.ipynb"
    write_notebook(
        clean,
        execution_count=1,
        outputs=[{"output_type": "stream", "name": "stdout", "text": "ok\n"}],
    )
    write_notebook(
        errored,
        execution_count=1,
        outputs=[
            {
                "output_type": "error",
                "ename": "ValueError",
                "evalue": "synthetic failure",
                "traceback": [],
            }
        ],
    )
    write_notebook(unknown, execution_count=None, outputs=[])

    assert check_notebook_outputs(clean)["status"] == "ran without errors"
    assert check_notebook_outputs(errored) == {
        "status": "errors found",
        "failing_cells": ["cell 1 (ValueError)"],
    }
    assert check_notebook_outputs(unknown)["status"] == "not run / unknown"


def test_summary_boundary_rejects_interpretive_language() -> None:
    assert check_summary_boundary("The code and output changed.")
    assert not check_summary_boundary(
        "The result proves that the model is the best method."
    )
    summary = build_mock_summary(
        "ran without errors",
        "--- code",
        "--- output",
    )
    assert "execution status" in summary


def test_report_never_overwrites_existing_file(tmp_path) -> None:
    entry = {
        "notebook": "examples/test.ipynb",
        "commit": "0123456789abcdef",
        "status": "ran without errors",
        "summary": "Code and saved output were recorded.",
        "code_diff": "",
        "output_diff": "",
    }
    first = generate_report([entry], tmp_path)
    first.write_text("researcher edits", encoding="utf-8")
    second = generate_report([entry], tmp_path)

    assert second != first
    assert first.read_text(encoding="utf-8") == "researcher edits"


def test_submissions_use_most_recent_same_notebook(tmp_path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test User"],
        check=True,
    )
    notebook = repo / "examples" / "toy.ipynb"
    notebook.parent.mkdir()
    write_notebook(
        notebook,
        execution_count=1,
        outputs=[{"output_type": "stream", "name": "stdout", "text": "first\n"}],
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "first", "-q"],
        check=True,
    )
    index = SubmissionIndex(tmp_path / "workspace")
    first = index.record(notebook)

    write_notebook(
        notebook,
        execution_count=2,
        outputs=[{"output_type": "stream", "name": "stdout", "text": "second\n"}],
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "second", "-q"],
        check=True,
    )
    second = index.record(notebook)

    assert second["prior_commit"] == first["commit"]
    assert code_diff(notebook, first["commit"], second["commit"])
    assert "second" in output_diff(
        notebook,
        first["commit"],
        second["commit"],
    )
