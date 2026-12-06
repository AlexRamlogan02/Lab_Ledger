# Lab Ledger

Lab Ledger is a local-first foundation for saving and resuming synthetic notebook
analysis runs. Part 1 provides stable configuration hashing, duplicate labels,
atomic local persistence with retry-once warnings, checkpoints, and resumable
work units. Configs use compact sorted-key JSON; integral floats normalize to
integers, sets/frozensets are sorted, and list order is retained. It has no
runtime dependencies and does not send data over the network.

## Setup

Requires Python 3.10 or newer.

Create and activate a virtual environment from the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows (PowerShell), use `py -m venv .venv` and
`.\.venv\Scripts\Activate.ps1` instead.

Install the package and development dependencies:

```bash
python -m pip install -e ".[dev]"
```

## Using in Colab

For an example of how a researcher could use the project, open
[`examples/research_workflow_colab.ipynb`](examples/research_workflow_colab.ipynb).
It runs a synthetic sensor-calibration analysis, saves fold checkpoints on
Drive, and demonstrates submitting the saved notebook, inspecting its draft,
explicitly reviewing it, and checking project history. Upload the local
notebook through **File > Upload notebook** if it is not yet on GitHub. It
uses synthetic data. Set its `SOURCE_REF` to a pushed commit containing Part 3
and the Python import fix; Colab cannot clone uncommitted local changes.

This walkthrough uses synthetic data. You need a Google account, a Colab
runtime, and access to a Git repository containing the version of Lab Ledger
you want to test. Colab clones only committed and pushed changes. If the
repository is private, authenticate using an appropriate GitHub method; never
put credentials in the notebook.

Enter each code block below in a separate Colab cell. Commands using `%` and
`!` are Colab notebook commands, not Python scripts.

### 1. Mount Drive and install Lab Ledger

Mount Drive and approve the authorization prompt:

```python
from google.colab import drive
drive.mount("/content/drive")
```

Clone the repository into Colab's temporary filesystem, select the branch
containing your changes if necessary, and install the package:

```python
%cd /content
!git clone https://github.com/AlexRamlogan02/RunKeeper.git
%cd /content/RunKeeper
# If needed, check out the branch containing your changes:
# !git checkout YOUR_BRANCH
%pip install -e ".[dev]"
```

If `/content/RunKeeper` already exists, skip the clone and run
`%cd /content/RunKeeper` instead. For a fresh runtime, repeat the mount, clone,
and install steps. Choose the correct branch before installing.

Optionally run the automated tests:

```python
!python -m pytest -q
```

The clone and installed package live in Colab's temporary filesystem. Run
state and reports below use Drive so they remain available after a runtime
reset. Without a Drive-mounted workspace, Colab checkpoints can be lost.

### 2. Start a synthetic run and save a unit of work

```python
from pathlib import Path
from lab_ledger import Workspace

workspace_path = Path("/content/drive/MyDrive/lab_ledger_colab_demo")
ws = Workspace(workspace_path)
config = {"seed": 12}

run = ws.start_run("colab-demo", config)
run.iterate("fold-1", lambda: {"result": 42})

# Keep the ID on Drive so it can be recovered after restarting the runtime.
(workspace_path / "demo_run_id.txt").write_text(run.run_id, encoding="utf-8")
print("Saved run:", run.run_id)
```

This leaves the run unfinished, as if work had been interrupted. You can now
restart the runtime to test persistence across a real restart. Afterward,
repeat **step 1** to mount Drive, restore the clone, and reinstall the package.
Do **not** rerun step 2: it creates a new run and replaces the saved demo ID.

### 3. Resume and finish the run

The following cell also works without restarting; it exercises the resume API
but does not by itself prove persistence across a runtime reset:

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

The restored result should be `{'result': 42}` and the changed configuration
should be refused. A finished run cannot be resumed; rerun step 2 to start a
new demo.

### 4. Process a committed synthetic notebook

