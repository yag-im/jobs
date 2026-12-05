# Proposal: Baseline jobs repo-local specs

## Why

yag.im keeps shared architecture and cross-service contracts in the OpenSpec store `yag-specs`, which this repository references. This change gives `jobs` its own baseline for behaviour that only `jobs` owns. The requirements move unchanged from the store (store change `move-repo-internal-requirements`), so each one exists in exactly one place.

## What Changes

- Add 8 requirements describing current `jobs`-internal behaviour, including known defects. Those defects cite `X-nn` from the store's `ISSUES.md`.
- No code changes.

## Capabilities

### New Capabilities

- `job-runner`: Describes how the jobs process runs each enabled job: one worker per job, no overlap, failure isolation and no retries.
- `session-trimming`: Describes the trim job's algorithm: snapshotting, session-to-container matching, age-based rules and tolerated stop failures.

### Modified Capabilities

None.

## Impact

- Specs only. Store capabilities relevant to `jobs` remain in `yag-specs`; use `openspec list --specs --store yag-specs` to see them.
