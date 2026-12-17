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
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))
```

## Pass options directly

An association list can override the URL or supply credentials. Keys
may be symbols or strings. The constructor rejects duplicate and unknown
keys. This example reads the token from the process environment.

```scheme
(import (scheme base) (scheme process-context) (prefix (ocotillo shotgun) sg:))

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
(import (scheme base) (prefix (ocotillo shotgun) sg:))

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
