# session-trimming Specification

## Purpose

Describes the trim job's algorithm: snapshotting, session-to-container matching, age-based rules and tolerated stop failures. Shared contracts and system context live in the `yag-specs` store.

## Requirements

### Requirement: Trim works from one snapshot
Each trim run SHALL read all sessions (`GET /sessions`, 10 s timeout), then the live cluster state (`GET /jukebox/cluster/state`, 120 s), and apply every rule to that snapshot. If either read fails, the whole run SHALL be skipped.
Owner: jobs · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:125-132`. Issue: X-19.

#### Scenario: Cluster state unavailable
- **WHEN** cluster state returns 502 or 500
- **THEN** nothing is trimmed on that tick

### Requirement: Sessions and containers matched by app and user
The orphan sweep SHALL match containers to sessions by the key `"{app_release_uuid}|{user_id}"`, built from the container labels, keeping one container per key (the last one seen). The orphan sweep SHALL NOT use `session.container.id`.
Owner: jobs · Producers of labels: yagsvc · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:92-133`. Issue: X-39.

#### Scenario: Leftover container for the same game
- **WHEN** a user has a new session for game G while an old container for G and the same user still runs
- **THEN** the old container is not treated as an orphan while the new session exists

### Requirement: Orphan sweep
Trim SHALL:
- close any session, in any status, that has no matching container and whose `updated` is more than 30 s old;
- stop any container that has no matching session and whose creation is more than 30 s old.
Owner: jobs · Downstream: yagsvc close and stop · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:21,81-122`; `tests/test_job_trim_sessions.py`.

#### Scenario: Container left by a closed pending session
- **WHEN** a pending session's row is deleted while its container keeps running, and no session with the same key exists
- **THEN** the container is stopped on the next tick, because its creation time is already more than 30 s old

### Requirement: Long-pending and long-paused session limits
Trim SHALL close `pending` sessions whose `updated` is more than 20 s old, and `paused` sessions whose `updated` is more than 600 s old. The pending limit SHALL also apply to sessions whose creation request is still running.
Owner: jobs · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:18-20,51-79`. Issue: X-28.

#### Scenario: Abandoned paused session from a short game
- **WHEN** a container created less than 5 minutes before the pause stays paused for 10 minutes
- **THEN** the session is closed by the 600 s rule, and yagsvc stops its container

### Requirement: Containers paused longer than 15 minutes are stopped
Trim SHALL stop a container in Docker status `paused` once it has been paused more than 900 s. Its owner is the session whose `container.id` equals the container's id. A `paused` owner's `updated` SHALL count as the pause time; with no owner, creation time SHALL be used. A container whose owner has any other status SHALL NOT be stopped by this rule.
Owner: jobs · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:63-79`; `tests/test_job_trim_sessions.py`. Issues: X-17, X-39.

#### Scenario: Pause after 20 minutes of play
- **WHEN** a container created 20 minutes ago is paused, and its owning session became `paused` 5 s ago
- **THEN** the container is not stopped, and the user can resume within the 600 s paused-session window

#### Scenario: Owner paused for more than 15 minutes
- **WHEN** a paused container's owning session is `paused` and its `updated` is more than 900 s old
- **THEN** the container is stopped, whatever the container's creation time

#### Scenario: Resume in progress
- **WHEN** a paused container created more than 900 s ago is owned by a session that resume has just set to `pending`
- **THEN** the container is not stopped by this rule

#### Scenario: Paused leftover hidden by a same-key session
- **WHEN** a paused container created more than 900 s ago is owned by no session, while a session with the same app and user exists for another container
- **THEN** the container is stopped

### Requirement: jobs tolerates stop-target-gone problems
jobs SHALL treat a stop-container problem whose `type` is `node-not-found` or `container-not-found` as success, whatever the status. Any other HTTP 4xx/5xx SHALL raise `YagsvcProblem`. Transport errors SHALL raise httpx exceptions.
Owner: jobs · Producers: yagsvc · [Confirmed] · Evidence: jobs `services/yagsvc.py:120-136`; yagsvc `jukebox/node.py:170-179`. Issue: X-18.

#### Scenario: Node removed before the stop
- **WHEN** trim stops a container on a node that sync has just removed
- **THEN** yagsvc returns 404 `node-not-found`, and jobs logs a warning and continues
