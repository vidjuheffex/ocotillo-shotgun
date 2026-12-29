# Reusing ShotGrid clients

Run from the PR checkout with a separate checkout of the baseline.

```sh
git worktree add --detach ../shotgun-main 4adc5c0
uv run --locked python benchmarks/connections.py ../shotgun-main
```

Each case makes 100 Task reads against a local HTTP server using the real
ShotGrid SDK. The test server returns one Task and counts new connections
and server information requests. No studio credentials or live site needed.
Each trial runs in a new process with the PR's dependencies. Timing includes
client creation, query execution and pool shutdown. Imports and Scheme
compilation happen before the timer starts.

## Results

Two runs of seven trials with alternating order on CPython 3.12.16,
Ocotillo 0.15.13 and shotgun-api3 3.10.5. Times are milliseconds for
all 100 reads. Both Scheme checkouts run the same application.

| Application | Median | Range | Connections |
| --- | ---: | ---: | ---: |
| Python, synchronous | 47.05 | 40–92 | 1 |
| main, synchronous | 67.40 | 52–155 | 1 |
| PR, synchronous | 60.30 | 45–169 | 1 |
| main, one background worker | 113.67 | 77–292 | 2 |
| PR, one background worker | 108.14 | 71–267 | 1 |
| Python, four workers | 118.92 | 80–275 | 4 |
| main, four workers | 132.62 | 91–282 | 5 |
| PR, four workers | 173.09 | 91–304 | 4 |

For four workers, each trial submits 25 groups of four reads. Python uses
`threading.local()` and `ThreadPoolExecutor`. Both Scheme versions use a
single Shotgun handle and a bounded executor. On main the constructor
opens a connection on the calling thread, even when only workers query
the server. This PR eliminates that connection and its server information
request in every trial.

The four-worker median was 31% slower with this change. Timing ranges
overlapped substantially. This benchmark demonstrates connection counts
and does not predict live site performance. Python returns dictionaries
and Scheme also decodes entities.
