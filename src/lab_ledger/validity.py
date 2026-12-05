import json
from pathlib import Path


def check_notebook_outputs(notebook: str | Path) -> dict[str, str | list[str]]:
    path = Path(notebook)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read notebook {path}: {error}") from error

    failing: list[str] = []
    saw_outputs = False
    for index, cell in enumerate(document.get("cells", []), start=1):
        if cell.get("cell_type") != "code":
            continue
        outputs = cell.get("outputs")
        if outputs:
            saw_outputs = True
        for output in outputs or []:
            if output.get("output_type") == "error":
                name = output.get("ename")
                failing.append(f"cell {index}" + (f" ({name})" if name else ""))

    if failing:
        return {"status": "errors found", "failing_cells": failing}
    if saw_outputs:
        return {"status": "ran without errors", "failing_cells": []}
    return {"status": "not run / unknown", "failing_cells": []}