This example links the finished run to the repository's existing synthetic
notebook. The link is an explicit researcher choice; Lab Ledger does not verify
that the notebook produced the run.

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

The command prints the new report path on Drive. Processing uses the last
commit that touched the notebook, including its **saved outputs**, not unsaved
Colab cell results. It warns if the working copy differs. To process your own
synthetic notebook, save a copy with its outputs inside the Git clone, commit
it, and pass that path instead. A notebook saved only in Colab or Drive is not
automatically committed. A notebook with no saved outputs is reported as
`not run / unknown`.

### 5. Inspect, review, and view history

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

History should now show `reviewed`. Review does not validate scientific
results or send a report to the PI. If you edit a reviewed report, the next
history check returns it to `pending` until it is reviewed again.

To try the exception cases, process `examples/broken_cell.ipynb` and
`examples/no_output.ipynb` with the same workspace and run ID. Their reports
should show `errors found` (with the failing cell) and `not run / unknown`,
respectively. Processing again creates a new draft rather than overwriting
the previous one.

The [synthetic regression notebook](examples/toy_regression.ipynb) is another
example; change its `Workspace("workspace")` to a Drive-mounted path when
running it in Colab. Its default relative path is temporary.

## Run the synthetic example

```bash
python examples/toy_regression.py
```

Run state is written beneath `workspace/runs/` by default. Pass a different
directory to `Workspace(path)` to store it elsewhere. The workspace is ignored
by Git so local run state is not committed.

`Workspace.start_run(project, config)` creates and persists a run. Its ID
contains the project slug, UTC timestamp, and first eight config-hash characters;
a counter distinguishes collisions. Repeated configs are labeled as duplicates
but still run. `Run.checkpoint(name, value)` saves an intermediate value.
`Run.iterate(unit_id, callback)` runs a unit once and saves its JSON-compatible
result; after interruption, resume the same run with
`Workspace.resume(run_id, config)` and completed units return their saved result
without calling the callback again. A configuration mismatch raises
`ConfigMismatchError`. Call `Run.finish(output)` to persist final output.

Writes use an atomic file replacement. A failed write is retried once; if the
retry also fails, Lab Ledger emits a `RuntimeWarning` and raises the write error.

See [examples/toy_regression.ipynb](examples/toy_regression.ipynb) for the
notebook version of the synthetic demo.

## Process a committed notebook submission

After committing a synthetic notebook, process its last commit with:

```bash
python examples/toy_regression.py
# Replace RUN_ID with the ID printed by the example.
aw process examples/toy_regression.ipynb --workspace workspace --run-id RUN_ID
```

`aw process` records a snapshot in `workspace/submissions.json`, checks saved
cell outputs, compares code and saved outputs with the latest earlier
submission of the same notebook path, creates a descriptive mocked summary,
and writes a new draft under `workspace/reports/`. Pass the run ID printed by
the example to link the submission to a finished persisted run. This link is
explicit; Lab Ledger does not guess based on matching configurations. Processing
never overwrites an existing report or marks any result as validated.

The execution check uses three labels:

- `ran without errors`
- `errors found`
- `not run / unknown`

Errored reports name the failing cell and its reported exception type.

The prior-version lookup uses the submission index, not the branch or its
current `HEAD`. If the notebook has uncommitted changes, the command warns and
continues using the last committed version for its status, metadata, and diffs.

## Review reports and inspect history

Reports are pending review when generated. Review one explicitly using the
report path printed by `aw process`:

```bash
# Replace the path with the one printed by aw process.
aw review workspace/reports/report-YYYYMMDDTHHMMSSZ.md --workspace workspace
```

Review state is stored in `workspace/report_reviews.json`; the report contents
are not edited. Reviewing means a researcher reviewed the draft, not that
results are scientifically validated. If the report is edited after review,
its status returns to pending until reviewed again.

List runs and linked notebook submissions for a project:

```bash
aw history toy-regression --workspace workspace
```

