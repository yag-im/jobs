## RENAMED Requirements

- FROM: `### Requirement: Paused containers older than 15 minutes are stopped`
- TO: `### Requirement: Containers paused longer than 15 minutes are stopped`

## MODIFIED Requirements

### Requirement: Sessions and containers matched by app and user
The orphan sweep SHALL match containers to sessions by the key `"{app_release_uuid}|{user_id}"`, built from the container labels, keeping one container per key (the last one seen). The orphan sweep SHALL NOT use `session.container.id`.
Owner: jobs · Producers of labels: yagsvc · [Confirmed] · Evidence: jobs `jobs/trim_sessions.py:92-133`. Issue: X-39.

#### Scenario: Leftover container for the same game
- **WHEN** a user has a new session for game G while an old container for G and the same user still runs
- **THEN** the old container is not treated as an orphan while the new session exists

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
