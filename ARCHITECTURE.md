# Architecture of ocotillo-shotgun

**Proposed direction** — Keep `(ocotillo shotgun)` a small, read-focused Scheme library. A caller can build and inspect a query offline, then run it against a client it owns. A Python host can supply that client, or a Scheme program can construct one. The [roadmap](ROADMAP.md) lists the changes needed to make this contract reliable.

## How a read works today

```text
Scheme application or embedded Ocotillo session
    |
    |  query + select + optional where, order, limit
    v
Tagged Scheme lists
    |
    |  compile-query / compile-filter
    v
Python dict containing native lists, dicts and scalar values
    |
    |  find receives an explicit client  <--- injected client or (Shotgun ...)
    v
sg.find(entity, filters, fields, **supplied_options)
    |
    v
Original Python result
```

The public Scheme library lives in [shotgun.sld](src/ocotillo_shotgun_provider/scheme/ocotillo/shotgun.sld). The [package configuration](pyproject.toml) points checkout imports at the source tree and advertises the bundled Scheme directory through `ocotillo.library_sources` for wheel installs. The Python provider has a separate name so it does not shadow the Scheme library.

### Query construction and compilation

`where` interprets operators in predicate position. Field identifiers become field names and value expressions run as Scheme. Ordinary Scheme operators retain their meaning elsewhere. Constructors such as `filter`, `all` and `any` let applications build reusable predicates. `entity` describes a linked record, while `entity-reference` extracts its type and ID from a returned Python record.

For example, a task list can request a reproducible sort order by using the ID as a tie-breaker.

```scheme
(import (scheme base) (ocotillo shotgun))

(define recent-tasks
  (query 'Task
         (where (= project (entity 'Project 42)))
         (select 'id 'content 'updated_at)
         (order (desc 'updated_at) (desc 'id))
         (limit 20)))

(define request (compile-query recent-tasks))
```

`(find sg recent-tasks)` compiles that same query and makes the equivalent of this Python call.

```python
sg.find(
    "Task",
    [["project", "is", {"type": "Project", "id": 42}]],
    ["id", "content", "updated_at"],
    order=[
        {"field_name": "updated_at", "direction": "desc"},
        {"field_name": "id", "direction": "desc"},
    ],
    limit=20,
)
```

Treat the exported compiler's output as a compatibility surface. The sibling reactive demo already inspects it in offline tests.

| Compiled key | Meaning |
| --- | --- |
| `entity` | Entity type to search |
| `filters` | Python list containing a simple condition or a nested group, empty for an unfiltered read |
| `fields` | Python list of selected field names in caller order |
| `order`, `limit` | Sort specifications and count, defaulting to `[]` and `0` |
| `order-specified?`, `limit-specified?` | Whether each keyword belongs in the Python call |

When both options are omitted, `find` passes exactly three positional arguments. Explicit `(limit 0)` forwards `limit=0`, which allows unbounded reads in the locked SDK. Preserve this distinction for injected clients. Preserve the result object and let upstream exceptions propagate.

### Client construction

1. `(Shotgun ...)` loads the working directory's `.env` at construction time. Process values take precedence over the file. Explicit credentials select one complete mode. An explicit URL or transport setting alone can inherit environment credentials.
2. Scheme validates the options and authentication mode, then maps `url` to `base_url`. Validation errors omit credential values.
3. [client.py](src/ocotillo_shotgun_provider/client.py) validates transport settings and constructs a real SDK client with connection deferred. It withholds the one-time auth token while installing per-client settings, discovers capabilities, then performs any token exchange and clears the one-use credentials on success.

This constructor can perform network I/O before it returns. Compilation requires neither credentials nor a connection. A caller with an existing client can bypass construction entirely. Recheck first-request behavior and credential cleanup on SDK upgrades because the bridge follows the SDK's initialization sequence.

## Proposed internal boundaries

Keep the current import and exports. Start with private helpers in the existing Scheme library. Extract separate libraries only when another consumer needs them or isolated tests justify the extra packaging and macro-import work.

| Responsibility | Owner | Next change |
| --- | --- | --- |
| Syntax, constructors and validation | Scheme query layer | Distinguish an omitted clause from an invalid supplied value. Validate query structure before any client call. |
| Query representation | Private Scheme helpers | Give the tagged list a constructor and named accessors. Confine positional indexing to those helpers. |
| Compilation | Scheme compiler | Keep the public dictionary stable. Translate linked values and nested groups without inspecting client state. |
| Execution | Scheme `find` | Build one keyword dictionary from supplied options. Keep the positional-only path when it is empty. |
| Configuration | Scheme `Shotgun` and Python bridge | Keep precedence in Scheme and SDK initialization details in Python. |
| Transport | `shotgun_api3` | Delegate request translation, network retries and response parsing to the SDK. |

The application owns client lifetime, background work, row conversion, and relationships across multiple reads. For a Shot-to-Version lookup, the application can skip the second read when there are no Shots. Otherwise it can map the records through `entity-reference` and filter Versions by those links. Keep this policy explicit. A missing predicate must never silently expand the scope of a read.

## How to verify changes

- [tests.scm](tests.scm) checks macro scope and compiled values. Add cases here for syntax and native container shapes.
- [test_connection.py](test_connection.py) runs embedded sessions with recording clients and intercepts SDK network calls. Test exact arguments, rejected queries with zero calls, return identity, and the outgoing SDK payload here.
- Test a built wheel from a directory outside the checkout with no library path override. This catches missing files or discovery metadata that the checkout path can hide.
- Keep the demo's ordered, limited Task query as a consumer example. The core test suite should run without the demo, Qt, credentials, or a live site.
