# Architecture of ocotillo-shotgun

`(ocotillo shotgun)` exposes queries, individual writes and batch writes through one Scheme library. A caller can build and inspect a query offline, then run it against a client it owns. A Python host can supply that client, or a Scheme program can construct one.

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
SDK rows (internal)
    |
    |  convert rows and linked values
    v
Scheme list of callable entities (find)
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

Treat the exported compiler's output as a compatibility surface. The [demo](demo/README.md) inspects it in offline tests.

| Compiled key | Meaning |
| --- | --- |
| `entity` | Entity type to search |
| `filters` | Python list containing a simple condition or a nested group, empty for an unfiltered read |
| `fields` | Python list of selected field names in caller order |
| `order`, `limit` | Sort specifications and count, defaulting to `[]` and `0` |
| `order-specified?`, `limit-specified?` | Whether each keyword belongs in the Python call |

When both options are omitted, `find` passes exactly three positional arguments. Explicit `(limit 0)` forwards `limit=0`, which allows unbounded reads in the locked SDK. Preserve this distinction for injected clients. Keep the SDK's row order and propagate upstream exceptions.

### Entity representation

References made with `entity` and results returned by `find` share the Scheme class `<entity>`. Ocotillo's `define-class` with the Python `object` base makes its Scheme-defined `__call__` method available to procedure calls and `map`. The class and its field table accessor stay inside the library.

`(task key)` reads one literal key. `(task key fallback)` uses the fallback only for an absent key. ShotGrid dotted paths remain single keys. Calling a returned link, as in `((task 'project) 'name)`, reads an already loaded entity. Neither operation fetches data.

Entity identity consists of the SDK server name, symbolic entity type and positive exact ID. A reference carries no extra fields. A read stores the returned fields in a private SRFI 69 hash table. The public API has no setters. Use `entity=?` for identity comparisons across different projections of the same record.

`find` calls the SDK's `find` method once and eagerly converts the result. Nested dictionaries with both identity keys become records with the parent's site, and Python lists become Scheme lists. Other values, including Python dates, nulls and opaque dictionaries, pass through unchanged. The record interface is read-only, although individual field values may still be mutable. Missing fields never cause an implicit query.

Use `dict->entity` to apply the same conversion to a single Python record without a client. Use `entity->dict` at a Python boundary to rebuild a dictionary including all loaded fields. This recursively exports entity links and lists, without retaining the original SDK response or adding site metadata. Opaque values keep their original identity.

The client supplies its site through `config.server`. A missing server gives the record site `#f`, which compares equal only to another unknown site. The compiler emits only type and ID for filter values, so the caller is responsible for using links on the correct site.

### Single reads and write operations

`find-one` shares the query compiler and option builder with `find`. It passes
the order when supplied and lets the SDK's `find_one` method impose a limit of
one. An SDK miss becomes Scheme `#f`. A Python null in a returned entity field
still remains `None`.

`create!` and `update!` translate field association lists into fresh SDK
dictionaries. Before invoking a write method, the library checks the target
and linked entities against the client's known site. It recursively converts
lists and vectors and reduces linked entities to type and ID. The SDK
response goes through the same conversion as a read, so an update preserves
the previous snapshot and never merges stale fields into the result.
`delete!` and `revive!` pass the target type and ID and return SDK booleans.

The three request constructors retain their targets and fields in private
Scheme records. Once the client is known, `batch!` uses the same site checks
and field conversion as individual writes. It compiles the whole list before
calling the SDK's `batch` method once. Each result is decoded according to
its matching request, preserving delete booleans and tagging returned
entities with the client site.

The application owns optimistic display changes, recovery and refreshes.
Refreshing a filtered list can change both membership and order. No mutation
of the original entity is needed, and the library has no Reactive or Qt
dependency.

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
| Execution | Scheme `find` and `find-one` | Preserve the positional call for injected clients when the keyword dictionary is empty. |
| Configuration | Scheme `Shotgun` and Python bridge | Keep precedence in Scheme and SDK initialization details in Python. |
| Transport | `shotgun_api3` | Delegate request translation, network retries and response parsing to the SDK. |

The application owns client lifetime, background work, row formatting, and relationships across multiple reads. For a Shot-to-Version lookup, the application can skip the second read when there are no Shots. Otherwise it can pass the Scheme records directly to `in` or convert raw records with `entity-reference`. A missing predicate must never silently expand the scope of a read.

## How to verify changes

- [tests.scm](tests.scm) checks macro scope and compiled values. Add cases here for syntax and native container shapes.
- [test_connection.py](test_connection.py) runs embedded sessions with recording clients and intercepts SDK network calls. Test exact arguments, rejected queries with zero calls, Scheme result conversion, Python export, and the outgoing SDK payload here.
- Test a built wheel from a directory outside the checkout with no library path override. This catches missing files or discovery metadata that the checkout path can hide.
- Keep the demo's ordered, limited Task query as a consumer example. The core test suite should run without the demo, Qt, credentials, or a live site.
