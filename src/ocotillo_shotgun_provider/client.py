"""Construct real Shotgun clients with transport settings before initial I/O."""

import math
from numbers import Real
from threading import Lock, current_thread
from urllib.parse import urlsplit

from shotgun_api3 import Shotgun


def _configured(**options):
    """Internal Scheme bridge; transport options are not constructor kwargs."""
    transport = {}
    if "timeout_secs" in options:
        timeout = options.pop("timeout_secs")
        try:
            valid = (
                not isinstance(timeout, bool)
                and isinstance(timeout, Real)
                and timeout > 0
                and math.isfinite(timeout)
            )
        except (OverflowError, ValueError, TypeError):
            valid = False
        if not valid:
            raise ValueError("Shotgun: timeout_secs must be a positive finite number")
        transport["timeout_secs"] = timeout
    if "max_rpc_attempts" in options:
        attempts = options.pop("max_rpc_attempts")
        if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts <= 0:
            raise ValueError(
                "Shotgun: max_rpc_attempts must be a positive exact integer"
            )
        transport["max_rpc_attempts"] = attempts

    # connect=False alone is insufficient: upstream exchanges auth_token even
    # then. Withhold it until all per-client config has been installed.
    auth_token = options.pop("auth_token", None)
    client = Shotgun(connect=False, **options)
    for name, value in transport.items():
        setattr(client.config, name, value)
    client.config.auth_token = auth_token

    return client


def configured_shotgun(make_worker_local, **options):
    """Validate immediately, then connect only on workers that use this handle."""
    url = urlsplit(options["base_url"])
    if url.scheme not in ("http", "https") or not url.hostname:
        raise ValueError("Shotgun: expected an HTTP or HTTPS site URL")
    _ = url.port  # Validate malformed and out-of-range ports without making a request.
    owner = current_thread()
    root = _configured(**options)
    exchange = Lock()
    exchange_failed = False

    def local_client():
        return root if current_thread() is owner else _configured(**options)

    def initialize():
        nonlocal exchange_failed
        # Snapshot credentials under the same lock that replaces a one-time
        # code with its session. Ordinary capability requests run in parallel.
        with exchange:
            if exchange_failed:
                raise RuntimeError("Shotgun: create a new client with a fresh two-factor code")
            client = local_client()
            if client.config.auth_token is not None:
                _discover(client)
                try:
                    token = client.get_session_token()
                except BaseException:
                    # The server may have consumed the code even if the reply
                    # was lost. Do not let a waiting worker submit it again.
                    exchange_failed = True
                    client.close()
                    raise
                finally:
                    for key in ("login", "password", "auth_token"):
                        options.pop(key, None)
                    for config in (client.config, root.config):
                        config.user_login = config.user_password = config.auth_token = None
                options["session_token"] = root.config.session_token = token
                return client
        return _discover(client)

    root._ocotillo_worker_client = make_worker_local(initialize, Shotgun.close)
    return root


def _discover(client):
    try:
        client.server_caps
        return client
    except BaseException:
        client.close()
        raise


def worker_client(client):
    """Caller-supplied SDK clients, adapters and test doubles stay caller-owned."""
    if type(client) is Shotgun:
        get = getattr(client, "_ocotillo_worker_client", None)
        if get is not None:
            return get()
    return client
