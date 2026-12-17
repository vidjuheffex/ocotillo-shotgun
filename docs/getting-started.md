# Getting started

Use Python 3.12, 3.13 or 3.14 and [uv](https://docs.astral.sh/uv/).
The package installs Ocotillo Scheme and the ShotGrid Python client.
Ocotillo discovers `(ocotillo shotgun)` automatically.

## Try the checkout

From the repository root, run the offline example.

```sh
uv sync --locked
uv run --locked ocotillo example.scm
```

The example prints the arguments for a Version query. It makes no network
request and needs no credentials. For a window with runnable examples and
a Scheme/Python switch, try the [interactive demo](demo.md).

## Use the library in a project

From your own project's directory, use `uv add /path/to/ocotillo-shotgun`
for a local checkout or `uv add ocotillo-shotgun` for the published package.
The demo keeps its Reactive and Qt dependencies separate.

## Run a query

Configure [authentication](authentication.md) in the directory where
you'll run the program. Save this as `tasks.scm`.

```scheme
(import (scheme base) (scheme write) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))
(define task-query
  (sg:query 'Task
    (sg:where (= sg_status_list "ip"))
    (sg:select 'content)
    (sg:order (sg:desc 'updated_at))
    (sg:limit 20)))

(for-each (lambda (task) (display (task 'content)) (newline))
          (sg:find sg task-query))
```

Run `uv run ocotillo tasks.scm`. Each line is the name of an in-progress
Task, ordered by the most recent update. If no Tasks match, the list is
empty and the program prints nothing.

The `sg:` prefix identifies procedures from the Shotgun library. This lets
you import `find` from `(scheme list)` alongside `sg:find`. The variable
`sg` holds the client. Building `task-query` is local, and `sg:find` runs it.

Next, [combine filters](queries.md) or [read a linked Project](entities.md).
