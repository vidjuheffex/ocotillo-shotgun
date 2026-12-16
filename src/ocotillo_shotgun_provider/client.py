"""Construct real Shotgun clients with transport settings before initial I/O."""

import math
from numbers import Real

from shotgun_api3 import Shotgun


def configured_shotgun(**options):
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
    client.server_caps
    if auth_token is not None:
        client.config.session_token = client.get_session_token()
        # Match upstream: discard one-use credentials only after success.
        client.config.user_login = None
        client.config.user_password = None
        client.config.auth_token = None
    return client
