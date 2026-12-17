# ocotillo-shotgun

Requires **Ocotillo 0.14.8 or later**. Python interop uses `(ocotillo python)`.

Query and edit ShotGrid entities from [Ocotillo Scheme](https://pypi.org/project/ocotillo-scheme/). The library builds native Python arguments for `shotgun_api3` and exposes a Scheme constructor for the real `shotgun_api3.Shotgun` client.

## Setup

With [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run ocotillo tests.scm
uv run python test_connection.py
uv build
```

For local credentials, copy `.env.example` to `.env` in the directory from which you run your application. `(Shotgun)` loads `.env` when invoked (not when the library is imported), resolving it from the **current working directory**—not relative to the library source or package. `python-dotenv` leaves process environment values intact by default; explicit Scheme options retain the precedence described below.

Keep `.env` private. It is ignored by Git, but do not commit it, share it, or expose its contents in logs. Use `.env.example` only as a placeholder template, and use a protected secret store for deployed credentials. Tests should use temporary working directories and placeholder credentials rather than any personal `.env`; `uv run python test_connection.py` intercepts upstream network entry points and makes no network request.

`uv sync` installs the project and its dependencies into the project environment. The project is packaged as `ocotillo_shotgun_provider`; it registers its bundled Scheme library source with Ocotillo through the `ocotillo.library_sources` entry point. The same library directory is configured for checkout use, so `(ocotillo shotgun)` can be imported by Ocotillo without copying the library.

## Interactive demo

The [Shotgun Demo](demo/README.md) covers basic queries, async/await,
status updates and batch writes. Both write examples run locally.
The demo has its own uv project, lockfile and virtual
environment in `demo/`. Installing `ocotillo-shotgun` alone leaves out
Reactive and Qt.

From the repository root, run

```sh
cd demo
uv run --locked --no-env-file ocotillo main.scm --offline
```

## Shotgun client and authentication

`(Shotgun)` constructs the actual imported `shotgun_api3.Shotgun` using environment settings by default. The constructor accepts script, human, and session-token credentials supported by the Python API constructor.

Set the site URL and one complete authentication mode:

```sh
export SHOTGUN_URL="https://your-site.shotgrid.autodesk.com"

# Script authentication (typical for automation)
export SHOTGUN_SCRIPT_NAME="your-script-name"
export SHOTGUN_SCRIPT_API_KEY="your-script-api-key"

# Or human authentication; optional 2FA token is an adjunct to login/password:
# export SHOTGUN_LOGIN="artist@example.com"
# export SHOTGUN_PASSWORD="your-password-or-personal-access-token"
# export SHOTGUN_AUTH_TOKEN="current-two-factor-token"

# Or session-token authentication (ShotGrid Server 5.3+):
# export SHOTGUN_SESSION_TOKEN="your-session-token"
```

`SHOTGUN_AUTH_TOKEN` is only valid with `SHOTGUN_LOGIN` and `SHOTGUN_PASSWORD`; it is not an authentication mode by itself. Do not combine script, human, and session-token credentials. Exactly one complete mode must be configured. Empty/incomplete credentials and conflicting modes are rejected before constructing the client. Error messages never include option values or secrets. Keep secrets in a protected environment/secret store; don't put them in source code, print them, or commit them.

The constructor also accepts an explicit association list of Scheme symbols or strings to values. `url` maps to Shotgun's required Python `base_url` parameter; other accepted option names match the Python constructor (`script_name`, `api_key`, `login`, `password`, `auth_token`, `session_token`):

```scheme
(import (scheme base) (ocotillo shotgun))

(define sg
  (Shotgun '((url . "https://your-site.shotgrid.autodesk.com")
             (login . "artist@example.com")
             (password . "secret")
             (auth_token . "current-two-factor-token"))))
```

Explicit values override same-named environment values. If any explicit authentication field is supplied, it selects an explicit authentication configuration: environment authentication credentials are not inherited, preventing accidentally mixing modes. An explicit URL can override `SHOTGUN_URL`; if omitted, that environment URL is used. Without explicit auth settings, all configured environment auth fields are considered and ambiguity/incompleteness is rejected. The association list must have unique, recognized keys; unknown and duplicate keys are errors. Authentication options are passed as Python constructor keywords, including `base_url` (the Python API calls the URL argument `base_url`).

### Per-client transport settings

The same options alist also accepts `timeout_secs` and `max_rpc_attempts`:

```scheme
;; Inherit the URL and complete authentication configuration from the environment.
(define sg
  (Shotgun '((timeout_secs . 12) (max_rpc_attempts . 1))))
```

- `timeout_secs`: a positive finite real number of seconds (fractional values are supported). It sets `sg.config.timeout_secs`, the upstream blocking socket/transport timeout, **not** an overall request deadline.
- `max_rpc_attempts`: a positive exact integer, setting `sg.config.max_rpc_attempts`. `1` disables retries in the upstream transport retry loop. It does **not** disable the separate upstream HTTP 502/504 retry mechanism, which uses its own constants.

Booleans, zero/negative values, nonfinite timeouts, and inexact attempt counts (such as `1.0`) are rejected. Omitted settings retain upstream defaults (currently `None` for timeout and `3` transport attempts in shotgun-api3 3.10.5). No new environment variables or `connect` option are introduced. Transport-only options do not select explicit authentication or suppress environment credentials. Symbol and string keys are equivalent, including for duplicate detection. Validation diagnostics do not include option values.

Settings apply to this client only, before **any** capability or authentication request; no global socket default or upstream class is modified. The returned object is still the actual `shotgun_api3.Shotgun`, not a wrapper or subclass. Initialization remains eager like the upstream default constructor: the bridge constructs with `connect=False`, applies settings, then loads server capabilities. Because upstream exchanges a supplied 2FA `auth_token` even with `connect=False`, the bridge withholds it during construction, restores it after configuration, and exchanges it after capability discovery. On successful exchange it retains the session token and clears login/password/auth_token exactly as upstream does. Network failures continue to propagate normally.

Offline connection tests exercise real upstream initialization with mocked network entry points, including 2FA exchange and credential cleanup, settings on the very first request, auth precedence, defaults, isolation, unchanged global socket timeout, and value-free validation. Run from the repository root with `uv run python test_connection.py`; all Python test functions in that file are executed.

## Query API

Import `(ocotillo shotgun)` and construct an explicit query with `query` and `select`; add `where` when you want to filter. Inside the `where` predicate, `=` means `is`, `!=` means `is_not`, `contains` and `not-contains` map to their matching relations, `in` and `not-in` accept collections, and `<`/`>` mean `less_than`/`greater_than`. `and`/`or` compose nested groups. Field identifiers are treated as field names (not evaluated variables), while value expressions are evaluated normally. These spellings are interpreted only by `where`; Scheme operators outside it retain their normal behavior. The legacy `(is ...)`, `(in ...)`, `(filter ...)`, `(all ...)`, and `(any ...)` constructors remain supported. `filter` remains the generic escape hatch for any ShotGrid simple-filter relation, including relations without shorthand. ShotGrid relations are field-type-specific: confirm that a relation is valid for the field type in your ShotGrid schema. The first argument to `query` declares the entity type to search (for example, `'Version`). A linked entity field uses `(entity 'Type id)` as its filter value; this is a reference to one specific ShotGrid record, not a query declaration. It compiles to the native Python dictionary `{"type": "Type", "id": id}`. The type can be a symbol or string, and the id must be a positive exact integer. References work directly as `=` values and inside `in` collections:

The scoped shorthand syntax looks like ordinary Scheme, but has query meaning only in the body of `where`; elsewhere Scheme's normal operators (including `=`, `and`, `or`, `<`, and `>`) are unchanged:

```scheme
(where (and (= project (entity 'Project 327))
            (or (= sg_status_list "rev")
                (= sg_status_list "pnd"))))
```


```scheme
(import (scheme base) (ocotillo shotgun))

(find sg
      (query 'Version                         ; search Version records
             (where (and (= project (entity 'Project 42))
                         (or (= sg_status_list "rev")
                             (in 'entity (list (entity 'Shot 120)
                                               (entity 'Shot 121))))))
             (select 'code 'project 'entity)))
```

Here `'Version` is the entity declaration for the query, while `(entity 'Project 42)` and `(entity 'Shot 120)` are linked-record references used as filter values. Omitting `where` queries all entities of the selected type.

Relation operators can be combined, and reusable named filters can be ordinary Scheme procedures that return constructor ASTs. Calls to those procedures are evaluated as part of the scoped predicate, so their returned conditions compose with shorthand groups:

```scheme
(define (approved-status)
  (in 'sg_status_list '("rev" "pnd")))

(query 'Version
       (where (and (approved-status)
                   (!= code "obsolete")
                   (> frame 100)))
       (select 'id 'code))
```

The `in` collection compiles to a native Python list. A linked-entity reference or collection of references likewise compiles to native Python dictionaries/lists. ShotGrid relations are field-type-specific; generic `(filter 'field "relation" value)` remains available for any relation supported by your field schema.

A focused linked-entity filter can be written directly with `is`. This Scheme query and its Python equivalent ask for Version records linked to Project 42, returning the same selected fields:

**Scheme:**

```scheme
(find sg
      (query 'Version
             (where (= project (entity 'Project 42)))
             (select 'id 'code 'project 'entity)))
```

**Python equivalent (using an already configured client):**

```python
sg.find(
    "Version",
    [["project", "is", {"type": "Project", "id": 42}]],
    ["id", "code", "project", "entity"],
)
```

### Callable Scheme entities

**Breaking change.** `find` returns a Scheme list of callable entities in SDK order, or `'()` for no matches. Remove `python-list->list` around results and replace `(dict-ref task "content")` or `(field task 'content)` with `(task 'content)`. The following examples assume a configured `sg`.

```scheme
(import (scheme base) (ocotillo shotgun))

(define tasks
  (find sg
        (query 'Task
               (where (= project.Project.name "Desert Bloom"))
               (select 'content 'sg_status_list 'project 'entity.Shot.code)
               (limit 20))))

(define (task-row task)
  (map task '(id content sg_status_list)))

(map task-row tasks)
```

An entity takes a symbol or string and an optional default. A missing key raises an error unless you supply a default. An existing key keeps its value, including `#f`, Python `None`, and the empty list.

```scheme
(define (task-summary task)
  (list (task 'content)
        (task "description" "")
        (task 'entity.Shot.code "—")))
```

**Dotted paths and local links.** ShotGrid field hopping uses a literal key such as `entity.Shot.code` in `where`, `select`, and result lookups. Selecting that path alone does not load `entity`. When you select `project` itself and the link is populated, `((task 'project) 'name)` calls the linked Project. The second argument to `(task 'project 'name)` is a fallback value. Neither form issues a network request.

**Display names.** `(entity-display-name record)` returns the first nonempty
string in `name`, `code`, or, for Tasks, `content`. It reads only loaded fields
and never queries ShotGrid. An unnamed record, an ID-only reference, `#f`
or Python `None` gives `#f` unless you pass a fallback.

```scheme
(define (project-name task)
  (entity-display-name (task 'project #f) "—"))
```

Use `(task 'name #f)` to read just the literal `name` field. For nullable
fields in general, use `none?` from `(ocotillo python)`. Scheme treats
Python `None` as true, so `or` alone will not replace it.

- `(entity 'Project 42)` constructs a callable reference. References and read results both satisfy `entity?`. Use `entity-type` and `entity-id` to get the symbolic type and positive exact integer ID.
- Linked dictionaries with both `"type"` and `"id"` become entities. Lists become Scheme lists. For a populated list of assignees, use `(map entity-id (task 'task_assignees))`.
- `entity=?` compares site, type, and ID regardless of selected fields. `entity-site` returns the client's configured server name (including an explicit port) or `#f` when unknown. Manual references and entities built from dictionaries have unknown sites. Two unknown sites compare equal, and an unknown site differs from a known site.
- `(entity-reference task)` retains the entity's identity and drops its extra fields. It also accepts raw Python records. Use `dict->entity` to import a Python record with its fields intact. The SDK receives only type and ID for links in filters, so use records from the target site.

You can reuse a list of returned entities directly in a second query.

```scheme
(define shots
  (find sg
    (query 'Shot (where (= project (entity 'Project 42))) (select 'id))))

(define versions
  (if (null? shots)
      '()
      (find sg
        (query 'Version (where (in entity shots)) (select 'code 'entity)))))
```

These are separate reads. Pair results by linked entity identity if needed. Passing an entity into a filter includes only its type and ID. For explicit Python export, `(entity->dict task)` creates a dictionary containing all loaded fields, including nested records and lists. It omits site metadata. See [Python embedding](#python-embedding) for a complete example.

### Ordering and limits

`filter` accepts any ShotGrid simple-filter relation string; `is` and `in` are conveniences for the common relations. `order` accepts one or more `(asc field)` / `(desc field)` sort specifications, and `limit` accepts a nonnegative integer. These clauses can appear alongside `where` and `select` in any order.

**Scheme:**

```scheme
(find sg
      (query 'Version
             (where (filter 'name "contains" "Scooby"))
             (select 'id 'name)
             (order (desc 'created_at) (asc 'name))
             (limit 25)))
```

**Python equivalent (using an already configured client):**

```python
sg.find(
    "Version",
    [["name", "contains", "Scooby"]],
    ["id", "name"],
    order=[
        {"field_name": "created_at", "direction": "desc"},
        {"field_name": "name", "direction": "asc"},
    ],
    limit=25,
)
```

This is the native `shotgun_api3.Shotgun.find` call; the Python API takes its filters, fields, ordering, and limit directly, while the Scheme DSL compiles the query to those native arguments.

`find` takes the caller-provided `sg` and a query. It compiles fields and filters to Python-native lists and dictionaries, then delegates to that exact `shotgun_api3.Shotgun` instance's `find` method. Optional `order` and `limit` clauses are passed using the API's corresponding keyword arguments; without them, the existing three-positional-argument call is preserved. The client must return a list of records containing `type` and `id`.

**Python client setup and equivalent Project queries:**

```python
import os
import shotgun_api3

# Supply these environment values yourself; shotgun_api3 does not load .env.
sg = shotgun_api3.Shotgun(
    os.environ["SHOTGUN_URL"],
    script_name=os.environ["SHOTGUN_SCRIPT_NAME"],
    api_key=os.environ["SHOTGUN_SCRIPT_API_KEY"],
)

# All Projects (empty filters), then a filtered query.
projects = sg.find("Project", [], ["id", "name"])
example_projects = sg.find(
    "Project", [["name", "is", "Example"]], ["id", "name"]
)
```

The Python client must be configured by the caller; unlike Scheme's `(Shotgun)`, this constructor does not load `.env` for you. Set the environment variables before running Python or pass credentials through your application's protected configuration.

**Scheme equivalent:**

```scheme
(import (scheme base) (ocotillo shotgun))

(define sg (Shotgun))
(define projects
  (find sg
        (query 'Project
               (select 'id 'name)))) ; all Projects

;; Add a where clause to narrow the results.
(define example-projects
  (find sg
        (query 'Project
               (where (= name "Example"))
               (select 'id 'name))))
```

`find` remains explicit about its client, so callers can inject a client configured with other supported auth options or a test double. There is no `find-from-environment` shortcut, avoiding a redundant query entry point.

## Reading one entity and writing changes

`(find-one sg task-query)` returns the first matching entity or `#f`. It uses
the same filters, selected fields and ordering as `find`. The SDK fixes the
result limit at one, so you can reuse a query with any list limit.

The following example defines a procedure that marks one Task final and
returns the refreshed list. Loading the definitions makes no requests.
Calling the procedure **changes the specified Task on the connected site**.

```scheme
(import (scheme base) (ocotillo shotgun))

(define in-progress
  (query 'Task
    (where (= sg_status_list "ip"))
    (select 'content 'sg_status_list)
    (order (desc 'updated_at) (desc 'id))
    (limit 20)))

(define (mark-final! sg task)
  (update! sg task '((sg_status_list . "fin")))
  (find sg in-progress))
```

The second call is explicit because a final Task no longer belongs in the
in-progress results. Applications decide when to refresh. If a write succeeds
and the refresh fails, retry the read separately.

| Procedure | Result |
| --- | --- |
| `(create! sg 'Task fields)` | A new entity with the fields the SDK returned, often just type and ID |
| `(update! sg task fields)` | A new entity with the SDK's response. The original Task keeps its previous values |
| `(delete! sg task)` | The SDK's boolean indicating whether the record was retired |
| `(revive! sg task)` | The SDK's boolean indicating whether the record was restored |

For an existing record, pass a returned entity or a reference such as
`(entity 'Task 42)`. The library takes the type and ID from the target.
Write only the fields you intend to change, using an association list with
unique symbol or string keys. The keys `id` and `type` belong to the target.

```scheme
(import (scheme base) (ocotillo shotgun))

(define (create-task! sg project title assignees)
  (create! sg 'Task
    `((project . ,project)
      (content . ,title)
      (task_assignees . ,assignees))))
```

Here `project` is an entity and `assignees` is a list of entities. Each link
sends only type and ID. Use an empty list to send an empty collection,
`#f` for a boolean false, and `None` from `(ocotillo python)` for a Python null.
The library rejects a target or link from a known different site before
calling the SDK. For references with an unknown site, the caller is
responsible for choosing the correct client.

Write results can omit fields you previously read. Use `entity=?` to
compare identity and `find-one` to request a particular set of fields again.
SDK exceptions propagate to the caller. The library adds no retries or
automatic refreshes. The SDK retains its configured transport behavior
and its special handling of thumbnail uploads.

If you also need list operations, `(prefix (scheme list) list-)` keeps
`list-find` and `list-delete!` separate from the ShotGrid operations.

## Batch writes

`create-request`, `update-request` and `delete-request` each describe one
write. They take the same arguments as their immediate counterparts except
for the client. Only `batch!` sends the list to ShotGrid.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (reorganize-tasks! sg project shot task obsolete)
  (define requests
    (list
      (sg:create-request 'Task
        `((project . ,project) (entity . ,shot) (content . "Lighting")))
      (sg:update-request task '((sg_status_list . "fin")))
      (sg:delete-request obsolete)))
  (sg:batch! sg requests))
```

Calling this procedure on a live client creates a Lighting Task, marks
`task` final and retires `obsolete`. Try the [Batch Writes demo](demo/README.md#batch-writes)
to run it against local data.

`batch!` checks every request, including targets and links, before sending
one [SDK transaction](https://developers.shotgridsoftware.com/python-api/reference.html#shotgun_api3.shotgun.Shotgun.batch).
The writes succeed or fail together. Results follow request order. Here the
list contains the new Task, the updated Task and the delete boolean. Each
entity contains only the fields the SDK returned. An empty list returns
`'()` without a client call. SDK errors propagate to the caller.

## Python embedding

Ocotillo's `Session` can evaluate Scheme source with caller-provided Python globals. Create or obtain the configured ShotGrid client in Python and pass it as `sg`:

```python
import ocotillo

# `sg` is an existing, caller-configured shotgun_api3.Shotgun instance.
env = {"__name__": "__main__", "sg": sg}
session = ocotillo.Session(env)
session.bootstrap()
session.run("""
(import (scheme base) (ocotillo python) (ocotillo shotgun))
(define projects
  (find sg
        (query 'Project
               (where (is 'name "Example"))
               (select 'id 'name))))
(define result (list->python-list (map entity->dict projects)))
""")
result = env["result"]  # Python list of exported project dictionaries
```
