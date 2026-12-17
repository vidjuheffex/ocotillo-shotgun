# ocotillo-shotgun roadmap

**Recommendation** — Make the current read API safe to ship, then give callers explicit control over a page of results. Keep one Scheme entry point and the real Python client. See [architecture](ARCHITECTURE.md) for the execution path and compatibility decisions.

## Where we are on 2026-12-16

The package declares version `0.1.0` and requires Ocotillo 0.14.8 or later. It supports linked-entity reads, individual writes and batch writes. It uses the Python bridge in `src/ocotillo_shotgun_provider/client.py` to apply per-client timeout and retry settings before the first request.

| Area | Evidence from the working tree |
| --- | --- |
| Query DSL | Scoped predicates, nested groups, linked records, field selection, sorting and limits work offline. |
| Execution | `find-one` returns an entity or `#f`. Tests cover injected clients and SDK reads and writes with intercepted HTTP. |
| Writes | `create!` and `update!` return fresh server snapshots. `delete!` and `revive!` return SDK booleans. Applications control refreshes. |
| Batch writes | `batch!` submits create, update and delete requests in one transaction and returns results in request order. |
| Connection | Tests cover script, human, two-factor and session credentials, precedence and settings before the first request. |
| Packaging | Built the source distribution and wheel. All 42 Scheme checks and 32 Python tests passed in the checkout and again from the wheel outside the repo. |
| First use | `example.scm` imports `(ocotillo python)` and runs in the checkout and from the installed wheel. |
| Data model | `find` returns a Scheme list of callable entities with site-aware identity and linked records. `dict->entity` and `entity->dict` handle Python conversion. |

Verified offline with Ocotillo 0.14.8 and shotgun-api3 3.10.5. The checkout ran on Python 3.14.7. The wheel passed both suites on Python 3.12.14 and 3.14.7. Python 3.13 and live site behavior remain unverified. The milestones below are proposals.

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
| `(limit 1.0)` | A float reaches Python | Require exact integers, keeping zero valid for limits |
| `(where (in id 3))` | Scalar reaches Python | Require a collection for scoped membership operators and test both Scheme and Python lists |

**Done when** a fresh checkout and installed wheel pass the offline checks, malformed queries make zero calls, and the documented Task and linked-record examples still compile. Record changes to accepted inputs in release notes.

## 2. Prepare for another read option

The two read procedures share a keyword argument builder. Adding a clause still involves a positional list, a parsing loop and the compiler. Before extending the syntax, isolate those decisions as described in the [architecture](ARCHITECTURE.md#proposed-internal-boundaries).

- Capture the current compiled dictionary and exact calls for no options, order only, limit only, both, and explicit zero. Check result order and Scheme entity identity and propagation of an injected client error.
- Introduce private query accessors. Keep the current `query`, `compile-query` and `find` signatures.

**Done when** the same fixtures pass before and after the refactor and adding an option no longer requires enumerating every combination of keywords.

## 3. Let callers fetch a specific page

The [reactive demo](demo/README.md) displays a bounded snapshot of up to 20 Tasks. A user who wants older Tasks needs a way to request the next page while keeping each read bounded. The SDK already supports a `page` keyword.

```scheme
;; Proposed syntax, unavailable today
(find sg
      (query 'Task
             (where (= project (entity 'Project 42)))
             (select 'id 'content 'updated_at)
             (order (desc 'updated_at) (desc 'id))
             (limit 50)
             (page 2)))
```

Propose a one-based, exact positive page with an explicit positive limit. Reject duplicate pages. Keep the old compiled dictionary unchanged when page is absent. When present, add a `page` key and forward it to the SDK. Demonstrate stable ordering with an ID tie-breaker and document that records can move between reads. The SDK's configured page size can cap a response, so a short page alone may be inconclusive.

**Done when** recording clients and an intercepted SDK read agree on page and page size, empty results become empty Scheme lists, and a request for one page never triggers a library-managed fetch of the next. Existing callers keep their current behavior.

## Later decisions

- Consider opt-in schema helpers when projects need field discovery. Keep compilation usable offline.
- Keep automatic joins, caching, optimistic updates and UI scheduling in the application.
