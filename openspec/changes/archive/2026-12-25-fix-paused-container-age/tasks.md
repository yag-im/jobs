# Tasks

## 1. Pause age from the owning session

- [x] 1.1 In `tests/test_job_trim_sessions.py`, let `_make_session` take an optional container id (`container=None` when omitted), and verify that the existing tests still pass with `uv run pytest tests/test_job_trim_sessions.py`
- [x] 1.2 In `jobs/jobs/trim_sessions.py`, change the container loop in `trim_long_paused` to match `session.container.id` as `design.md` describes:
  - a `paused` owner is aged from its `updated`;
  - an owner in any other status, including `None`, is skipped;
  - a container with no owner is aged from its creation;
  - the 900 s threshold and the log and stop calls stay as they are.

  Verify that `uv run ruff check jobs` passes.
- [x] 1.3 Add unit tests in `TestTrimLongPausedContainers`, one per spec scenario, and verify that they fail without 1.2 and pass with it:
  - a 20-minute-old container whose `paused` owner has an `updated` of 5 s is not stopped;
  - an owner paused for more than 900 s gets its container stopped even when the container is new;
  - a container older than 900 s with a `pending` owner is not stopped;
  - a paused container older than 900 s with no owner is stopped while a same-key session owns another container.
- [x] 1.4 Update the existing tests that encode creation-based ageing for containers that have an owner, and verify that `uv run pytest tests/` passes:
  - `test_handles_sessions_and_containers_together`: give the session container `c1`;
  - `test_failing_orphan_session_does_not_block_long_paused_containers`: make the `paused` session own `c3`, with an `updated` older than 900 s, and assert `stop("n1", "c3")` while closes are still attempted.

## 2. Spec and lint integration

- [x] 2.1 Run `make lint` and `make test`, and verify that both pass
- [x] 2.2 Run `openspec validate fix-paused-container-age --strict`, and verify that it passes. Replace the `jobs/trim_sessions.py` evidence references in the delta spec with the final line numbers.

## Workflow follow-up

- In the `yag-specs` store, update the "Session timers" requirement and its "Pause late in a long session" scenario in `game-session-lifecycle` to match. Point X-17 at this change, and note in X-39 that paused leftovers are now covered.
- Archive this change after review, then confirm that `openspec show session-trimming --type spec` shows the renamed requirement.
