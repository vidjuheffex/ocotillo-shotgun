<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/vidjuheffex/ocotillo-shotgun/main/docs/assets/logo-dark.png">
    <img alt="Ocotillo" width="160" src="https://raw.githubusercontent.com/vidjuheffex/ocotillo-shotgun/main/docs/assets/logo.png">
  </picture>
</p>

# Ocotillo Shotgun

Ocotillo Shotgun brings the ShotGrid Python API to
[Ocotillo Scheme](https://github.com/vidjuheffex/ocotillo) with an
embedded query language and callable records.

[Documentation](https://vidjuheffex.github.io/ocotillo-shotgun/) ·
[Demo](https://github.com/vidjuheffex/ocotillo-shotgun/tree/main/demo) ·
[Changelog](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/CHANGELOG.md)

## Install

With Python 3.12–3.14, run `uv add ocotillo-shotgun` in your project.
To run the examples from this checkout, use `uv sync --locked`.

## Find in-progress tasks

Set `SHOTGUN_URL`, `SHOTGUN_SCRIPT_NAME` and `SHOTGUN_SCRIPT_API_KEY` in
your environment or a private `.env` file. See [authentication](https://vidjuheffex.github.io/ocotillo-shotgun/authentication/)
for user and session credentials.

Save this as `tasks.scm` and run `uv run ocotillo tasks.scm`.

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

## Try it offline

From the repository root, run the Qt demo to compare Scheme and Python
queries, async/await and writes using sample data. Reactive and Qt are
installed only in the demo's environment.

```sh
cd demo
uv run --locked --no-env-file ocotillo main.scm --offline
```

See [Getting started](https://vidjuheffex.github.io/ocotillo-shotgun/getting-started/) or browse the [manual](https://vidjuheffex.github.io/ocotillo-shotgun/).
