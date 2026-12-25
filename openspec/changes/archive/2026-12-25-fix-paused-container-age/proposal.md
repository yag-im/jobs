# Proposal: Measure paused-container age from the pause

## Why

The trim job's long-paused container rule measures age from Docker container **creation**, not from the pause (X-17). Any container created more than 900 s ago is stopped on the first tick after it is paused, about 5 s later. This bypasses the 600 s paused-session grace and makes Resume impossible after 15 minutes of play. The same rule can also stop a container whose resume is in progress, because yagsvc commits the session as `pending` before it unpauses the container.

## What Changes

- The long-paused container rule finds the session that owns each paused container by `session.container.id`, rather than the `app_release_uuid|user_id` key.
- A paused container whose owning session is `paused` is aged from that session's `updated`, which yagsvc refreshes when it pauses the session.
- A paused container whose owning session is not `paused`, for example `pending` while a resume is in progress, is not stopped by this rule.
- A paused container that no session owns is still aged from its creation time. This also stops paused leftover containers that X-39's key collision hides from the orphan sweep.
- The 900 s threshold is unchanged.
- The key-based matching requirement no longer forbids `session.container.id` outright. It keeps key matching for the orphan sweep only.
- Update the unit tests that encode the creation-based behaviour.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `session-trimming`: the "Paused containers older than 15 minutes are stopped" requirement now measures pause age from the owning session and skips containers mid-resume. The "Sessions and containers matched by app and user" requirement now limits key matching to the orphan sweep.

## Impact

- Code: `jobs/jobs/trim_sessions.py` (`trim_long_paused`), `tests/test_job_trim_sessions.py`.
- No API, client or dependency changes. The rule uses `SessionDC.container.id` and `ContainerDTO.id`, which the existing `GET /sessions` and `GET /jukebox/cluster/state` responses already carry.
- Out of scope for this repository, and to be done in the `yag-specs` store:
  - Update the `game-session-lifecycle` "Session timers" requirement and its "Pause late in a long session" scenario, which say the container rules measure from creation.
  - Update X-17 in `ISSUES.md` to point to this change.
  - Update X-39 in `ISSUES.md` to note that paused leftovers are now covered.
- Running leftover containers hidden by the X-39 key collision are unaffected.
