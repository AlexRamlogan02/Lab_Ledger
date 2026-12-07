# Lab Ledger

[![Tests](https://img.shields.io/badge/tests-28%20passing-brightgreen)](#tests)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](#prerequisites)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

**Lab Ledger** keeps iterative research analysis runs from being lost and makes them reviewable. It saves run state outside the compute session so a disconnected Colab runtime does not force a full re-run, and it turns each committed notebook submission into a draft report (validity status, code and output diffs, descriptive summary) that the researcher must review before it goes anywhere.

> **Naming.** The project is **Lab Ledger**, the GitHub repository is `Lab_Ledger`, the Python package is `lab_ledger`, and the command-line tool is `aw` (short for *analysis workspace*).

> **Course context.** CEN5025 Final Project, a bounded prototype of the Solution Architecture (Persistent Analysis Workspace). All data in this repository is synthetic.

**Links**

- Repository: https://github.com/AlexRamlogan02/Lab_Ledger
- Solution Design Report: [solution_design_report.md](solution_design_report.md)
- Demonstration: see [Quickstart](#quickstart) and [the Colab workflow notebook](examples/research_workflow_colab.ipynb).
- AI assistance log: [docs/ai-assistance-log.md](docs/ai-assistance-log.md)
- Requirements traceability: [docs/traceability.md](docs/traceability.md)

---

## Contents

- [Lab Ledger](#lab-ledger)
  - [Contents](#contents)
  - [Problem and stakeholder value](#problem-and-stakeholder-value)
  - [What the prototype demonstrates](#what-the-prototype-demonstrates)
  - [Planned vs. implemented](#planned-vs-implemented)
  - [Architecture](#architecture)
  - [Prerequisites](#prerequisites)
  - [Setup](#setup)
  - [Configuration](#configuration)
  - [Quickstart](#quickstart)
    - [Python API summary](#python-api-summary)
  - [Exception paths](#exception-paths)
- [Using Lab Ledger in Colab](#using-lab-ledger-in-colab)
  - [Requirements](#requirements)
  - [1. Mount Drive and install Lab Ledger](#1-mount-drive-and-install-lab-ledger)
  - [2. Start a synthetic run and save a unit of work](#2-start-a-synthetic-run-and-save-a-unit-of-work)
  - [3. Resume and finish the run](#3-resume-and-finish-the-run)
  - [4. Process a committed synthetic notebook](#4-process-a-committed-synthetic-notebook)
  - [5. Inspect, review and view history](#5-inspect-review-and-view-history)
  - [Exception cases](#exception-cases)
  - [Other examples](#other-examples)
  - [Tests](#tests)
  - [Validation evidence](#validation-evidence)
  - [Data and privacy guidance](#data-and-privacy-guidance)
  - [AI assistance](#ai-assistance)
  - [Known limitations](#known-limitations)
  - [Roadmap](#roadmap)
  - [Contributing and license](#contributing-and-license)

---

## Problem and stakeholder value

Research based analyses is run iteratively in Google Colab. Three problems recur:

- **Disconnects cost work.** When a Colab session disconnects, in-memory state is lost and the whole algorithm must be re-run.
- **Review is complicated.** GitHub is built for reviewing code changes, not analysis outputs, and in practice the PI could not view the researcher's private repository. Because the lab communicates mostly in scheduled meetings, review effectively happens only at those meetings.
- **Reconstruction is manual.** Before each meeting the researcher rebuilds what changed since last time.

| Stakeholder | What Lab Ledger gives them |
|---|---|
| Researcher | Runs that survive a disconnect and can be resumed; duplicate-config labels; an automatic draft report of what changed |
| PI | A reviewed, reproducible record of what changed, which submissions ran cleanly, and what is still pending review |

**Human authority is retained by design.** Lab Ledger *never* selects models, interprets results, or marks anything as scientifically validated. Reports are drafts until the researcher explicitly reviews them.

## What the prototype demonstrates

One bounded end-to-end workflow, run on synthetic data:

1. **Persist** a run's configuration, checkpoints and finished output to a workspace (a Drive-mounted folder in Colab) with atomic writes and one retry.
2. **Resume** an interrupted run: completed work units return their saved result without re-executing.
3. **Label** repeated configurations as duplicates without blocking them.
4. **Process** a committed notebook (`aw process`): record a submission snapshot, check saved cell outputs, diff code and outputs against the previous submission of the same notebook, add a descriptive (mocked) summary, and write a new draft report. Existing reports are never overwritten.
5. **Review** a draft (`aw review`): the researcher explicitly records review. Editing a reviewed report returns it to *pending*.
6. **Inspect history** (`aw history`): a chronological view of runs, notebook status, review state and report path.

## Planned vs. implemented

Compared with the Solution Architecture:

| Planned component (requirements) | Status | Notes |
|---|---|---|
| Run persistence independent of Colab (FR-01, FR-02, NFR-01) | Implemented | Via a mounted-folder path with atomic replacement and retry-once warning. No native Drive API adapter. |
| Duplicate-config labeling, non-blocking (FR-03) | Implemented | Config hashing is stable (sorted keys, normalized numbers). |
| Notebook validity check (FR-04) | Implemented, with a change | Reads **saved outputs** of the committed notebook. Three labels: `ran without errors`, `errors found` (names the failing cell), `not run / unknown`. The third label was added after the Solution Architecture baseline. |
| Code and output diffs (FR-07, FR-08) | Implemented | Compared against the latest earlier submission of the same notebook path. |
| Plain-language diff summary (FR-09, NFR-10) | Implemented as a **mock** | Deterministic, descriptive-only summary. No hosted LLM. |
| Draft report, no overwrite (FR-06, FR-10) | Implemented, with a change | Generated on demand with `aw process`, not on a pre-meeting schedule. |
| Researcher review gate (NFR-06) | Implemented | `aw review`; edits reset status to pending. |
| Revision history (FR-13) | Implemented | `aw history PROJECT`. |
| No interpretation / no model selection (FR-12, FR-14) | Implemented as an absence of capability | Summaries are descriptive; nothing is marked validated. |
| GitHub-push trigger (FR-04, FR-07, FR-08) | **Deferred** | Replaced by a manual `aw process`. A GitHub Actions wrapper is on the roadmap. |
| Pre-meeting report 24h ahead (NFR-03) | **Deferred** | No scheduler. |
| Literature references on runs (FR-05) | **Deferred** | Not implemented; runs do not store literature references. |
| Embedded figures in reports (FR-11) | **Deferred** | Not implemented; draft reports are text only. |
| Native Drive adapter, hosted LLM | **Deferred** | See [Known limitations](#known-limitations). |

Rationale for each change is recorded in the Solution Design Report (section IV.D.3) and in [docs/ai-assistance-log.md](docs/ai-assistance-log.md).

## Architecture

```mermaid
flowchart LR
    R[Researcher in Colab] -->|start_run, iterate, checkpoint, finish| W[Workspace]
    W --> S[(Workspace folder on Drive: runs, submissions, reports, reviews)]
    R -->|commit notebook with saved outputs| G[Git clone]
    R -->|aw process| P[Submission processing]
    G --> P
    S --> P
    P --> V[Validity check]
    P --> D[Code and output diffs]
    D --> M[Mock summary]
    V --> A[Report assembler]
    D --> A
    M --> A
    A -->|new draft report, pending| S
    R -->|aw review| RV[Review record]
    RV --> S
    S -->|aw history| H[Project history]
```

| Component | Module | Responsibility |
|---|---|---|
| Workspace and run state | `workspace.py`, `storage/local.py` | Start, checkpoint, iterate, resume and finish runs; atomic writes with retry-once |
| Config hashing | `config.py` | Stable config normalization and hash; duplicate labeling |
| Submission index | `submissions.py` | Snapshots of committed notebooks, linked to runs by explicit run ID |
| Validity check | `validity.py` | Execution status from saved cell outputs |
| Diff engine | `diffs.py` | Code and output diffs against the prior submission |
| Summary | `summarize.py` | Descriptive-only mocked summary |
| Report assembler | `report.py` | Writes a new draft report; never overwrites |
| Review | `reviews.py` | Explicit review state; reset on edit |
| CLI | `cli.py` | `aw process`, `aw review`, `aw history` |
| Errors | `exceptions.py` | e.g. `ConfigMismatchError` |

Key control rules: a duplicate config never blocks a run; a failed write is retried exactly once and then raises with a `RuntimeWarning`; an errored notebook is still reported (labeled, never dropped); nothing is marked validated; reports are drafts until reviewed.

The planned architecture diagram is in the Solution Design Report (section V.A).

## Prerequisites

- Python 3.10 or newer (tested locally on 3.14.7 and 3.12.0; the Colab walkthrough is meant for Colab's Python 3.10+ and has not been run live)
- `git` on your PATH (`aw process` reads notebook history from Git)
- For the Colab workflow: a Google account and a Colab runtime
- No runtime dependencies; no network access needed for the default workflow

## Setup

```bash
git clone https://github.com/AlexRamlogan02/Lab_Ledger.git lab-ledger
cd lab-ledger
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Verify the install:

```bash
aw --help
python -m pytest
```

## Configuration

`.env.example` - As of this release, no env variables are necessary. Any future releases with environment variables will be updated here

## Quickstart

All commands use synthetic data.

**1. Create a finished run.** The example prints a run ID.

```bash
python examples/toy_regression.py
```

Run state is written under `workspace/runs/` (git-ignored). Pass a different path to `Workspace(path)` to store it elsewhere.

**2. Process a committed notebook and link it to the run.**

```bash
aw process examples/toy_regression.ipynb --workspace workspace --run-id RUN_ID
```

This records a submission snapshot, checks saved outputs, diffs against the previous submission of the same notebook, and writes a new draft under `workspace/reports/`. If the notebook has uncommitted changes, the command warns and uses the last committed version. The link to the run is explicit; Lab Ledger never guesses it.

**3. Read the draft, then record your review.**

```bash
aw review workspace/reports/report-YYYYMMDDTHHMMSSZ.md --workspace workspace
```

Review means a researcher read the draft. It does not validate the science and does not send anything to the PI. Editing a reviewed report returns it to *pending*.

**4. Check history.**

```bash
aw history toy-regression --workspace workspace
```

Expected output (abbreviated; run IDs and timestamps will differ):

```text
UTC	RUN ID	RUN	SUBMISSION	EXECUTION	REVIEW	REPORT
2026-12-06T18:21:44Z	toy-regression-20261206T182144Z-03452942	finished	-	-	not submitted	-
2026-12-06T18:21:44Z	toy-regression-20261206T182139Z-03452942	finished	examples/toy_regression.ipynb @ e0e3fcb32897	not run / unknown	pending	reports/report-20261206T182144Z.md
```

A sample draft report is in [examples/sample_report.md](examples/sample_report.md).

### Python API summary

| Call | What it does |
|---|---|
| `Workspace.start_run(project, config)` | Creates and persists a run. ID = project slug + UTC timestamp + first 8 config-hash characters (a counter resolves collisions). Repeated configs are labeled duplicates but still run. |
| `Run.checkpoint(name, value)` | Saves an intermediate JSON-compatible value |
| `Run.iterate(unit_id, callback)` | Runs a unit once and saves its result; on resume, completed units return the saved result without calling the callback |
| `Workspace.resume(run_id, config)` | Resumes an unfinished run; raises `ConfigMismatchError` if the config differs |
| `Run.finish(output)` | Persists final output; a finished run cannot be resumed |

Configs are normalized as compact sorted-key JSON: integral floats become integers, sets and frozensets are sorted, list order is kept.

## Exception paths

| Scenario | How to try it | Expected result |
|---|---|---|
| Notebook with a failing cell | `aw process examples/broken_cell.ipynb ...` | Report shows `errors found`, naming the failing cell and exception type; the report is still produced |
| Notebook with no saved outputs | `aw process examples/no_output.ipynb ...` | Report shows `not run / unknown` |
| Clean notebook | `aw process examples/clean.ipynb ...` | Report shows `ran without errors` |
| Changed config on resume | `ws.resume(run_id, {"seed": 99})` | `ConfigMismatchError` |
| Repeated config | Start two runs with the same config | Second run is labeled a duplicate and still runs |
| Failed write | Covered by the test suite | One retry, then `RuntimeWarning` and the write error is raised |
| Re-processing a notebook | Run `aw process` again | A new draft is created; the previous report is not overwritten |
| Editing a reviewed report | Edit the file, then `aw history` | Status returns to `pending` |

# Using Lab Ledger in Colab

This walkthrough shows how a researcher could use Lab Ledger in Google Colab. It runs a synthetic sensor-calibration analysis, saves fold checkpoints on Drive, then submits a committed notebook, inspects its draft report, records an explicit review, and checks project history.

A ready-to-run version is in [`examples/research_workflow_colab.ipynb`](examples/research_workflow_colab.ipynb). Upload it through **File > Upload notebook** if it is not yet on GitHub. In that notebook, set `SOURCE_REF` to any pushed commit or branch (for example `main`).

## Requirements

- A Google account and a Colab runtime
- Access to a Git repository containing the version of Lab Ledger you want to test
- Synthetic data only

Colab clones only committed and pushed changes. If the repository is private, authenticate with an appropriate GitHub method; never put credentials in the notebook.

Enter each code block below in a separate Colab cell. Commands starting with `%` or `!` are Colab notebook commands, not Python.

## 1. Mount Drive and install Lab Ledger

Mount Drive and approve the authorization prompt:

```python
from google.colab import drive
drive.mount("/content/drive")
```

Clone the repository into Colab's temporary filesystem, select a branch if necessary, and install the package:

```python
%cd /content
!git clone https://github.com/AlexRamlogan02/Lab_Ledger.git /content/lab-ledger
%cd /content/lab-ledger
# If needed, check out the branch containing your changes:
# !git checkout YOUR_BRANCH
%pip install -e ".[dev]"
```

If `/content/lab-ledger` already exists, skip the clone and run `%cd /content/lab-ledger` instead. For a fresh runtime, repeat the mount, clone and install steps. Choose the correct branch before installing.

Optionally run the automated tests:

```python
!python -m pytest -q
```

The clone and installed package live in Colab's temporary filesystem. Run state and reports below use Drive so they remain available after a runtime reset. Without a Drive-mounted workspace, Colab checkpoints can be lost.

## 2. Start a synthetic run and save a unit of work

```python
from pathlib import Path
from lab_ledger import Workspace

workspace_path = Path("<path to your colab notebook>")
ws = Workspace(workspace_path)
config = {"seed": 12}

run = ws.start_run("colab-demo", config)
run.iterate("fold-1", lambda: {"result": 42})

# Keep the ID on Drive so it can be recovered after restarting the runtime.
(workspace_path / "demo_run_id.txt").write_text(run.run_id, encoding="utf-8")
print("Saved run:", run.run_id)
```

This leaves the run unfinished, as if work had been interrupted. You can now restart the runtime to test persistence across a real restart. Afterward, repeat **step 1** to mount Drive, restore the clone and reinstall the package. Do **not** rerun step 2: it creates a new run and replaces the saved demo ID.

## 3. Resume and finish the run

This cell also works without restarting, but then it exercises only the resume API and does not by itself prove persistence across a runtime reset.

```python
from pathlib import Path
from lab_ledger import Workspace, ConfigMismatchError

workspace_path = Path("/content/drive/MyDrive/lab_ledger_colab_demo")
run_id = (workspace_path / "demo_run_id.txt").read_text(encoding="utf-8").strip()
ws = Workspace(workspace_path)
run = ws.resume(run_id, {"seed": 12})

def should_not_run():
    raise AssertionError("A completed unit was run again")

result = run.iterate("fold-1", should_not_run)
print("Restored completed unit:", result)

try:
    ws.resume(run_id, {"seed": 99})
except ConfigMismatchError as error:
    print("Changed config refused:", error)
else:
    raise AssertionError("Changed config was unexpectedly accepted")

run.finish({"result": result})
print("Finished run:", run_id)
```

The restored result should be `{'result': 42}`, and the changed configuration should be refused. A finished run cannot be resumed; rerun step 2 to start a new demo.

## 4. Process a committed synthetic notebook

This example links the finished run to the repository's synthetic notebook. The link is an explicit researcher choice; Lab Ledger does not verify that the notebook produced the run.

```python
import subprocess

def aw(*args):
    completed = subprocess.run(
        ["aw", *map(str, args)],
        check=True,
        capture_output=True,
        text=True,
    )
    if completed.stderr:
        print(completed.stderr)
    print(completed.stdout)
    return completed.stdout.strip()

report = aw(
    "process", "examples/clean.ipynb",
    "--workspace", workspace_path,
    "--run-id", run_id,
)
```

The command prints the new report path on Drive. Processing uses the last commit that touched the notebook, including its **saved outputs**, not unsaved Colab cell results. It warns if the working copy differs.

To process your own synthetic notebook, save a copy with its outputs inside the Git clone, commit it, and pass that path instead. A notebook saved only in Colab or Drive is not automatically committed. A notebook with no saved outputs is reported as `not run / unknown`.

## 5. Inspect, review and view history

Read the draft and inspect its pending status:

```python
print(Path(report).read_text(encoding="utf-8"))
aw("history", "colab-demo", "--workspace", workspace_path)
```

After personally reviewing the draft, explicitly record your review:

```python
aw("review", report, "--workspace", workspace_path)
aw("history", "colab-demo", "--workspace", workspace_path)
```

History should now show `reviewed`. Review does not validate scientific results or send a report to the PI. If you edit a reviewed report, the next history check returns it to `pending` until it is reviewed again.

## Exception cases

Process `examples/broken_cell.ipynb` and `examples/no_output.ipynb` with the same workspace and run ID. Their reports should show `errors found` (naming the failing cell) and `not run / unknown`, respectively. Processing again creates a new draft rather than overwriting the previous one.

## Other examples

The [synthetic regression notebook](examples/toy_regression.ipynb) is another example. Change its `Workspace("workspace")` to a Drive-mounted path when running it in Colab, because its default relative path is temporary.

## Tests

```bash
python -m pytest
```

Latest run: **28 passed** (Python 3.14.7, pytest 9.2.0, macOS); the suite also passes on Python 3.12.0.

| File | Tests | Covers |
|---|---|---|
| `tests/test_workspace.py` | 9 | Run lifecycle, checkpoints, resume, duplicate labels, persistence and write-retry behavior |
| `tests/test_config.py` | 5 | Config normalization and hashing |
| `tests/test_submissions.py` | 7 | Submission snapshots, validity labels, diffs, report generation |
| `tests/test_cli.py` | 7 | `aw process`, `aw review`, `aw history` |

Requirement-to-test coverage is in [docs/traceability.md](docs/traceability.md).

## Validation evidence

| Scenario | Expected | Observed | Evidence |
|---|---|---|---|
| Unit tests | All pass | 28 passed | Test output above |
| Colab runtime restart, then resume | Completed unit restored without re-running; changed config refused | Covered by tests and a local restart simulation; live Colab not yet run | `tests/test_workspace.py` |
| Broken-cell notebook | `errors found`, failing cell named, still reported | `errors found`, report created with a failing-cells section | Local `aw process` on `examples/broken_cell.ipynb`; `tests/test_cli.py` |
| No-output notebook | `not run / unknown` | `not run / unknown` | Local `aw process` on `examples/no_output.ipynb` |
| Edit after review | Status returns to pending | Pending after editing a reviewed report | Local `aw review`, edit, then `aw history`; `tests/test_cli.py` |
| Re-processing | New report, old one untouched | New timestamped report; earlier reports remained | Local repeat `aw process`; report count increased |
| Live Colab research workflow | A finished run is linked to a saved notebook, a draft is produced, review is explicit, and history updates | A second submission ran without errors, was linked to its run, and moved from `pending` to `reviewed`; the earlier errored submission stayed `pending` | Colab output below and the [draft report](docs/colab_draft_report_evidence.md) |

Testing was performed in a simulated research environment using synthetic data. Runs were simulated on a local macOS machine using temporary Git repositories and workspaces, with interrupted-then-resumed runs and committed example notebooks. The Colab research workflow was then run live on synthetic data with Drive-backed state; its review and history output is shown below.

**Colab output.** Run with `!aw review <report> --workspace <workspace>` followed by `!aw history sensor-calibration-demo --workspace <workspace>`, as in the review and history steps of [examples/research_workflow_colab.ipynb](examples/research_workflow_colab.ipynb):

```text
Reviewed: reports/report-20261206T182553Z.md
UTC	RUN ID	RUN	SUBMISSION	EXECUTION	REVIEW	REPORT
2026-12-06T13:51:43Z	sensor-calibration-demo-20261206T135143Z-ded28710	finished	-	-	not submitted	-
2026-12-06T17:02:08.446531Z	sensor-calibration-demo-20261206T170110Z-ded28710	finished	sensor_research.ipynb @ 5177c29aeaa0	errors found	pending	reports/report-20261206T170208Z.md
2026-12-06T18:24:28.122763Z	sensor-calibration-demo-20261206T182428Z-ded28710	running	-	-	not submitted	-
2026-12-06T18:25:53.842112Z	sensor-calibration-demo-20261206T182445Z-ded28710	finished	sensor_research.ipynb @ d72cfa3d7d9b	ran without errors	reviewed	reports/report-20261206T182553Z.md
```

**Draft report from the same run** (shortened: the diff bodies are single very long lines of JSON and are omitted; the full excerpt is in [docs/colab_draft_report_evidence.md](docs/colab_draft_report_evidence.md)):

```markdown
# Lab Ledger Draft Report

> Draft for researcher review. Processing alone does not validate results.

## sensor_research.ipynb @ `d72cfa3d7d9b`

**Execution status:** ran without errors

**Run ID:** `sensor-calibration-demo-20261206T182445Z-ded28710`

**Summary:** This submission has execution status: ran without errors. Code changes are present. Saved output changes are present.

### Code diff
--- 5177c29aeaa0ac7e9bd3faaf8b5baa0282076e5d:sensor_research.ipynb
+++ d72cfa3d7d9b960e7ace337134a0c232a641811d:sensor_research.ipynb
@@ -1 +1 @@
[diff body omitted]

### Output diff
--- 5177c29aeaa0ac7e9bd3faaf8b5baa0282076e5d outputs
+++ d72cfa3d7d9b960e7ace337134a0c232a641811d outputs
@@ -11,10 +11,11 @@
[diff body omitted]
```

Reading the output: the first submission was processed before the notebook was saved with results, so it is `errors found` and remains `pending`. The `running` row is an interrupted run that was never finished. The latest submission ran without errors and was explicitly reviewed. In that run the code and output diffs were hard to read because Colab saves notebooks as one long line of JSON.

## Data and privacy guidance

- Everything in this repository is **synthetic**. Do not commit real lab data, personal data, credentials or keys.
- `workspace/` (run state, submissions, reports, reviews) is git-ignored so local state is never committed.
- The default workflow is offline and sends no data over the network.
- On Colab, reports and run state live in your private Drive folder. Share that folder only with authorized lab members.
- A hosted LLM is intentionally not wired in. Using one would require defining which diff text may leave the lab environment, with PI approval.

## AI assistance

AI tools were used to propose code, tests, documentation and alternatives. Every output was treated as a candidate and reviewed, run and corrected by the author. The log of material AI assistance, rejected or revised outputs, and validation work is in [docs/ai-assistance-log.md](docs/ai-assistance-log.md).

## Known limitations

- **Manual trigger.** Processing is a manual `aw process` on a committed notebook, not an automatic GitHub-push trigger.
- **Saved outputs only.** The validity check reads outputs saved in the committed notebook, not live Colab cell results. It reports what ran, not whether results are scientifically valid.
- **Mocked summaries.** Summaries come from a deterministic mock, not a language model.
- **No scheduling.** Reports are not generated automatically ahead of meetings.
- **Explicit run linking.** Notebook submissions are linked to runs by `--run-id`; Lab Ledger does not verify that the notebook produced the run.
- **Mounted-folder storage.** Drive is used through a mounted path. There is no native Drive API adapter.
- **Synthetic data only.** Not evaluated on real lab data.
- **Python versions.** Tested on Python 3.14.7 and 3.12.0; Python 3.10, 3.11 and 3.13 are supported by the package metadata but untested here.
- **No literature references or figures.** Runs do not store literature references and reports do not embed figures.

## Roadmap

Deferred, in rough priority order. Details of the intended research-experience benefits are in the roadmap section of the Solution Design Report (section XII.C).

1. **Colab-native submissions:** `ws.submit("added covariate X")` to save the notebook with outputs, commit, push and record the run-to-commit link in one call.
2. **Data checkpoints:** `run.save_frame("cleaned", df)` to keep Parquet-backed DataFrames with a run so working data survives a disconnect.
3. **GitHub Actions wrapper** to run `aw process` on push.
4. **Native Drive adapter** with direct API access.
5. **Hosted LLM summaries**, once an approved data-handling policy exists.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md) for the local test workflow. Licensed under the [MIT License](LICENSE).