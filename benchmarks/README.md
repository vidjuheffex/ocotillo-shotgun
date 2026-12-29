# Reusing ShotGrid clients

Run from the PR checkout with a separate checkout of the baseline.

```sh
git worktree add --detach ../shotgun-main a6f31d5
uv run --locked python benchmarks/connections.py ../shotgun-main
```

Each case makes 100 Task reads against a local HTTP server using the real
ShotGrid SDK. The test server returns one Task and counts new connections
and server information requests. No studio credentials or live site needed.
Each trial runs in a new process with the PR's dependencies. Timing includes
client creation, query execution and pool shutdown. Imports and Scheme
compilation happen before the timer starts.

## Results

Seven runs in alternating order on CPython 3.12.16, Ocotillo 0.15.13 and
shotgun-api3 3.10.5. Times are milliseconds for all 100 reads.

| Application | Median | Range | Connections |
| --- | ---: | ---: | ---: |
| Python, synchronous | 45.56 | 36–49 | 1 |
| main, synchronous | 54.26 | 46–68 | 1 |
| PR, synchronous | 45.51 | 41–58 | 1 |
| main, one background worker | 69.08 | 57–93 | 1 |
| PR, one background worker | 84.31 | 63–120 | 2 |
| Python, four workers, thread-local clients | 92.97 | 74–106 | 4 |
| main, four workers, application manages reuse | 115.85 | 96–165 | 4 |
| PR, four workers, automatic reuse | 103.39 | 92–160 | 5 |

The synchronous cases reuse one client. In the one-worker case on main,
the caller creates a client and passes it to a worker with no simultaneous
access. The PR opens a separate connection on that worker, which adds a
server information request and was slower in this run.

For four workers, the benchmark submits 25 groups of four reads. On main
the application wraps the constructor in Ocotillo's `make-worker-local`.
Python uses `threading.local()` and `ThreadPoolExecutor`. Both create clients
only on workers. The PR keeps the existing constructor's immediate server
check, so the caller opens a fifth connection. The four workers reuse their
own connections. The number of server information requests equaled the
number of connections in every trial.

The timing ranges overlap. The reliable difference is who manages the
clients. Direct Python returns dictionaries and Scheme also decodes entities.
This small local workload cannot predict live site latency or throughput.
