# Design

## Context

See proposal.md (Why) for the defect and specs/session-trimming/spec.md for the target behaviour. These are the facts the approach depends on:

- `GET /jukebox/cluster/state` exposes only `created` as a container timestamp. Docker records no pause time (`State` has `StartedAt`/`FinishedAt` only), and labels cannot change after creation.
- yagsvc `pause_session` Docker-pauses the container and then sets the row to `paused`, which refreshes `sessions.updated`. Nothing else writes the row until resume (→ `pending`) or close (row deleted). For a `paused` session, `updated` is therefore the pause time.
- yagsvc resume commits `pending` **before** unpausing, so for a short window the container is paused while its owner is `pending`.
- `session.container.id` and the cluster-state container `id` are both the full Docker id (`c.id`) (yagsvc `jukebox/node.py` `run_container` and `_update`).
- yagsvc's stop tolerates an already-stopped container (logs a warning; no error), so stopping the same container twice in one tick is harmless.

## Goals / Non-Goals

**Goals:**
- Use only data that the two existing snapshot reads already return.
- Keep the change inside `trim_long_paused`; the other rules and the run order are unchanged.

**Non-Goals:**
- Fixing X-39 for running leftover containers, or changing the orphan sweep's key matching.
- Adding a `paused_at` field or any other API, client or database change.
- Changing the 600 s, 900 s or 20 s thresholds.

## Decisions

### Pause age comes from the owning session's `updated`
A `paused` owner's `updated` is the only pause timestamp available.
- Alternative: a new `paused_at` field set by yagsvc. Rejected: it needs changes to the store contract, sqldb, yagsvc and the generated client, for no gain over `updated` while the row is `paused`.
- Alternative: drop the container rule and rely on the 600 s session rule plus the orphan sweep. Rejected: paused leftovers hidden by the X-39 key collision would stay paused forever.

### Find the owner by `session.container.id`, not by the `app|user` key
Build a `container.id → session` map from the sessions that have a container. This finds the exact owner, so a leftover container cannot borrow another container's session age. A paused leftover then has no owner and falls back to its creation age. The orphan sweep keeps its key matching, which is why the matching requirement is now scoped to the sweep.

### Skip paused containers whose owner is not `paused`
A `pending` owner means a resume is in progress, or the unpause failed. In the second case the 20 s pending rule closes the row. Close does not stop a `pending` session's container, so that container then has no owner and is handled by the orphan sweep (> 30 s since creation) or, if a same-key session hides it, by the no-owner branch of this rule on a later tick. An `active` owner of a paused container is a transient inconsistency, and the same reasoning applies. A `None` status is treated as "not paused".

### Keep both loops in `trim_long_paused` on the same snapshot
On a given tick, the session loop may close a `paused` session (> 600 s) whose container the container loop then also stops (> 900 s). This already happens today and is harmless, because a repeated stop succeeds.

## Risks / Trade-offs

- [Some other writer refreshes `updated` while the row is `paused`, which would extend the pause age] → No such writer exists today: the game-session-lifecycle state table allows no `paused`→`paused` update. The 600 s session rule still closes such a session based on the same `updated`, so the outcome is the same either way.
- [The clocks behind `updated` (database) and `now` (jobs host) differ] → The session rules already compare these two clocks; this removes the dependency on the node's Docker clock for owned containers.
- [Container id formats diverge, for example short vs full ids] → Both sides currently use Docker's full `c.id`. A mismatch would make every paused container look ownerless and age it from creation, which is today's behaviour. A unit test pins the exact-match lookup.
- [The `game-session-lifecycle` store spec still states the creation-based timer] → Track the store update as a follow-up (see proposal Impact). Until it is done, the store and this repository disagree on the paused-container timer.

## Migration Plan

Code only; deploy as a normal jobs release. Rollback restores the creation-based rule. No data migration.
