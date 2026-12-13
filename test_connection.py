"""Offline tests for Scheme's environment-based ShotGrid connector."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import ocotillo
import shotgun_api3


def scheme_connector(directory=None):
    def connect(options=None):
        session = ocotillo.Session()
        if options is None:
            expression = "(Shotgun)"
        else:
            entries = " ".join(
                f"({json.dumps(key)} . {json.dumps(value)})" for key, value in options
            )
            expression = f"(Shotgun '({entries}))"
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


def check_constructor(expected, call):
    with patch.object(shotgun_api3.Shotgun, "__init__", autospec=True, return_value=None) as initialize:
        client = call()
    assert isinstance(client, shotgun_api3.Shotgun)
    initialize.assert_called_once_with(client, **expected)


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
        (import (scheme base) (scheme python) (ocotillo shotgun))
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


if __name__ == "__main__":
    test_find_passes_empty_filters_to_shotgun_client()
    test_dotenv_script_auth_without_overriding_process_environment()
    test_environment_script_auth()
    test_environment_human_auth()
    test_environment_session_token_auth()
    test_explicit_options_override_environment_and_select_auth_mode()
    test_explicit_script_auth_uses_environment_url()
    test_explicit_session_token_and_url_override()
    test_missing_url_and_auth_are_rejected()
    test_incomplete_and_ambiguous_auth_are_rejected_without_secrets()
    test_unknown_and_duplicate_options_are_rejected_without_secrets()
    print("all connection tests passed")
