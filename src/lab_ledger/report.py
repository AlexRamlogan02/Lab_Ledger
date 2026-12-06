from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping


def generate_report(
    entries: Iterable[Mapping[str, object]],
    report_dir: str | Path,
) -> Path:
    output_dir = Path(report_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_path = output_dir / f"report-{stamp}.md"
    counter = 1
    while report_path.exists():
        report_path = output_dir / f"report-{stamp}-{counter}.md"
        counter += 1

    lines = [
        "# Lab Ledger Draft Report",
        "",
        "> Draft for researcher review. Processing alone does not validate results.",
        "",
    ]
    entries = list(entries)
    if not entries:
        lines.extend(["No submissions were pending report generation.", ""])
    for entry in entries:
        failing_cells = entry.get("failing_cells", [])
        lines.extend(
            [
                f"## {entry['notebook']} @ `{str(entry['commit'])[:12]}`",
                "",
                f"**Execution status:** {entry['status']}",
                "",
            ]
        )
        if entry.get("run_id"):
            lines.extend([f"**Run ID:** `{entry['run_id']}`", ""])
        if failing_cells:
            lines.extend(
                [
                    "**Failing cells:**",
                    "",
                    *[f"- {cell}" for cell in failing_cells],
                    "",
                ]
            )
        lines.extend(
            [
                f"**Summary:** {entry['summary']}",
                "",
                "### Code diff",
                "",
                "```diff",
                str(entry["code_diff"]).rstrip(),
                "```",
                "",
                "### Output diff",
                "",
                "```diff",
                str(entry["output_diff"]).rstrip(),
                "```",
                "",
            ]
        )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
