"""Compare two Shotgun checkouts with the same SDK and a loopback RPC server."""
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class RPC(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        method = payload["method_name"]
        self.server.calls.append((self.client_address, method))
        if method == "info":
            result = {"version": [7, 4, 0], "api_max_entities_per_page": 500}
        elif method == "read":
            result = {"entities": [{"type": "Task", "id": 1}]}
        else:
            raise AssertionError(method)
        data = json.dumps({"results": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def python_workload(url, parallel):
    from concurrent.futures import ThreadPoolExecutor
    from shotgun_api3 import Shotgun

    def read(_):
        if not hasattr(local, "client"):
            local.client = Shotgun(url, script_name="bench", api_key="offline")
        tasks = local.client.find("Task", [], ["id"], limit=1)
        if len(tasks) != 1:
            raise AssertionError("missing Task")

    local = threading.local()

    def run(count):
        if not parallel:
            for i in range(count):
                read(i)
            local.client.close()
            return

        # Release each client on the thread that created it.
        barrier = threading.Barrier(4, timeout=5)

        def close(_):
            barrier.wait()
            if hasattr(local, "client"):
                local.client.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            for _ in range(count // 4):
                list(pool.map(read, range(4)))
            list(pool.map(close, range(4)))

    return run


def trial(mode, count):
    import ocotillo
    import ocotillo_shotgun_provider.client as bridge

    assert Path(bridge.__file__).resolve().is_relative_to(Path.cwd() / "src")
    session = ocotillo.Session()
    with ThreadingHTTPServer(("127.0.0.1", 0), RPC) as server:
        server.calls = []
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        session["url"] = f"http://127.0.0.1:{server.server_port}"
        session.eval("""
            (import (scheme base) (ocotillo python) (ocotillo executors) (srfi 290) (prefix (shotgun) sg:))
            (define (connect)
              (sg:Shotgun (list (cons 'url url) (cons 'script_name "bench")
                                (cons 'api_key "offline") (cons 'max_rpc_attempts 1))))
            (define query (sg:query 'Task (sg:select 'id) (sg:limit 1)))
            (define (read-task client)
              (unless (= 1 (length (sg:find client query))) (error "missing Task")))
            (define (run n work)
              (do ((i 0 (+ i 1))) ((= i n)) (work)))
        """)
        if mode.startswith("python-"):
            measure = python_workload(session["url"], mode == "python-four")
        elif mode == "sync":
            source = "(let ((sg (connect))) (run n (lambda () (read-task sg))))"
        elif mode == "serial":
            source = """(let ((sg (connect)))
              (call-with-executor (make-bounded-executor 1)
                (lambda (pool)
                  (parameterize ((current-executor pool))
                    (run n (lambda () (await (async (read-task sg)))))))))"""
        else:
            binding, client = {
                "manual": ("(make-worker-local connect (lambda (c) (.close c)))", "(sg)"),
                "reuse": ("(connect)", "sg"),
            }[mode]
            source = f"""(let ((sg {binding}))
              (call-with-executor (make-bounded-executor 4)
                (lambda (pool)
                  (parameterize ((current-executor pool))
                    (define (submit x) (async (read-task {client})))
                    (run (quotient n 4)
                         (lambda () (await-all (map submit '(1 2 3 4)))))))))"""
        if not mode.startswith("python-"):
            session.eval(f"(define (measure n) {source})")
            measure = session["measure"]
        start = time.perf_counter()
        measure(count)
        elapsed = time.perf_counter() - start
        server.shutdown()
        calls = Counter(m for _, m in server.calls)
        assert calls["read"] == count, calls
        return [round(elapsed * 1000, 2), calls["info"], len(set(a for a, _ in server.calls))]


def compare(base):
    current = Path(__file__).resolve().parents[1]
    cases = [(folder, mode) for mode in ("sync", "serial") for folder in (base, current)]
    cases += [(base, "manual"), (current, "reuse")]
    cases += [(current, "python-sync"), (current, "python-four")]
    results = {case: [] for case in cases}
    for index in range(7):
        for folder, mode in (cases if index % 2 == 0 else reversed(cases)):
            env = {**os.environ, "PYTHONPATH": str(folder / "src"), "NO_PROXY": "127.0.0.1"}
            output = subprocess.check_output(
                [sys.executable, str(Path(__file__).resolve()), "--trial", mode],
                cwd=folder, env=env, text=True, timeout=60)
            results[folder, mode].append(json.loads(output))
    for (folder, mode), rows in results.items():
        print("Python" if mode.startswith("python-") else ("main" if folder == base else "PR"), mode,
              "median ms, info RPCs, sockets:", list(map(statistics.median, zip(*rows))),
              "trials:", rows)


if __name__ == "__main__":
    if sys.argv[1] == "--trial":
        print(json.dumps(trial(sys.argv[2], 100)))
    else:
        compare(Path(sys.argv[1]).resolve())
