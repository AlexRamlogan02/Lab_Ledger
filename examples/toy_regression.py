from time import perf_counter

from lab_ledger import Workspace


folds = [
    [(0.0, 1.0), (1.0, 3.0)],
    [(2.0, 5.0), (3.0, 7.0)],
]
config = {"folds": folds, "model": "y = slope * x + intercept"}
workspace = Workspace("workspace")
run = workspace.start_run("toy-regression", config)


def fit_line(observations: list[tuple[float, float]]) -> dict[str, float]:
    mean_x = sum(x for x, _ in observations) / len(observations)
    mean_y = sum(y for _, y in observations) / len(observations)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in observations) / sum(
        (x - mean_x) ** 2 for x, _ in observations
    )
    return {"slope": slope, "intercept": mean_y - slope * mean_x}


compute_started = perf_counter()
fold_results = [
    run.iterate(
        f"fold-{index}",
        lambda observations=fold: fit_line(observations),
    )
    for index, fold in enumerate(folds, start=1)
]
compute_seconds = perf_counter() - compute_started

resumed = workspace.resume(run.run_id, config)
resume_started = perf_counter()
for index, fold in enumerate(folds, start=1):
    resumed.iterate(
        f"fold-{index}",
        lambda observations=fold: fit_line(observations),
    )
resume_seconds = perf_counter() - resume_started

fit = {
    "slope": sum(result["slope"] for result in fold_results) / len(fold_results),
    "intercept": sum(result["intercept"] for result in fold_results)
    / len(fold_results),
}
run.checkpoint("fold-results", fold_results)
run.finish({"fit": fit, "fold_count": len(folds)})
print(f"Run {run.run_id} finished: {fit}")
print(
    f"Initial work: {compute_seconds:.6f}s; "
    f"resumed completed work: {resume_seconds:.6f}s"
)