History is chronological and includes run status, notebook execution status,
report review state, and report path. It includes notebook submissions linked
with `aw process --run-id`; runs without a submission remain visible, while
unlinked submissions are not assigned to a project.

See [examples/sample_report.md](examples/sample_report.md) for an illustrative
draft and [docs/traceability.md](docs/traceability.md) for requirement-to-test
coverage.

## Tests

```bash
python -m pytest
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the local test workflow.

### Future work

The MVP covers reliable run state (checkpoint, resume, duplicate labeling) and, in later parts, manual submission processing and researcher review. The following are deliberately deferred.

### Colab-native submissions

Today, a researcher commits a notebook themselves and then runs `aw process`. A planned extension makes a submission a single, explicit action from inside the Colab session:

```python
ws.submit("added covariate X")
```

`submit()` would save the notebook with its outputs into the project's cloned repository, commit it, push it to GitHub, and record a snapshot that links the run ID to the commit SHA.

**How this improves the research experience**

- **Fewer manual steps.** Researchers no longer save the notebook, switch to Git, write a commit, and then run `aw process`. One call from inside Colab replaces that sequence, so there are fewer places to make a mistake or forget a step.
- **No guessing which commit belongs to which run.** Today the run link is supplied by hand with `--run-id`. Because `submit()` creates the commit and records the run ID together, history is accurate by construction.
- **Notebook outputs are never lost.** The notebook is saved with its outputs at submission time, so the version that gets processed is the one the researcher actually ran, not a stale or unsaved copy.
- **Clear comparisons.** "Explicitly submitted" means created by `submit()`, so diffs always compare against a known earlier submission instead of whichever commit touched the file last.
- **A readable project history.** Each submission carries the researcher's own message, such as "added covariate X", so history and reports show why the analysis changed, not just that it did.
- **Work stays on GitHub.** Pushing at submission time protects against runtime resets and gives collaborators and the PI a shared, versioned record without leaving Colab.
- **Easier for newcomers.** Researchers who are not comfortable with Git can still keep a full version history.

### Data checkpoints (Parquet folder management)

Today, checkpoints store small JSON values. A planned extension lets a researcher save DataFrames with a run so they can recover their working data after a Colab disconnect without tracking Parquet paths by hand:

```python
run.save_frame("cleaned", df)
frames = ws.resume(run_id, config).load_frames()
```

Lab Ledger would manage a Parquet folder for each run, keep a record of each dataset's name, location, shape, and save time, and update the saved files whenever a frame is saved again. On resume it would report what was recovered, for example `cleaned (58 x 8)`.

**How this improves the research experience**

- **Disconnects stop costing work.** A Colab runtime reset no longer means re-running cleaning and transformation steps to rebuild DataFrames.
- **No file bookkeeping.** Researchers don't need to remember which Parquet files exist, where they are on Drive, or what they were called, and they don't need to rewrite imports whenever new data is added.
- **Recovery is clear.** On resume, Lab Ledger lists the recovered datasets by name, so the researcher knows what is available before continuing.
- **Changes are kept.** Saving again updates the stored Parquet files, so alterations and transformations made during the analysis are preserved.
- **Work stays organized.** Datasets live with the run that produced them, which keeps projects tidy and makes it easier to pick up work days later or share it with a collaborator.
- **Fits the existing workflow.** Recovered data comes from the same run, config, and history that Lab Ledger already tracks, so partial work is easy to tell apart from a completed, reviewed submission.

### Other deferred items

- **GitHub Actions wrapper:** run the same `aw process` command automatically on push, once a remote handoff exists.
- **Dedicated Drive adapter:** Drive currently works through a mounted path. A native adapter would add direct API access.
- **Hosted LLM summaries:** the MVP uses a mocked, descriptive-only summary. A hosted model would require defining which diff text may leave the lab environment, with approval from the PI.
- **Real lab data:** the prototype uses synthetic data only, consistent with the lab's confidentiality practices.
