# Architecture of ocotillo-shotgun

`(shotgun)` exposes queries, individual writes and batch writes through one Scheme library. A caller can build and inspect a query offline, then run it against a client it owns. A Python host can supply that client, or a Scheme program can construct one.

## How a read works today

```text
Scheme application or embedded Ocotillo session
    |
    |  query + select + optional filter, sort, paging and visibility clauses
    v
Private query record containing tagged Scheme clauses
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

The public Scheme library lives in [shotgun.sld](src/ocotillo_shotgun_provider/scheme/shotgun.sld). The [package configuration](pyproject.toml) points checkout imports at the source tree and advertises the bundled Scheme directory through `ocotillo.library_sources` for wheel installs. The Python provider has a separate name so it does not shadow the Scheme library.

### Query construction and compilation

`where` interprets operators in predicate position. Field identifiers become field names and value expressions run as Scheme. Ordinary Scheme operators retain their meaning elsewhere. Constructors such as `filter`, `all` and `any` let applications build reusable predicates. `entity` describes a linked record, while `entity-reference` extracts its type and ID from a returned Python record.

For example, a task list can request a reproducible sort order by using the ID as a tie-breaker.

```scheme
(import (scheme base) (shotgun))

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
| `page` | One-based page number, present only with an explicit page and positive limit |
| `retired_only`, `include_archived_projects` | Optional SDK booleans. Key presence distinguishes explicit false from omission |
| `additional_filter_presets` | Ordered SDK dictionaries, one per supplied preset. Omitted if there are none |

When all options are omitted, `find` passes exactly three positional arguments. Explicit `(limit 0)` forwards `limit=0`, which allows unbounded reads in the locked SDK. Preserve this distinction for injected clients. Keep the SDK's row order and propagate upstream exceptions.

### Text search

The two-argument `where` macro associates a type with a reusable filter
expression. `text-search` is an ordinary procedure. It compiles each type's
filter independently and sends one `text_search` call. Bare types receive
empty filter lists. Duplicate types are rejected before one could overwrite
another. Project entities are checked against the client site before
conversion to IDs. An explicit empty scope is rejected because the SDK
interprets an empty ID list as a site-wide search.

Only `matches` passes through the ordinary entity decoder. Search-specific
field names, linked display information and server ordering are preserved
without fetching the underlying records.

### Notes and activity

[shotgun-activity.scm](src/ocotillo_shotgun_provider/scheme/shotgun-activity.scm)
compiles one `fields` clause per type into the SDK's `entity_fields`
dictionary. Unspecified options stay out of the call. Only activity reads
accept `min-id`, `max-id` and `limit`. Each read makes one SDK call.

Thread entries use the ordinary entity decoder. Activity streams and
updates have separate callable classes because an update ID identifies
an event. Both use the same missing-key behavior as summaries. Linked
entities inherit the client site, and the decoder preserves server order.

### Summary queries

An aggregate selection identifies a summary query. Its compiled dictionary
shares `entity`, `filters` and optional `include_archived_projects` with
ordinary reads. It contains `summary_fields` and, when requested, `grouping`
in place of row selection, sort and paging options. The query checks for
duplicate source fields and output names before calling the client.

`summarize` calls the SDK once. The decoder uses the selection to map
source names to aliases in the totals and recursively in each group. Group
labels, values and children live outside the callable field table, so these
names are available as aliases. Group values use the same conversion as
ordinary fields, including site-aware linked entities.

### Entity representation

References made with `entity` and results returned by `find` share the Scheme class `<entity>`. Ocotillo's `define-class` with the Python `object` base makes its Scheme-defined `__call__` method available to procedure calls and `map`. The class and its field table accessor stay inside the library.

`(task key)` reads one literal key. `(task key fallback)` uses the fallback only for an absent key. ShotGrid dotted paths remain single keys. Calling a returned link, as in `((task 'project) 'name)`, reads an already loaded entity. Neither operation fetches data.

Entity identity consists of the SDK server name, symbolic entity type and positive exact ID. A reference carries no extra fields. A read stores the returned fields in a private SRFI 69 hash table. The public API has no setters. Use `entity=?` for identity comparisons across different projections of the same record.

`find` calls the SDK's `find` method once and eagerly converts the result. Nested dictionaries with both identity keys become records with the parent's site, and Python lists become Scheme lists. Other values, including Python dates, nulls and opaque dictionaries, pass through unchanged. The record interface is read-only, although individual field values may still be mutable. Missing fields never cause an implicit query.

Use `dict->entity` to apply the same conversion to a single Python record without a client. Use `entity->dict` at a Python boundary to rebuild a dictionary including all loaded fields. This recursively exports entity links and lists, without retaining the original SDK response or adding site metadata. Opaque values keep their original identity.

