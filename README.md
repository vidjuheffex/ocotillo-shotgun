# ocotillo-shotgun

Requires **Ocotillo 0.14.6 or later**; Python interop uses `(ocotillo python)`.

A small ShotGrid query DSL for [Ocotillo Scheme](https://pypi.org/project/ocotillo-scheme/). It builds the native Python arguments expected by `shotgun_api3` and exposes a Scheme constructor for the real `shotgun_api3.Shotgun` client.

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

Import `(ocotillo shotgun)` and construct an explicit query with `query` and `select`; add `where` when you want to filter. Inside the `where` predicate, `=` means `is`, `!=` means `is_not`, `contains` and `not-contains` map to their matching relations, `in` and `not-in` accept collections, and `<`/`>` mean `less_than`/`greater_than`. `and`/`or` compose nested groups. Field identifiers are treated as field names (not evaluated variables), while value expressions are evaluated normally. These spellings are interpreted only by `where`; Scheme operators outside it retain their normal behavior. The legacy `(is ...)`, `(in ...)`, `(filter ...)`, `(all ...)`, and `(any ...)` constructors remain supported. `filter` remains the generic escape hatch for any ShotGrid simple-filter relation, including relations without shorthand. ShotGrid relations are field-type-specific: confirm that a relation is valid for the field type in your ShotGrid schema. The first argument to `query` declares the entity type to search (for example, `'Version`). A linked entity field uses `(entity 'Type id)` as its filter value; this is a reference to one specific ShotGrid record, not a query declaration. It compiles to the native Python dictionary `{"type": "Type", "id": id}`. The type can be a symbol or string, and the id must be a positive integer. References work directly as `=` values and inside `in` collections:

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

### Two-query linked-entity workflow

ShotGrid's `find` queries one entity type at a time; this DSL does not provide joins. To fetch Versions linked to a Project's Shots, query the Shots first, then pass their references to a second Versions query. `(entity-reference record)` converts a Python entity record returned by `find` (a dict with `"type"` and `"id"`) into the DSL reference form. Query results stay Python-native; convert the returned Python list only when applying Scheme list operations such as `map`:

```scheme
(import (scheme base) (ocotillo python) (ocotillo shotgun))

(define shots
  (find sg
        (query 'Shot
               (where (= project (entity 'Project 42)))
               (select 'id 'code))))

(define versions
  (find sg
        (query 'Version
               (where (in entity
                          (map entity-reference (python-list->list shots))))
               (select 'id 'code 'entity))))
```

**Python equivalent (two API calls; pairing remains client-side):**

```python
shots = sg.find(
    "Shot", [["project", "is", {"type": "Project", "id": 42}]], ["id", "code"]
)
versions = sg.find(
    "Version",
    [["entity", "in", [{"type": "Shot", "id": shot["id"]} for shot in shots]]],
    ["id", "code", "entity"],
)
shots_by_id = {shot["id"]: shot for shot in shots}
versions_by_shot = {}
for version in versions:
    linked_shot = version["entity"]
    if linked_shot["type"] == "Shot" and linked_shot["id"] in shots_by_id:
        versions_by_shot.setdefault(linked_shot["id"], []).append(version)
```

The two calls do not form a join or guarantee ordering between their results. Pairing is a separate client-side operation using the linked record's type and id. If the first query returns no Shots, skip the second call or handle the empty `in` collection according to your application needs. The helper delegates to `(entity type id)`, retaining its nonempty-type and positive-integer-id validation.
```

**Python equivalent (using an already configured client):**

```python
sg.find(
    "Version",
    [["project", "is", {"type": "Project", "id": 42}]],
    ["id", "code", "project", "entity"],
)
```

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

`find` takes the caller-provided `sg` and a query. It compiles fields and filters to Python-native lists and dictionaries, then delegates to that exact `shotgun_api3.Shotgun` instance's `find` method. Optional `order` and `limit` clauses are passed using the API's corresponding keyword arguments; without them, the existing three-positional-argument call is preserved. Its return value is the ShotGrid API call's result, without wrapping or conversion. A client can be created in Scheme from the environment first:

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

## Python embedding

Ocotillo's `Session` can evaluate Scheme source with caller-provided Python globals. Create or obtain the configured ShotGrid client in Python and pass it as `sg`:

```python
import ocotillo

# `sg` is an existing, caller-configured shotgun_api3.Shotgun instance.
env = {"__name__": "__main__", "sg": sg}
session = ocotillo.Session(env)
session.bootstrap()
session.run("""
(import (ocotillo shotgun))
(define result
  (find sg
        (query 'Project
               (where (is 'name "Example"))
               (select 'id 'name)))
""")
result = env["result"]  # the value returned by sg.find(...)
```
