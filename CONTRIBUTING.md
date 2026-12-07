# Contributing

Contributions to Lab-Ledger are welcome, including bug fixes, tests,
documentation, and proposed features. For a larger change, open an issue
describing the problem and approach before implementing it.

## Development setup

Use Python 3.10 or newer and Git. Clone the repository (or your fork), create
a branch, and set up a virtual environment:

```bash
git clone https://github.com/AlexRamlogan02/Lab_Ledger.git lab-ledger
cd lab-ledger
git switch -c my-change
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, create and activate the environment with
`py -m venv .venv` and `.\.venv\Scripts\Activate.ps1`. Then install the package
and test dependencies:

```bash
python -m pip install -e ".[dev]"
```

The editable install provides the `aw` command and picks up local source
changes. See the [README](README.md) for a synthetic local demo and a Colab
walkthrough.

## Project map

- [`src/lab_ledger/workspace.py`](src/lab_ledger/workspace.py) and
  [`storage/local.py`](src/lab_ledger/storage/local.py): runs, checkpoints,
  resume, and local persistence.
- [`config.py`](src/lab_ledger/config.py): configuration normalization and
  hashing.
- [`submissions.py`](src/lab_ledger/submissions.py),
  [`validity.py`](src/lab_ledger/validity.py), and
  [`diffs.py`](src/lab_ledger/diffs.py): committed notebook snapshots, output
  status, and diffs.
- [`summarize.py`](src/lab_ledger/summarize.py),
  [`report.py`](src/lab_ledger/report.py), and
  [`reviews.py`](src/lab_ledger/reviews.py): mocked summaries, draft reports,
  and explicit review state.
- [`cli.py`](src/lab_ledger/cli.py): `aw process`, `aw review`, and `aw history`.
- [`tests/`](tests/) contains automated tests; [`examples/`](examples/)
  contains synthetic notebooks and the regression demo.

## Making changes

1. Keep changes focused and follow existing Python and test patterns.
2. Add focused tests for new behavior and relevant failure paths. Use temporary
   workspaces and synthetic notebook data rather than a contributor's own data.
3. Update the [README](README.md) and
   [traceability matrix](docs/traceability.md) when commands, behavior, or
   requirement coverage change. Record material AI assistance in the
   [assistance log](docs/ai-assistance-log.md).
4. Run the relevant tests and review the diff before opening a pull request.

Preserve the current safety boundaries: processing reads committed notebook
versions and does not validate results; reports are drafts until explicitly
reviewed; and regenerated reports must not overwrite edits. Resume must reject
a changed configuration. Keep the default workflow local, offline, and
synthetic-only. Hosted models, automated push processing, a dedicated Drive
adapter, and real research data are deferred; discuss changes to these
boundaries before implementing them.

## Testing

Run a focused test file while developing, for example:

```bash
python -m pytest tests/test_workspace.py
```

Before submitting, run the full suite:

```bash
python -m pytest
```

Git is required for notebook-submission tests. The test suite uses temporary
repositories and workspaces; it does not require Colab or network services.
If a change affects Colab, manually follow the README walkthrough and describe
what you verified.

## Submitting a change

Commit your branch and open a pull request. Describe the problem, your change,
and the tests or manual checks you ran; note any limitations or documentation
updates. If you use a fork, push the branch to your fork before opening the
pull request.

Before committing, check `git status` and your diff. Do not commit workspace
state, credentials, personal information, or real research data. The local
`workspace/` directory is ignored by Git, but other paths may not be.
