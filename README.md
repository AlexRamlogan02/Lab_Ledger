# RunKeeper

RunKeeper is a local-first foundation for saving and resuming synthetic notebook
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
retry also fails, RunKeeper emits a `RuntimeWarning` and raises the write error.

See [examples/toy_regression.ipynb](examples/toy_regression.ipynb) for the
notebook version of the synthetic demo.

## Tests

```bash
python -m pytest
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the local test workflow.

## Future work

Notebook submission processing, validation, diffs, reports, CLI review/history,
GitHub Actions, a dedicated Drive adapter, and hosted LLM integration are
deferred. The default workflow remains synthetic-only and offline.