The client supplies its site through `config.server`. A missing server gives the record site `#f`, which compares equal only to another unknown site. The compiler emits only type and ID for filter values, so the caller is responsible for using links on the correct site.

### Target arguments for new SDK methods

Check each parameter independently, including optional scopes and batch
requests. Use the same forms for a read and a write to the same target.

| Parameter | Scheme inputs | Existing examples |
| --- | --- | --- |
| One fixed entity type | ID or matching entity via `known-target` | Note threads, Attachment downloads, Project scopes in schema and text search |
| Multiple possible entity types | Type and ID or an entity via `with-target` | Activity, writes, batch requests, uploads and thumbnail sources |
| Mixed links or untyped field values | Explicit entities for links, ordinary numbers for numeric data | Write values, predicates and thumbnail target lists |

Normalize locally. Never fetch a record to resolve its identity. Keep a
supplied record through site validation, especially when a batch defers
the client choice. Test both forms against the same SDK arguments, and
check that invalid IDs, wrong types and foreign targets make zero calls.

### Single reads and write operations

`find-one` shares the query compiler and option builder with `find`. It passes
the supplied order, visibility flags and filter presets and lets the SDK's
`find_one` method impose a limit of one. It rejects `page` because the SDK
cannot fetch a specific page with `find_one`. An SDK miss becomes Scheme `#f`. A Python null in a returned entity field
still remains `None`.

`create!` and `update!` translate field association lists into fresh SDK
dictionaries. Before invoking a write method, the library checks the target
and linked entities against the client's known site. It recursively converts
lists and vectors and reduces linked entities to type and ID. A trailing
`select` on create supplies `return_fields`. For updates, the field converter
collects `add-links` and `remove-links` modes in a separate
`multi_entity_update_modes` dictionary. It omits that keyword for ordinary
replacements. Individual writes and batch requests share these conversions.
The SDK response goes through the same conversion as a read, so an update preserves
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

### Files and thumbnails

[shotgun-files.scm](src/ocotillo_shotgun_provider/scheme/shotgun-files.scm)
converts SDK attachment IDs into site-aware references. The SDK handles
upload routing, thumbnail processing requests and download transport.
Sharing validates all entities and builds a fresh target list because
the SDK removes the first target when uploading a file. Download arguments
retain an existing attachment URL. Memory downloads convert Python bytes
to Scheme bytevectors. Disk downloads pass the destination directly to
the SDK.

### Schema discovery and editing

[shotgun-schema.scm](src/ocotillo_shotgun_provider/scheme/shotgun-schema.scm)
is included in the same public library. Schema reads go directly to the SDK.
Queries and entity writes never trigger schema discovery. The full schema
closes over the returned dictionaries and constructs fields on demand. Each
field keeps its site, entity type and internal name separate from the SDK's
property descriptors. The descriptors retain both values and editability.

Creation uses the internal name assigned by the server. The returned partial
field can be edited immediately. Updates and deletes check the field's site
and send its original identity. Project visibility requires an explicit
Project on update, regardless of the discovery scope.

### Client construction

1. `(Shotgun ...)` loads the working directory's `.env` at construction time. Process values take precedence over the file. Explicit credentials select one complete mode. An explicit URL or transport setting alone can inherit environment credentials.
2. Scheme validates the options and authentication mode, then maps `url` to `base_url`. Validation errors omit credential values.
3. [client.py](src/ocotillo_shotgun_provider/client.py) validates transport settings and constructs a real SDK client with connection deferred. It withholds the one-time auth token while installing per-client settings, leaving server discovery and login to the first operation on each worker.

4. The constructor supplies Ocotillo’s `make-worker-local` to the bridge.
   The returned SDK instance holds a private getter. `sdk-method` resolves
   the current worker’s client before calling the SDK. Each handle has a
   separate getter, including logins to the same site. Injected clients
   pass through unchanged. The application owns any concurrency limit.

The constructor performs no network I/O. The first worker to use two-factor
login exchanges the code under a per-handle lock. It publishes the session
token before releasing the lock. An unsuccessful exchange requires a new
handle so another worker cannot replay the code. Ordinary capability
requests can run concurrently.

Compilation requires neither credentials nor a connection. A caller with an existing client can bypass construction entirely. Recheck first-request behavior and credential cleanup on SDK upgrades because the bridge follows the SDK's initialization sequence.

## Proposed internal boundaries

Extract separate libraries only when another consumer needs them or isolated tests justify the extra packaging and macro-import work.

| Responsibility | Owner | Next change |
| --- | --- | --- |
| Syntax, constructors and validation | Scheme query layer | Distinguish an omitted clause from an invalid supplied value. Validate query structure before any client call. |
| Query representation | Private Scheme helpers | Keep clauses keyed by name inside the private query record. |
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
