# ocotillo-shotgun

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

Keep `.env` private. It is ignored by Git, but do not commit it, share it, or expose its contents in logs. Use `.env.example` only as a placeholder template, and use a protected secret store for deployed credentials. Tests should use temporary working directories and placeholder credentials rather than any personal `.env`; `uv run python test_connection.py` patches the Shotgun constructor and makes no network request.

`uv sync` installs the project and its dependencies into the project environment. The project is packaged as `ocotillo_shotgun_provider`; it registers its bundled Scheme library directory with Ocotillo through the `ocotillo.library_paths` entry point. The same library directory is configured for checkout use, so `(ocotillo shotgun)` can be imported by Ocotillo without copying the library.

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

Explicit values override same-named environment values. If any explicit authentication field is supplied, it selects an explicit authentication configuration: environment authentication credentials are not inherited, preventing accidentally mixing modes. An explicit URL can override `SHOTGUN_URL`; if omitted, that environment URL is used. Without explicit auth settings, all configured environment auth fields are considered and ambiguity/incompleteness is rejected. The association list must have unique, recognized keys; unknown and duplicate keys are errors. The constructor passes a Python keyword dictionary to the real Shotgun constructor, including `base_url` (the Python API calls the URL argument `base_url`).

Offline connection tests patch the real constructor to avoid network access; they exercise each auth mode, overrides, and invalid configurations.

## Query API

Import `(ocotillo shotgun)` and construct an explicit query with `query` and `select`; add `where` when you want to filter. `is` and `in` create conditions; `all` and `any` compose one or more conditions (including nested groups). The first argument to `query` declares the entity type to search (for example, `'Version`). A linked entity field uses `(entity 'Type id)` as its filter value; this is a reference to one specific ShotGrid record, not a query declaration. It compiles to the native Python dictionary `{"type": "Type", "id": id}`. The type can be a symbol or string, and the id must be a positive integer. References work directly in `is` conditions and inside `in` collections:

```scheme
(import (scheme base) (ocotillo shotgun))

(find sg
      (query 'Version                         ; search Version records
             (where (all (is 'project (entity 'Project 42))
                         (any (is 'sg_status_list "rev")
                              (in 'entity (list (entity 'Shot 120)
                                                (entity 'Shot 121))))))
             (select 'code 'project 'entity)))
```

Here `'Version` is the entity declaration for the query, while `(entity 'Project 42)` and `(entity 'Shot 120)` are linked-record references used as filter values. Omitting `where` queries all entities of the selected type.

`filter` accepts any ShotGrid simple-filter relation string; `is` and `in` are conveniences for the common relations. `order` accepts one or more `(asc field)` / `(desc field)` sort specifications, and `limit` accepts a nonnegative integer. These clauses can appear alongside `where` and `select` in any order:

```scheme
(find sg
      (query 'Version
             (where (filter 'name "contains" "Scooby"))
             (select 'id 'name)
             (order (desc 'created_at) (asc 'name))
             (limit 25)))
```

`find` takes the caller-provided `sg` and a query. It compiles fields and filters to Python-native lists and dictionaries, then delegates to that exact `shotgun_api3.Shotgun` instance's `find` method. Optional `order` and `limit` clauses are passed using the API's corresponding keyword arguments; without them, the existing three-positional-argument call is preserved. Its return value is the ShotGrid API call's result, without wrapping or conversion. A client can be created in Scheme from the environment first:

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
               (where (is 'name "Example"))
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
