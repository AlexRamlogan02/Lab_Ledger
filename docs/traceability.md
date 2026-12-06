# Requirement traceability

This table maps the MVP workflow to its implementation and repeatable evidence.
Human conversations and the live demo are evidence tasks, not automated tests.

| Requirement | Implementation | Automated evidence |
|---|---|---|
| FR-01 / FR-02: persist runs and resume completed work | `Workspace`, `Run`, and local storage | `tests/test_workspace.py`: persisted state, separate-process interruption/resume, changed-config refusal |
| FR-03: label duplicate configurations without blocking | `Workspace.start_run` | `tests/test_workspace.py`: duplicate run remains runnable |
| FR-04: report clean, errored, and unknown notebook output status | `check_notebook_outputs`, `aw process`, draft report | `tests/test_submissions.py`: three states; `tests/test_cli.py`: processed reports and execution status |
| FR-06: create draft reports without overwriting existing edits | `generate_report` | `tests/test_submissions.py`: regeneration creates a distinct file and preserves edits |
| FR-07 / FR-08: compare against the latest explicitly submitted notebook version | `SubmissionIndex`, `code_diff`, `output_diff` | `tests/test_submissions.py`: prior submission selected and code/output diffs produced |
| FR-09 / NFR-10: descriptive-only summary boundary | `build_mock_summary`, `check_summary_boundary` | `tests/test_submissions.py`: descriptive text accepted and interpretive text rejected |
| NFR-01: retry persistent writes once and warn on repeated failure | `LocalStorage` | `tests/test_workspace.py`: retry succeeds; repeated failure warns and raises |
| NFR-04: keep the default workflow local and synthetic | local workspace, mocked summary, committed synthetic examples | `pyproject.toml` has no runtime dependencies; tests do not require network services |
| NFR-06 / FR-14: make review explicit; processing is not validation | `ReportReviewIndex`, `aw review` | `tests/test_cli.py`: pending-to-reviewed transition, idempotent review, report bytes unchanged |
| Part 3: show chronological notebook submissions linked to runs | `Workspace.list_run_states`, `SubmissionIndex`, `aw history` | `tests/test_cli.py`: project filtering, run/submission association, chronological ordering, execution and review status |
| Part 3: reject unsafe or incomplete workflow actions | `ReportReviewIndex`, `aw process --run-id` | `tests/test_cli.py`: missing/outside report rejection and unfinished-run link rejection |

## Manual evidence still required

- Run the documented demo from a clean clone and retain the output/screenshots or recording required by the course.
- Conduct and document the PI/peer conversations; do not fabricate interview evidence.
- Review the final report content as a researcher before sharing it with the PI.
