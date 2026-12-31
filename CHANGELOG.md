# Changelog

This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.5] - 2026-12-31

- Require Ocotillo Scheme 0.16.8 or later. The demo also requires Reactive
  and Reactive Qt 0.9.0 or later.
- Fix demo startup in normal and live-reload modes by resolving examples
  and the stylesheet relative to the demo directory.

## [0.3.4] - 2026-12-28

- Keep the Scheme and Python demo interfaces responsive during ShotGrid reads
  after Basic Usage. Show loading and failure messages and allow retries.
- Add **Reset demo** to restore each viewer tab independently, including
  simulated writes.

## [0.3.3] - 2026-12-28

- Defer ShotGrid connections until first use on each worker. Construction
  still validates settings locally. Network and login failures now surface
  on first use. A failed two-factor exchange requires a fresh code and handle.

- Reuse one SDK client per worker for each `(Shotgun)` handle. Workers
  close their own clients when they retire. Injected clients remain
  caller-owned.
- Require Ocotillo 0.15.13 and refresh both lockfiles. The demo uses
  Reactive and Reactive Qt 0.6.9. The Async/Await tab uses default scheduling.

## [0.3.2] - 2026-12-27

- Support Python 3.15 in Shotgun and its demo with Reactive and Reactive Qt 0.6.5.

## [0.3.1] - 2026-12-26

### Changed

- Generate the API reference with the project’s locked Ocotillo 0.15.7.
  Upgrading Ocotillo now updates the documentation generator too.
  The demo also uses Ocotillo 0.15.7.

## [0.3.0] - 2026-12-24

### Changed

- **Breaking:** Import the Scheme library as `(shotgun)` instead of `(ocotillo shotgun)`, consistent with other standalone Ocotillo extensions.

## [0.2.1] - 2026-12-18

### Changed

- The library and Qt demo now require Ocotillo 0.15.1 or later so the
  language server recognizes generated bindings such as `entity-id`.

## [0.2.0] - 2026-12-18

### Changed

- The library and Qt demo now require Ocotillo 0.15.0 or later.
- The demo requires Ocotillo Reactive and Reactive Qt 0.6.0 or later.

## [0.1.1] - 2026-12-17

### Added

- Twelve Scheme and Python demo pairs covering pagination, filter presets,
  search, summaries, Notes, activity, schema, Task lifecycle, assignees,
  attachments and thumbnails. All writes stay local.

## [0.1.0] - 2026-12-17

### Added

- Query ShotGrid from Ocotillo Scheme with filters, ordering, paging and field selection.
- Read linked records, search across entity types and summarize results by group.
- Create, update, retire and revive records. Submit related writes in one batch.
- Read Note threads and activity, manage attachments and thumbnails, and inspect or edit schema fields.
- Configure script, user or session authentication, timeouts and retries.
- Compare Scheme and Python examples in a standalone Qt demo with offline sample data.

[Unreleased]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.3.5...HEAD
[0.3.5]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.3.4...v0.3.5
[0.3.4]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.3.3...v0.3.4
[0.3.3]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/vidjuheffex/ocotillo-shotgun/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/vidjuheffex/ocotillo-shotgun/releases/tag/v0.1.0
