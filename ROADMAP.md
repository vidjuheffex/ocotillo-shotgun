# ocotillo-shotgun roadmap

**Recommendation** — Finish read validation and automate the offline checks. Keep one Scheme entry point and the real Python client. See [architecture](ARCHITECTURE.md) for the execution path and compatibility decisions.

## Where we are on 2026-12-17

The package declares version `0.1.0` and requires Ocotillo 0.14.9 or later. It supports linked-entity reads, individual writes and batch writes. It uses the Python bridge in `src/ocotillo_shotgun_provider/client.py` to apply per-client timeout and retry settings before the first request.

| Area | Evidence from the working tree |
| --- | --- |
| Query DSL | Scoped predicates, nested groups, linked records, field selection, sorting, limits, pagination, visibility flags and filter presets work offline. |
| Text search | Search multiple entity types with independent filters, optional project scope and a combined result limit. |
| Notes and activity | Read a Note thread or an entity's activity stream with per-type field selections and optional update ID bounds for streams. |
| Summaries | `summarize` supports all 13 SDK aggregate operations, optional aliases and nested groups with callable results. |
| Schema | Inspect entity types, individual fields and complete schemas. Create, edit and delete fields with site-aware identities. |
| Files | Upload attachments, download to memory or disk, retrieve URLs, upload and share regular and filmstrip thumbnails. |
| Execution | `find-one` returns an entity or `#f`. Tests cover injected clients and SDK reads and writes with intercepted HTTP. |
| Writes | `create!` and `update!` return fresh server snapshots. `delete!` and `revive!` return SDK booleans. Creates can request return fields. Updates can add or remove links. |
| Batch writes | `batch!` submits create, update and delete requests in one transaction, supports the same selections and link changes, and returns results in request order. |
| Connection | Tests cover script, human, two-factor and session credentials, precedence and settings before the first request. |
| Packaging | All 54 Scheme checks and 59 Python tests passed in the checkout on Python 3.14.7 and from the installed wheel outside the repo on Python 3.12.14, 3.13.0 and 3.14.7. |
| First use | `example.scm` imports `(ocotillo python)` and runs in the checkout and from the installed wheel. |
| Data model | `find` returns a Scheme list of callable entities with site-aware identity and linked records. `dict->entity` and `entity->dict` handle Python conversion. |

Verified offline with Ocotillo 0.14.9 and shotgun-api3 3.10.5. Live site behavior remains unverified.

## 1. Stabilize the read API

**Fixed** — Only an omitted `where` requests an unfiltered read. The following now raises an error before calling the client.

```scheme
(define predicate '())
(find sg (query 'Task (where predicate) (select 'id)))
```

`query` rejects an empty predicate when parsing the supplied clause. Regression tests also confirm that an omitted `where` still allows unfiltered reads and an empty collection inside an `in` condition still reaches the client.

### First three changes, in review order

1. **Make the checkout reproducible.** Document that an external editable consumer may need an explicit Scheme library path. Verify from a clean checkout and an installed wheel.
2. **Protect query boundaries.** Extend the recording-client tests to the remaining cases below. Tighten validation in Scheme and document newly rejected inputs. Keep the generic `filter` escape hatch and leave site-specific relation checks to ShotGrid.
3. **Automate the offline checks.** Run the suites and example on Python 3.12–3.14. Build a wheel, install it into a clean environment, copy only the test scripts and example outside the checkout, and run them again without a library path override. Use placeholder credentials and intercept all SDK traffic.

| Reproduced input | Current behavior | Proposed regression assertion |
| --- | --- | --- |
| `(query 123 (select 'id))` | Numeric entity passes through | Require a nonempty symbol or string name |
| `(order)` | Sends an empty order list | Require at least one sort specification |
| `(where (in id 3))` | Scalar reaches Python | Require a collection for scoped membership operators and test both Scheme and Python lists |

**Done when** a fresh checkout and installed wheel pass the offline checks, malformed queries make zero calls, and the documented Task and linked-record examples still compile. Record changes to accepted inputs in release notes.

## Completed read options

Queries now use named clauses in a private record. The public compiler adds
keys only for supplied options. Explicit pages require positive exact page
numbers and limits. Both read methods support retired records, archived
project visibility and filter presets. See the [examples](docs/queries.md#pages-retired-records-and-archived-projects).

## Target arguments to check as SDK coverage expands

Apply the [target argument rules](ARCHITECTURE.md#target-arguments-for-new-sdk-methods)
when wrapping these remaining SDK methods. These are design notes for
future work.

| SDK methods | Parameters to cover |
| --- | --- |
| `follow`, `unfollow`, `followers`, `following` | Accept a type and ID or an entity for the followed record. Check user and Project scopes independently. |
| `work_schedule_read`, `work_schedule_update`, `update_project_last_accessed` | Accept an ID or matching record for each fixed Project or HumanUser parameter. |
| `export_page` | Accept a Page ID or Page entity. |
| `nav_search_entity` | Accept a type and ID or an entity for the search target. |
| `user_subscriptions_create` | Check each subscription's HumanUser ID or record along with its subscription data. |

## Later decisions

- Keep automatic joins, caching, optimistic updates and UI scheduling in the application.
