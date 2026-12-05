# job-runner Specification

## Purpose

Describes how the jobs process runs each enabled job: one worker per job, no overlap, failure isolation and no retries. Shared contracts and system context live in the `yag-specs` store.

## Requirements

### Requirement: A job never overlaps itself
Each job SHALL have its own worker thread and queue. A tick SHALL enqueue the job only when its queue is empty, so at most one run executes and one waits. Different jobs SHALL run concurrently.
Owner: jobs · [Confirmed] · Evidence: jobs `main.py:17-26,54-61`.

#### Scenario: Slow trim run
- **WHEN** a trim run takes 100 s
- **THEN** exactly one more trim run starts right after it ends

### Requirement: Failure isolation and no retries
A failure closing one session or stopping one container SHALL be logged without stopping the run. Failed runs SHALL be retried only by the next tick. `cancel_on_failure` SHALL have no effect. Job tracebacks SHALL be printed to stdout instead of the structured logger.
Owner: jobs · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:26-38`, `jobs/misc.py:15-24`, `main.py:17-21`. Issue: X-18.

#### Scenario: Sync fails repeatedly
- **WHEN** `POST /jukebox/cluster/state/sync` returns 500 on every call
- **THEN** jobs calls it again every 66 s and prints each traceback
