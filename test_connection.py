"""Offline tests for Scheme's environment-based ShotGrid connector."""

import json
import os
import tempfile
import socket
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, patch

import ocotillo
import shotgun_api3


def scheme_connector(directory=None):
    def connect(options=None):
        bindings = {"__name__": "__main__"}
        if options is None:
            expression = "(Shotgun)"
        else:
            entries = []
            for index, (key, value) in enumerate(options):
                bindings[f"option_{index}"] = value
                entries.append(f"(cons {json.dumps(key)} option_{index})")
            expression = f"(Shotgun (list {' '.join(entries)}))"
        session = ocotillo.Session(bindings)
        previous_directory = os.getcwd()
        try:
            if directory is None:
                with tempfile.TemporaryDirectory() as isolated_directory:
                    os.chdir(isolated_directory)
                    session.run(f"""
                        (import (scheme base) (ocotillo shotgun))
                        (define result {expression})
                        """)
            else:
                os.chdir(directory)
                session.run(f"""
                    (import (scheme base) (ocotillo shotgun))
                    (define result {expression})
                    """)
        finally:
            os.chdir(previous_directory)
        return session.env["result"]
    return connect


def assert_validation_error(call, *phrases, secrets=()):
    try:
        call()
    except Exception as error:
        message = str(error)
        for phrase in phrases:
            assert phrase in message, message
        for secret in secrets:
            assert secret not in message, message
    else:
        raise AssertionError("invalid ShotGrid configuration should be rejected")


@contextmanager
def offline_requests(observe=lambda client, method: None):
    """Intercept upstream's network entry, not its constructor/auth logic."""
    def request(client, verb, path, body, headers):
        payload = json.loads(body)
        method = payload["method_name"]
        observe(client, method)
        if method == "info":
            result = {"version": [7, 4, 0], "api_max_entities_per_page": 500}
        elif method == "get_session_token":
            result = {"session_id": "offline-issued-session"}
        else:
            raise AssertionError("unexpected offline RPC")
        return (200, "OK"), {"content-type": "application/json"}, json.dumps({"results": result})

    # A missed interception must fail rather than fall through to the network.
    with patch.object(shotgun_api3.Shotgun, "_make_call", autospec=True, side_effect=request) as requests, \
            patch.object(shotgun_api3.Shotgun, "_get_connection", side_effect=AssertionError("live transport forbidden")):
        yield requests


def check_constructor(expected, call):
    initialize = shotgun_api3.Shotgun.__init__
    with offline_requests() as requests, \
            patch.object(shotgun_api3.Shotgun, "__init__", autospec=True, side_effect=initialize) as constructor:
        client = call()
    assert type(client) is shotgun_api3.Shotgun
    constructor_expected = dict(expected, connect=False)
    auth_token = constructor_expected.pop("auth_token", None)
    constructor.assert_called_once_with(client, **constructor_expected)
    methods = [json.loads(call.args[3])["method_name"] for call in requests.call_args_list]
    assert methods == (["info", "get_session_token"] if auth_token else ["info"])
    if auth_token:
        assert client.config.session_token == "offline-issued-session"
        assert client.config.user_login is client.config.user_password is client.config.auth_token is None


