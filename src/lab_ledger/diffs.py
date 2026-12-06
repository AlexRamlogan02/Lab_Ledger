import difflib
import json
import subprocess
from pathlib import Path
from typing import Any


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def find_git_root(path: str | Path) -> Path:
    candidate = Path(path).resolve()
    start = candidate if candidate.is_dir() else candidate.parent
    try:
        result = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        )
        return Path(result.stdout.strip())
    except subprocess.CalledProcessError as error:
        raise ValueError(f"{candidate} is not inside a Git repository.") from error


def notebook_at_commit(notebook: str | Path, commit: str) -> dict[str, Any]:
    path = Path(notebook).resolve()
    repo = find_git_root(path)
    relative = path.relative_to(repo).as_posix()
    document = json.loads(_git(repo, "show", f"{commit}:{relative}"))
    if not isinstance(document, dict):
        raise ValueError(f"Committed notebook {relative} is not a JSON object.")
    return document


def code_diff(
    notebook: str | Path,
    old_commit: str | None,
    new_commit: str,
) -> str:
    path = Path(notebook).resolve()
    repo = find_git_root(path)
    relative = path.relative_to(repo).as_posix()
    old_text = ""
    if old_commit:
        try:
            old_text = _git(repo, "show", f"{old_commit}:{relative}")
        except subprocess.CalledProcessError:
            old_text = ""
    new_text = _git(repo, "show", f"{new_commit}:{relative}")
    return "".join(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"{old_commit or 'no prior submission'}:{relative}",
            tofile=f"{new_commit}:{relative}",
        )
    )


def _output_text(document: dict) -> list[str]:
    lines: list[str] = []
    for index, cell in enumerate(document.get("cells", []), start=1):
        if cell.get("cell_type") != "code":
            continue
        lines.append(f"Cell {index}:")
        for output in cell.get("outputs", []) or []:
            output_type = output.get("output_type")
            if output_type == "stream":
                lines.extend(str(output.get("text", "")).splitlines())
            elif output_type == "error":
                lines.append(
                    f"{output.get('ename', 'Error')}: "
                    f"{output.get('evalue', '')}"
                )
            elif output_type in {"execute_result", "display_data"}:
                data = output.get("data", {})
                text = data.get("text/plain")
                if isinstance(text, list):
                    lines.extend(text)
                elif text:
                    lines.append(str(text))
        lines.append("")
    return lines


def output_diff(
    notebook: str | Path,
    old_commit: str | None,
    new_commit: str,
) -> str:
    import json

    path = Path(notebook).resolve()
    repo = find_git_root(path)
    relative = path.relative_to(repo).as_posix()
    if old_commit:
        try:
            old_document = json.loads(
                _git(repo, "show", f"{old_commit}:{relative}")
            )
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            old_document = {}
    else:
        old_document = {}
    new_document = json.loads(_git(repo, "show", f"{new_commit}:{relative}"))
    return "".join(
        difflib.unified_diff(
            _output_text(old_document),
            _output_text(new_document),
            fromfile=f"{old_commit or 'no prior submission'} outputs",
            tofile=f"{new_commit} outputs",
            lineterm="\n",
        )
    )
