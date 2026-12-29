# Authentication

`(sg:Shotgun)` returns a configured `shotgun_api3.Shotgun` client.
It reads `.env` in the current working directory when called. Exported
environment variables take precedence over the file.

## Configure a site

Set `SHOTGUN_URL` and choose one complete row.

| Authentication | Required variables | Optional |
| --- | --- | --- |
| Script | `SHOTGUN_SCRIPT_NAME`, `SHOTGUN_SCRIPT_API_KEY` | |
| User | `SHOTGUN_LOGIN`, `SHOTGUN_PASSWORD` | `SHOTGUN_AUTH_TOKEN` for two-factor authentication |
| Session | `SHOTGUN_SESSION_TOKEN` | |

In a checkout, copy `.env.example` to `.env` and replace the placeholders.
Keep this file private and out of Git. In a deployed application, supply
credentials through your secret store. The client rejects conflicting or
incomplete credentials before connecting. Validation errors omit the values.

```scheme
(import (scheme base) (prefix (shotgun) sg:))

(define sg (sg:Shotgun))
```

## Pass options directly

An association list can override the URL or supply credentials. Keys
may be symbols or strings. The constructor rejects duplicate and unknown
keys. This example reads the token from the process environment.

```scheme
(import (scheme base) (scheme process-context) (prefix (shotgun) sg:))

(define sg
  (sg:Shotgun
    (list (cons 'url "https://your-site.shotgrid.autodesk.com")
          (cons 'session_token (get-environment-variable "SHOTGUN_SESSION_TOKEN")))))
```

`url` maps to the Python client's `base_url`. Credential keys follow the
Python API. Use `script_name` and `api_key`, `login` and `password` with an
optional `auth_token`, or `session_token`. Supplying any of these credentials
selects the entire authentication mode explicitly. The client then ignores
all environment credentials. Omitting `url` still uses `SHOTGUN_URL`.

## Timeouts and retries

Set transport options independently of authentication.

```scheme
(import (scheme base) (prefix (shotgun) sg:))

(define sg
  (sg:Shotgun '((timeout_secs . 12) (max_rpc_attempts . 1))))
```

- `timeout_secs` sets a socket timeout in seconds. Use a positive, finite
  number. A request with multiple network operations can take longer.
- `max_rpc_attempts` takes a positive exact integer. Setting it to `1`
  disables transport retries. The SDK handles HTTP 502 and 504 retries separately.

The SDK defaults in 3.10.5 are `None` and three attempts. Both settings
apply only to the new client, including its first server capability request
and any two-factor token exchange. Successful token exchange stores a
session token and clears the login, password and temporary token. Network
errors propagate to the caller.

## Using the same client from multiple workers

Create `sg` once. Calls through `(shotgun)` reuse the original Python client
on the creating worker. Each additional worker opens its own client the
first time it uses that handle. This follows the SDK's
[threading guidance](https://developers.shotgridsoftware.com/python-api/cookbook/usage_tips.html#multi-threading).
Each worker uses the original connection settings. With two-factor login,
workers use the issued session token. They never repeat the one-time code.

The application can cap simultaneous requests. Here two queries can run
at once, even if the application submits more. With no selected executor,
ordinary `async` scheduling applies.

```scheme
(import (scheme base) (srfi 290) (ocotillo executors) (prefix (shotgun) sg:))

(define sg (sg:Shotgun))
(define (load-ids kind)
  (async (sg:find sg (sg:query kind (sg:select 'id) (sg:limit 20)))))

(call-with-executor (make-bounded-executor 2)
  (lambda (pool)
    (parameterize ((current-executor pool))
      (await-all (map load-ids '(Task Shot Asset))))))
```

Construction checks the site URL, credentials and transport options locally.
The first operation on each worker contacts the server. Two workers making
all the queries use two connections. The caller opens a third only if it
also makes a query. Handle network and authentication errors at the first
operation. If a two-factor exchange fails, create a new handle with a fresh
code. Worker retirement closes its clients. The original main-thread client normally lives until
interpreter shutdown. Reuse a handle for each login and create a new one
when credentials change. The SDK may reconnect a stale socket.

These guarantees apply to operations through `(shotgun)`. Direct Python
method calls bypass the lookup. Existing clients passed in by Python stay
under the caller's control, including thread safety and cleanup.