def test_find_passes_empty_filters_to_shotgun_client():
    class RecordingShotgun:
        def __init__(self):
            self.arguments = None

        def find(self, *arguments):
            self.arguments = arguments
            return "stub-result"

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define result
          (find sg (query 'Project (select 'id 'name))))
        """)
    assert client.arguments == ("Project", [], ["id", "name"])
    assert env["result"] == "stub-result"


def test_find_rejects_empty_computed_predicate_before_calling_client():
    """An empty computed predicate must never become an unfiltered read."""
    client = Mock()
    session = ocotillo.Session({"__name__": "__main__", "sg": client})
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define predicate '())
        """)
    assert_validation_error(
        lambda: session.run("(find sg (query 'Task (where predicate) (select 'id)))"),
        "where requires a nonempty predicate",
    )
    client.find.assert_not_called()


def test_find_preserves_empty_membership_collection():
    """An empty collection inside a condition still supplies a predicate."""
    client = Mock()
    session = ocotillo.Session({"__name__": "__main__", "sg": client})
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (find sg (query 'Task (where (in id '())) (select 'id)))
        """)
    client.find.assert_called_once_with("Task", [["id", "in", []]], ["id"])


def test_find_passes_focused_linked_entity_query_as_native_arguments():
    class RecordingShotgun:
        def __init__(self):
            self.arguments = None

        def find(self, *arguments):
            self.arguments = arguments
            return "stub-result"

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define result
          (find sg
                (query 'Version
                       (where (= project (entity 'Project 42)))
                       (select 'id 'code 'project 'entity))))
        """)
    assert client.arguments == (
        "Version",
        [["project", "is", {"type": "Project", "id": 42}]],
        ["id", "code", "project", "entity"],
    )
    assert env["result"] == "stub-result"


def test_two_query_workflow_filters_versions_by_shots_offline():
    class RecordingShotgun:
        def __init__(self):
            self.calls = []

        def find(self, *arguments):
            self.calls.append(arguments)
            if arguments[0] == "Shot":
                return [
                    {"type": "Shot", "id": 120, "code": "sh010"},
                    {"type": "Shot", "id": 121, "code": "sh020"},
                ]
            return [{"type": "Version", "id": 900, "code": "v001"}]

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run("""
        (import (scheme base) (ocotillo python) (ocotillo shotgun))
        (define shots
          (find sg (query 'Shot
                          (where (= project (entity 'Project 42)))
                          (select 'id 'code))))
        (define versions
          (find sg (query 'Version
                          (where (in entity
                                     (map entity-reference
                                          (python-list->list shots))))
                          (select 'id 'code 'entity))))
        """)

    assert client.calls == [
        (
            "Shot",
            [["project", "is", {"type": "Project", "id": 42}]],
            ["id", "code"],
        ),
        (
            "Version",
            [["entity", "in", [
                {"type": "Shot", "id": 120},
                {"type": "Shot", "id": 121},
            ]]],
            ["id", "code", "entity"],
        ),
    ]
    assert env["shots"] == [
        {"type": "Shot", "id": 120, "code": "sh010"},
        {"type": "Shot", "id": 121, "code": "sh020"},
    ]
    assert env["versions"] == [{"type": "Version", "id": 900, "code": "v001"}]


def test_find_passes_linked_entity_references_as_native_dicts():
    class RecordingShotgun:
        def __init__(self):
            self.arguments = None

        def find(self, *arguments):
            self.arguments = arguments
            return "stub-result"

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define result
          (find sg
                (query 'Version
                       (where (and (= project (entity 'Project 42))
                                   (in 'entity (list (entity 'Shot 7)
                                                     (entity 'Shot 8)))))
                       (select 'id 'project))))
        """)
    assert client.arguments == (
        "Version",
        [{"filter_operator": "all", "filters": [
            ["project", "is", {"type": "Project", "id": 42}],
            ["entity", "in", [
                {"type": "Shot", "id": 7}, {"type": "Shot", "id": 8}
            ]],
        ]}],
        ["id", "project"],
    )
    assert env["result"] == "stub-result"


def test_find_passes_order_and_limit_as_shotgun_keywords():
    class RecordingShotgun:
        def __init__(self):
            self.arguments = None
            self.keyword_arguments = None

        def find(self, entity_type, filters, fields=None, order=None,
                 filter_operator=None, limit=0):
            self.arguments = (entity_type, filters, fields)
            self.keyword_arguments = {
                "order": order,
                "filter_operator": filter_operator,
                "limit": limit,
            }
            return "stub-result"

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run('''
        (import (scheme base) (ocotillo shotgun))
        (define result
          (find sg
                (query 'Version
                       (where (filter 'name "contains" "Scooby"))
                       (select 'id 'name)
                       (order (desc 'created_at) (asc 'name))
                       (limit 25))))
        ''')
    assert client.arguments == (
        "Version", [["name", "contains", "Scooby"]], ["id", "name"]
    )
    assert client.keyword_arguments == {
        "order": [
            {"field_name": "created_at", "direction": "desc"},
            {"field_name": "name", "direction": "asc"},
        ],
        "filter_operator": None,
        "limit": 25,
    }
    assert env["result"] == "stub-result"


def test_find_with_order_and_limit_uses_actual_shotgun_find_offline():
    from shotgun_api3.shotgun import ServerCapabilities

    client = shotgun_api3.Shotgun(
        "https://example.invalid",
        script_name="test-script",
        api_key="test-key",
        connect=False,
    )
    client._server_caps = ServerCapabilities(
        client.config.server,
        {"version": [7, 4, 0], "api_max_entities_per_page": 500},
    )

    def fake_http(verb, path, body, headers):
        assert verb == "POST"
        assert path == client.config.api_path
        return (200, "OK"), {"content-type": "application/json"}, (
            '{"results": {"entities": []}}'
        )

    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    with patch.object(client, "_make_call", side_effect=fake_http) as http:
        session.run('''
            (import (scheme base) (ocotillo shotgun))
            (define result
              (find sg
                    (query 'Version
                           (where (filter 'name "contains" "Scooby"))
                           (select 'id 'name)
                           (order (desc 'created_at) (asc 'name))
                           (limit 25))))
            ''')

    assert env["result"] == []
    http.assert_called_once()
    payload = json.loads(http.call_args.args[2])
    assert payload == {
        "method_name": "read",
        "params": [
            {"script_name": "test-script", "script_key": "test-key"},
            {
                "type": "Version",
                "return_fields": ["id", "name"],
                "filters": {
                    "logical_operator": "and",
                    "conditions": [{
                        "path": "name",
                        "relation": "contains",
                        "values": ["Scooby"],
                    }],
                },
                "return_only": "active",
                "paging": {"entities_per_page": 25, "current_page": 1},
                "sorts": [
                    {"field_name": "created_at", "direction": "desc"},
                    {"field_name": "name", "direction": "asc"},
                ],
                "api_return_image_urls": True,
                "return_paging_info_without_counts": False,
            },
        ],
    }


def test_find_without_optional_clauses_uses_legacy_call_shape():
    class RecordingShotgun:
        def __init__(self):
            self.arguments = None

        def find(self, *arguments):
            self.arguments = arguments
            return "stub-result"

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define result
          (find sg (query 'Project (select 'id 'name))))
        """)
    assert client.arguments == ("Project", [], ["id", "name"])
    assert env["result"] == "stub-result"


def test_dotenv_script_auth_without_overriding_process_environment():
    # Use a temporary working directory so these tests never depend on the
    # repository's (or a developer's) .env file.
    with tempfile.TemporaryDirectory() as directory:
        env_file = Path(directory) / ".env"
        env_file.write_text(
            "SHOTGUN_URL=https://dotenv.invalid\n"
            "SHOTGUN_SCRIPT_NAME=dotenv-script\n"
            "SHOTGUN_SCRIPT_API_KEY=dotenv-secret\n",
            encoding="utf-8",
        )
        with patch.dict(os.environ, {}, clear=True):
            check_constructor(
                {"base_url": "https://dotenv.invalid", "script_name": "dotenv-script",
                 "api_key": "dotenv-secret"},
                scheme_connector(directory),
            )

        # Values already present in the process environment must beat .env.
        process_values = {"SHOTGUN_URL": "https://process.invalid",
                          "SHOTGUN_SCRIPT_NAME": "process-script",
                          "SHOTGUN_SCRIPT_API_KEY": "process-secret"}
        with patch.dict(os.environ, process_values, clear=True):
            check_constructor(
                {"base_url": "https://process.invalid", "script_name": "process-script",
                 "api_key": "process-secret"},
                scheme_connector(directory),
            )


def test_environment_script_auth():
    values = {"SHOTGUN_URL": "https://example.invalid",
              "SHOTGUN_SCRIPT_NAME": "offline-script",
              "SHOTGUN_SCRIPT_API_KEY": "script-secret"}
    with patch.dict("os.environ", values, clear=True):
        check_constructor({"base_url": values["SHOTGUN_URL"],
                           "script_name": values["SHOTGUN_SCRIPT_NAME"],
                           "api_key": values["SHOTGUN_SCRIPT_API_KEY"]}, scheme_connector())


def test_environment_human_auth():
    for auth_token in (None, "two-factor-secret"):
        values = {"SHOTGUN_URL": "https://example.invalid",
                  "SHOTGUN_LOGIN": "artist@example.invalid",
                  "SHOTGUN_PASSWORD": "human-secret"}
        expected = {"base_url": values["SHOTGUN_URL"], "login": values["SHOTGUN_LOGIN"],
                    "password": values["SHOTGUN_PASSWORD"]}
        if auth_token:
            values["SHOTGUN_AUTH_TOKEN"] = auth_token
            expected["auth_token"] = auth_token
        with patch.dict("os.environ", values, clear=True):
            check_constructor(expected, scheme_connector())


def test_environment_session_token_auth():
    values = {"SHOTGUN_URL": "https://example.invalid", "SHOTGUN_SESSION_TOKEN": "session-secret"}
    with patch.dict("os.environ", values, clear=True):
        check_constructor({"base_url": values["SHOTGUN_URL"],
                           "session_token": values["SHOTGUN_SESSION_TOKEN"]}, scheme_connector())


def test_explicit_options_override_environment_and_select_auth_mode():
    environment = {"SHOTGUN_URL": "https://environment.invalid",
                  "SHOTGUN_SCRIPT_NAME": "environment-script",
                  "SHOTGUN_SCRIPT_API_KEY": "environment-secret"}
    options = [("url", "https://explicit.invalid"), ("login", "explicit-user"),
               ("password", "explicit-password"), ("auth_token", "explicit-two-factor")]
    with patch.dict("os.environ", environment, clear=True):
        check_constructor({"base_url": "https://explicit.invalid", "login": "explicit-user",
                           "password": "explicit-password", "auth_token": "explicit-two-factor"},
                          lambda: scheme_connector()(options))


def test_explicit_script_auth_uses_environment_url():
    with patch.dict("os.environ", {"SHOTGUN_URL": "https://environment.invalid"}, clear=True):
        check_constructor({"base_url": "https://environment.invalid", "script_name": "explicit-script",
                           "api_key": "explicit-key"},
                          lambda: scheme_connector()([("script_name", "explicit-script"),
                                                     ("api_key", "explicit-key")]))


def test_explicit_session_token_and_url_override():
    with patch.dict("os.environ", {"SHOTGUN_URL": "https://environment.invalid",
                                    "SHOTGUN_SCRIPT_NAME": "environment-script",
                                    "SHOTGUN_SCRIPT_API_KEY": "environment-key"}, clear=True):
        options = [("url", "https://explicit.invalid"), ("session_token", "explicit-session")]
        check_constructor({"base_url": "https://explicit.invalid", "session_token": "explicit-session"},
                          lambda: scheme_connector()(options))


def test_missing_url_and_auth_are_rejected():
    with patch.dict("os.environ", {}, clear=True):
        connector = scheme_connector()
        assert_validation_error(connector, "url")
        assert_validation_error(lambda: connector([("url", "https://example.invalid")]), "authentication")


def test_incomplete_and_ambiguous_auth_are_rejected_without_secrets():
    url = "https://example.invalid"
    cases = [
        ([('url', url), ('script_name', 'script-only')], "script_name and api_key"),
        ([('url', url), ('login', 'user-only')], "login and password"),
        ([('url', url), ('auth_token', 'auth-secret')], "login and password"),
        ([('url', url), ('session_token', '')], "session_token"),
        ([('url', url), ('script_name', 'script'), ('api_key', 'script-secret'),
          ('login', 'user'), ('password', 'human-secret')], "ambiguous authentication"),
        ([('url', url), ('login', 'user'), ('password', 'pw'),
          ('session_token', 'token')], "ambiguous authentication"),
    ]
    with patch.dict("os.environ", {}, clear=True):
        connector = scheme_connector()
        for options, phrase in cases:
            secrets = tuple(value for key, value in options
                            if key in ("api_key", "password", "auth_token", "session_token") and value)
            assert_validation_error(lambda: connector(options), phrase, secrets=secrets)


def test_unknown_and_duplicate_options_are_rejected_without_secrets():
    with patch.dict("os.environ", {}, clear=True):
        connector = scheme_connector()
        assert_validation_error(lambda: connector([("url", "https://example.invalid"),
                                                   ("unknown", "secret-value")]),
                                "option", secrets=("secret-value",))
        assert_validation_error(lambda: connector([("url", "https://example.invalid"),
                                                   ("password", "secret-value"),
                                                   ("password", "other")]),
                                "duplicate", secrets=("secret-value", "other"))


def test_transport_is_configured_before_first_request_for_every_auth_mode():
    modes = [
        [("script_name", "script"), ("api_key", "script-secret")],
        [("login", "human"), ("password", "human-secret")],
        [("login", "human"), ("password", "human-secret"), ("auth_token", "2fa-secret")],
        [("session_token", "session-secret")],
    ]
    for credentials in modes:
        seen = []

        def observe(client, method):
            assert client.config.timeout_secs == 12
            assert client.config.max_rpc_attempts == 1
            if len(credentials) == 3:
                assert client.config.auth_token == "2fa-secret"
                assert client.config.user_password == "human-secret"
            seen.append(method)

        with patch.dict(os.environ, {}, clear=True), offline_requests(observe):
            client = scheme_connector()([
                ("url", "https://example.invalid"), *credentials,
                ("timeout_secs", 12), ("max_rpc_attempts", 1),
            ])
        assert type(client) is shotgun_api3.Shotgun
        assert seen == (["info", "get_session_token"] if len(credentials) == 3 else ["info"])
        if len(credentials) == 3:
            assert client.config.session_token == "offline-issued-session"
            assert client.config.user_login is client.config.user_password is client.config.auth_token is None


def test_transport_only_preserves_environment_auth_and_client_isolation():
    environment = {"SHOTGUN_URL": "https://example.invalid", "SHOTGUN_LOGIN": "human",
                   "SHOTGUN_PASSWORD": "human-secret", "SHOTGUN_AUTH_TOKEN": "2fa-secret"}
    original_timeout = socket.getdefaulttimeout()
    with patch.dict(os.environ, environment, clear=True), offline_requests(), \
            patch.object(socket, "setdefaulttimeout", side_effect=AssertionError("global timeout forbidden")):
        configured = scheme_connector()([("timeout_secs", 12), ("max_rpc_attempts", 1)])
        default = scheme_connector()()
        fractional = scheme_connector()([("timeout_secs", 0.25)])
        assert configured.config.timeout_secs == 12
        assert configured.config.max_rpc_attempts == 1
        assert default.config.timeout_secs is None
        assert default.config.max_rpc_attempts == 3
        assert fractional.config.timeout_secs == 0.25
        assert fractional.config.max_rpc_attempts == 3
        assert configured.config is not default.config
        assert configured.config.session_token == "offline-issued-session"
        assert socket.getdefaulttimeout() == original_timeout


def test_transport_validation_is_value_free_and_precedes_construction():
    environment = {"SHOTGUN_URL": "https://example.invalid", "SHOTGUN_SCRIPT_NAME": "script",
                   "SHOTGUN_SCRIPT_API_KEY": "script-secret"}
    cases = [("timeout_secs", value) for value in
             (True, False, 0, -1, float("inf"), float("-inf"), float("nan"), "timeout-secret", 1j)]
    cases += [("max_rpc_attempts", value) for value in
              (True, False, 0, -1, 1.0, 1.5, float("inf"), "retry-secret")]
    with patch.dict(os.environ, environment, clear=True), \
            patch.object(shotgun_api3.Shotgun, "__init__", side_effect=AssertionError("must validate first")) as constructor:
        connector = scheme_connector()
        for key, value in cases:
            assert_validation_error(lambda: connector([(key, value)]), key,
                                    secrets=("script-secret", "timeout-secret", "retry-secret"))
        for key in ("timeout_secs", "max_rpc_attempts"):
            assert_validation_error(lambda: connector([(key, 12), (key, "duplicate-secret")]),
                                    "duplicate", secrets=("duplicate-secret",))
        constructor.assert_not_called()


def test_symbol_transport_options_demo_and_normalized_duplicate():
    environment = {"SHOTGUN_URL": "https://example.invalid", "SHOTGUN_SCRIPT_NAME": "script",
                   "SHOTGUN_SCRIPT_API_KEY": "script-secret"}
    with patch.dict(os.environ, environment, clear=True), tempfile.TemporaryDirectory() as directory:
        previous = os.getcwd()
        try:
            os.chdir(directory)
            session = ocotillo.Session()
            with offline_requests():
                session.run('''
                    (import (scheme base) (ocotillo shotgun))
                    (define result (Shotgun '((timeout_secs . 12) (max_rpc_attempts . 1))))
                    ''')
            assert session.env["result"].config.timeout_secs == 12
            assert_validation_error(lambda: session.run('''
                (Shotgun '((timeout_secs . 12) ("timeout_secs" . "duplicate-secret")))
                '''), "duplicate", secrets=("duplicate-secret",))
        finally:
            os.chdir(previous)


if __name__ == "__main__":
    tests = [value for name, value in globals().copy().items()
             if name.startswith("test_") and callable(value)]
    for test in tests:
        test()
    print(f"all {len(tests)} connection tests passed")
