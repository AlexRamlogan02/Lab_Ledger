import argparse
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any

from lab_ledger.diffs import code_diff, notebook_at_commit, output_diff
from lab_ledger.report import generate_report
from lab_ledger.reviews import ReportReviewIndex
from lab_ledger.submissions import SubmissionIndex
from lab_ledger.summarize import build_mock_summary
from lab_ledger.validity import check_notebook_document
from lab_ledger.workspace import Workspace


def process(
    notebook: str,
    workspace: str = "workspace",
    run_id: str | None = None,
) -> Path:
    root = Path(workspace)
    run_state: dict[str, Any] | None = None
    if run_id is not None:
        run_state = Workspace(root).get_run_state(run_id)
        if run_state["status"] != "finished":
            raise ValueError(
                f"Cannot process a notebook linked to unfinished run {run_id!r}."
            )

    index = SubmissionIndex(root)
    snapshot = index.record(
        notebook,
        run_id=run_id,
        project=run_state["project"] if run_state else None,
    )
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
    report = generate_report([entry], root / "reports")
    ReportReviewIndex(root).register_pending(
        report,
        {
            "submission_id": snapshot["submission_id"],
            "run_id": run_id,
            "project": run_state["project"] if run_state else None,
            "notebook": snapshot["notebook"],
            "commit": snapshot["commit"],
            "execution_status": validity["status"],
        },
    )
    return report


def review_report(
    report_file: str,
    workspace: str = "workspace",
) -> tuple[dict[str, Any], bool]:
    return ReportReviewIndex(workspace).review(report_file)


def history(project: str, workspace: str = "workspace") -> list[dict[str, Any]]:
    root = Path(workspace)
    runs = Workspace(root).list_run_states(project)
    submissions = SubmissionIndex(root).list()
    reviews = ReportReviewIndex(root).list()
    reviews_by_submission = {
        record["submission_id"]: record
        for record in reviews
        if record.get("submission_id") is not None
    }

    rows: list[dict[str, Any]] = []
    for run in runs:
        linked_submissions = [
            submission
            for submission in submissions
            if submission.get("run_id") == run["run_id"]
        ]
        if not linked_submissions:
            rows.append(
                {
                    "timestamp": run["created_at"],
                    "run_id": run["run_id"],
                    "run_status": run["status"],
                    "notebook": None,
                    "commit": None,
                    "execution_status": None,
                    "review_status": "not submitted",
                    "report": None,
                }
            )
            continue

        for submission in linked_submissions:
            review = reviews_by_submission.get(submission.get("submission_id"))
            rows.append(
                {
                    "timestamp": submission["submitted_at"],
                    "run_id": run["run_id"],
                    "run_status": run["status"],
                    "notebook": submission["notebook"],
                    "commit": submission["commit"],
                    "execution_status": (
                        review.get("execution_status") if review else None
                    ),
                    "review_status": review["status"] if review else "report missing",
                    "report": review["path"] if review else None,
                }
            )
    return sorted(
        rows,
        key=lambda row: (
            datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")),
            row["run_id"],
        ),
    )


def _print_history(project: str, rows: list[dict[str, Any]]) -> None:
    if not rows:
        print(f"No run history found for project {project!r}.")
        return

    headings = (
        "UTC",
        "RUN ID",
        "RUN",
        "SUBMISSION",
        "EXECUTION",
        "REVIEW",
        "REPORT",
    )
    print("\t".join(headings))
    for row in rows:
        commit = row["commit"]
        submission = (
            f"{row['notebook']} @ {commit[:12]}"
            if row["notebook"] and commit
            else "-"
        )
        values = (
            row["timestamp"],
            row["run_id"],
            row["run_status"],
            submission,
            row["execution_status"] or "-",
            row["review_status"],
            row["report"] or "-",
        )
        print("\t".join(str(value) for value in values))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aw")
    subparsers = parser.add_subparsers(dest="command", required=True)
    process_parser = subparsers.add_parser("process")
    process_parser.add_argument("notebook")
    process_parser.add_argument(
        "--run-id",
        help="Link this submission to a finished run in the workspace.",
    )
    process_parser.add_argument(
        "--workspace",
        default="workspace",
        help="Workspace and submissions/reports directory.",
    )
    review_parser = subparsers.add_parser("review")
    review_parser.add_argument("report_file")
    review_parser.add_argument("--workspace", default="workspace")
    history_parser = subparsers.add_parser("history")
    history_parser.add_argument("project")
    history_parser.add_argument("--workspace", default="workspace")
    args = parser.parse_args(argv)
    if args.command == "process":
        report = process(args.notebook, args.workspace, args.run_id)
        print(report)
        return 0
    if args.command == "review":
        record, changed = review_report(args.report_file, args.workspace)
        action = "Reviewed" if changed else "Already reviewed"
        print(f"{action}: {record['path']}")
        return 0
    if args.command == "history":
        _print_history(args.project, history(args.project, args.workspace))
        return 0
    return 1
