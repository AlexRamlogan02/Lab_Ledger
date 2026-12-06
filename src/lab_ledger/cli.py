import argparse
import warnings
from pathlib import Path

from lab_ledger.diffs import code_diff, notebook_at_commit, output_diff
from lab_ledger.report import generate_report
from lab_ledger.submissions import SubmissionIndex
from lab_ledger.summarize import build_mock_summary
from lab_ledger.validity import check_notebook_document


def process(notebook: str, workspace: str = "workspace") -> Path:
    root = Path(workspace)
    index = SubmissionIndex(root)
    snapshot = index.record(notebook)
    if snapshot["has_uncommitted_changes"]:
        warnings.warn(
            f"{snapshot['notebook']} has uncommitted changes; "
            "the report uses the last committed version.",
            RuntimeWarning,
        )

    validity = check_notebook_document(
        notebook_at_commit(notebook, snapshot["commit"])
    )
    code = code_diff(
        notebook,
        snapshot["prior_commit"],
        snapshot["commit"],
    )
    outputs = output_diff(
        notebook,
        snapshot["prior_commit"],
        snapshot["commit"],
    )
    summary = build_mock_summary(validity["status"], code, outputs)
    entry = {
        **snapshot,
        "status": validity["status"],
        "failing_cells": validity["failing_cells"],
        "code_diff": code,
        "output_diff": outputs,
        "summary": summary,
    }
    return generate_report([entry], root / "reports")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aw")
    subparsers = parser.add_subparsers(dest="command", required=True)
    process_parser = subparsers.add_parser("process")
    process_parser.add_argument("notebook")
    process_parser.add_argument(
        "--workspace",
        default="workspace",
        help="Workspace and submissions/reports directory.",
    )
    args = parser.parse_args(argv)
    if args.command == "process":
        report = process(args.notebook, args.workspace)
        print(report)
        return 0
    return 1
