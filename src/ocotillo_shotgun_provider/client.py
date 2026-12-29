"""Construct real Shotgun clients with transport settings before initial I/O."""

import math
from numbers import Real

from shotgun_api3 import Shotgun


def _open(**options):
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

    # Preserve upstream constructor ordering and eager capability discovery.
    try:
        client.server_caps
        if auth_token is not None:
            client.config.session_token = client.get_session_token()
            client.config.user_login = None
            client.config.user_password = None
            client.config.auth_token = None
        return client
    except BaseException:
        client.close()
        raise


def configured_shotgun(make_worker_local, **options):
    """Return the original SDK client and bind its peers to the same identity."""
    def initialize():
        return _open(**options)

    get = make_worker_local(initialize, Shotgun.close)
    client = get()  # Preserve eager validation and capability discovery.
    if "auth_token" in options:
        # No worker can access the getter until this constructor returns.
        # Exchange the one-time code only once, even across concurrent reads.
        for key in ("login", "password", "auth_token"):
            options.pop(key, None)
        options["session_token"] = client.config.session_token
    client._ocotillo_worker_client = get
    return client


def worker_client(client):
    """Caller-supplied SDK clients, adapters and test doubles stay caller-owned."""
    if type(client) is Shotgun:
        get = getattr(client, "_ocotillo_worker_client", None)
        if get is not None:
            return get()
    return client
