import json
import os
import subprocess
import sys
from datetime import datetime as DateTime, timezone
from time import perf_counter

import pytest

from lab_ledger import ConfigMismatchError, RunStateError, Workspace
from lab_ledger.config import hash_config


def test_run_persists_checkpoints_and_final_output(tmp_path) -> None:
    workspace = Workspace(tmp_path / "workspace")
    run = workspace.start_run("toy project", {"seed": 3})

    run.checkpoint("prepared", {"rows": 4})
    result = run.iterate("fit", lambda: {"slope": 2.0})
    run.finish({"result": result})

    state_path = tmp_path / "workspace" / "runs" / run.run_id / "state.json"
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["config"] == {"seed": 3}
    assert saved["checkpoints"]["prepared"] == {"rows": 4}
    assert saved["completed_units"]["fit"] == {"slope": 2.0}
    assert saved["output"] == {"result": {"slope": 2.0}}
    assert saved["status"] == "finished"


def test_resume_in_a_separate_process_skips_completed_units(tmp_path) -> None:
    workspace_path = tmp_path / "workspace"
    run = Workspace(workspace_path).start_run("toy", {"seed": 10})
    run.iterate("first", lambda: {"value": 7})

    code = """
import os
import sys
from lab_ledger import Workspace

run = Workspace(sys.argv[1]).resume(sys.argv[2], {"seed": 10})
run.iterate("second", lambda: {"value": 8})
os._exit(73)
"""
    environment = os.environ.copy()
    repository_source = os.path.join(os.getcwd(), "src")
    environment["PYTHONPATH"] = os.pathsep.join(
        filter(None, [repository_source, environment.get("PYTHONPATH", "")])
    )
    interrupted = subprocess.run(
        [sys.executable, "-c", code, str(workspace_path), run.run_id],
        check=False,
        env=environment,
        capture_output=True,
        text=True,
    )
    assert interrupted.returncode == 73

    resumed = Workspace(workspace_path).resume(run.run_id, {"seed": 10})
    assert resumed.iterate(
        "first", lambda: (_ for _ in ()).throw(AssertionError("reran first"))
    ) == {"value": 7}
    assert resumed.iterate(
        "second", lambda: (_ for _ in ()).throw(AssertionError("reran second"))
    ) == {"value": 8}
    assert resumed.completed_units == {"first": {"value": 7}, "second": {"value": 8}}


def test_resume_rejects_changed_config(tmp_path) -> None:
    workspace = Workspace(tmp_path / "workspace")
    run = workspace.start_run("toy", {"seed": 10})

    with pytest.raises(ConfigMismatchError, match="configuration hash differs"):
        workspace.resume(run.run_id, {"seed": 11})


def test_duplicate_configs_are_labeled_but_runnable(tmp_path) -> None:
    workspace = Workspace(tmp_path / "workspace")
    first = workspace.start_run("toy", {"seed": 10})
    duplicate = workspace.start_run("other project", {"seed": 10})

    assert first.run_id != duplicate.run_id
    assert not first.duplicate
    assert duplicate.duplicate
    assert duplicate.duplicate_of == first.run_id
    assert duplicate.iterate("still-runs", lambda: 5) == 5


def test_failed_unit_can_be_retried_and_finished_run_cannot_resume(tmp_path) -> None:
    workspace = Workspace(tmp_path / "workspace")
    run = workspace.start_run("toy", {"seed": 10})

    def fail() -> int:
        raise RuntimeError("interrupted")

    with pytest.raises(RuntimeError, match="interrupted"):
        run.iterate("fit", fail)
    assert run.iterate("fit", lambda: 9) == 9
    run.finish({"value": 9})

    with pytest.raises(RunStateError, match="not running"):
        workspace.resume(run.run_id, {"seed": 10})


def test_run_id_uses_config_hash_and_collision_counter(tmp_path, monkeypatch) -> None:
    import lab_ledger.workspace as workspace_module

    class FixedDateTime:
        @staticmethod
        def now(tz):
            return DateTime(2026, 11, 29, 19, 0, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(workspace_module, "datetime", FixedDateTime)
    workspace = Workspace(tmp_path / "workspace")

    first = workspace.start_run("toy", {"seed": 10})
    second = workspace.start_run("toy", {"seed": 10})

    assert first.run_id.endswith(first.config_hash[:8])
    assert second.run_id == f"{first.run_id}-1"


def test_duplicate_check_finishes_within_three_seconds_for_thousand_runs(
    tmp_path,
) -> None:
    runs_dir = tmp_path / "workspace" / "runs"
    runs_dir.mkdir(parents=True)

    for seed in range(1000):
        config = {"seed": seed}
        config_digest = hash_config(config)
        run_id = f"seed-{seed:04d}-20260101T000000Z-{config_digest[:8]}"
        run_dir = runs_dir / run_id
        run_dir.mkdir()
        state = {
            "schema_version": 1,
            "run_id": run_id,
            "project": f"seed-{seed}",
            "created_at": "2026-01-01T00:00:00Z",
            "config": config,
            "config_hash": config_digest,
            "duplicate": False,
            "duplicate_of": None,
            "status": "running",
            "checkpoints": {},
            "completed_units": {},
        }
        (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    started = perf_counter()
    result = Workspace(tmp_path / "workspace").start_run("new", {"seed": 1000})
    elapsed = perf_counter() - started

    assert not result.duplicate
    assert elapsed < 3.0


def test_write_retries_once_and_succeeds(tmp_path, monkeypatch) -> None:
    run = Workspace(tmp_path / "workspace").start_run("toy", {"seed": 10})
    storage = run._storage
    write_state_once = storage._write_state_once
    attempts = 0

    def fail_once(state_path, state):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OSError("temporary write failure")
        write_state_once(state_path, state)

    monkeypatch.setattr(storage, "_write_state_once", fail_once)

    run.checkpoint("prepared", {"ok": True})

    assert attempts == 2
    saved = json.loads(
        (tmp_path / "workspace" / "runs" / run.run_id / "state.json").read_text(
            encoding="utf-8"
        )
    )
    assert saved["checkpoints"]["prepared"] == {"ok": True}


def test_write_warns_and_raises_after_two_failures(tmp_path, monkeypatch) -> None:
    run = Workspace(tmp_path / "workspace").start_run("toy", {"seed": 10})
    storage = run._storage
    attempts = 0

    def always_fail(state_path, state):
        nonlocal attempts
        attempts += 1
        raise OSError("disk unavailable")

    monkeypatch.setattr(storage, "_write_state_once", always_fail)

    with pytest.warns(RuntimeWarning, match="after two attempts"):
        with pytest.raises(OSError, match="disk unavailable"):
            run.checkpoint("not-saved", {"ok": True})

    assert attempts == 2
    saved = json.loads(
        (tmp_path / "workspace" / "runs" / run.run_id / "state.json").read_text(
            encoding="utf-8"
        )
    )
    assert "not-saved" not in saved["checkpoints"]
