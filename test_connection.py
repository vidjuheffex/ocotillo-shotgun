"""Offline tests for Scheme's environment-based ShotGrid connector."""

import datetime
import json
import os
import tempfile
import socket
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, call, patch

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
        raise AssertionError("invalid ShotGrid input should be rejected")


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
            return [{"type": "Project", "id": 42, "name": "Example"}]

    client = RecordingShotgun()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.bootstrap()
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define result
          (find sg (query 'Project (select 'id 'name))))
        (define valid
          (and (list? result)
               (entity=? (car result) (entity 'Project 42))
               (string=? ((car result) 'name) "Example")))
        """)
    assert client.arguments == ("Project", [], ["id", "name"])
    assert env["valid"] is True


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
    client.find.return_value = []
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
            return []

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
    session.run("(define empty (null? result))")
    assert env["empty"] is True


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
                          (where (in entity shots))
                          (select 'id 'code 'entity))))
        (define shotdicts (list->python-list (map entity->dict shots)))
        (define versiondicts (list->python-list (map entity->dict versions)))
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
    assert env["shotdicts"] == [
        {"type": "Shot", "id": 120, "code": "sh010"},
        {"type": "Shot", "id": 121, "code": "sh020"},
    ]
    assert env["versiondicts"] == [{"type": "Version", "id": 900, "code": "v001"}]


def test_find_reads_links_and_reuses_records_in_filters():
    """Scheme records support linked reads without importing Python helpers."""
    client = Mock()
    client.config.server = "example.invalid"
    date = datetime.date(2026, 12, 16)
    metadata = {"type": "custom", "label": "Blue"}
    task = {
        "type": "Task", "id": 123, "content": "Animation",
        "project": {"type": "Project", "id": 42, "name": "Desert Bloom"},
        "task_assignees": [
            {"type": "HumanUser", "id": 7, "name": "Alex"},
            {"type": "HumanUser", "id": 8, "name": "Sam"},
        ],
        "due_date": None, "start_date": date, "active": False,
        "metadata": metadata, "tags": [],
    }
    client.find.side_effect = [[task], []]
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define tasks (find sg (query 'Task (select 'content 'project))))
        (define task (car tasks))
        (define project (task 'project))
        (define people (task "task_assignees"))
        (define valid
          (and (list? tasks) (entity? task)
               (eq? 'Task (entity-type task)) (= 123 (entity-id task))
               (string=? "Desert Bloom" (project 'name))
               (string=? "Desert Bloom" (entity-display-name project))
               (string=? "Animation" (entity-display-name task))
               (not (entity-display-name (entity-reference task)))
               (equal? '("Alex" "Sam") (map entity-display-name people))
               (string=? "example.invalid" (entity-site project))
               (equal? '(7 8) (map entity-id people))
               (null? (task 'tags))
               (entity=? task (entity-reference task))
               (eq? 'missing ((entity-reference task) 'content 'missing))))
        (define absent (task 'unknown "fallback"))
        (define due (task 'due_date "fallback"))
        (define active (task 'active "fallback"))
        (define start (task 'start_date))
        (define metadata (task 'metadata))
        (define exported (entity->dict task))
        (define reference (entity->dict (entity-reference task)))
        (define empty
          (null? (find sg
                   (query 'Task (where (and (= project project)
                                             (in task_assignees people)))
                          (select 'id) (limit 5)))))
        """)
    assert env["valid"] is True and env["empty"] is True
    assert env["absent"] == "fallback"
    assert env["due"] is None and env["active"] is False
    assert env["start"] is date and env["metadata"] is metadata
    assert env["exported"] == task and env["exported"] is not task
    assert env["exported"]["project"] is not task["project"]
    assert env["reference"] == {"type": "Task", "id": 123}
    assert client.find.call_count == 2
    client.find_one.assert_not_called()
    client.find.assert_called_with(
        "Task",
        [{"filter_operator": "all", "filters": [
            ["project", "is", {"type": "Project", "id": 42}],
            ["task_assignees", "in", [
                {"type": "HumanUser", "id": 7},
                {"type": "HumanUser", "id": 8},
            ]],
        ]}],
        ["id"], limit=5,
    )
    task["content"] = "Changed later"
    session.run('(define original (task "content"))')
    assert env["original"] == "Animation"
    assert_validation_error(lambda: session.run("(task 'unknown)"), "missing entity field")
    assert_validation_error(lambda: session.run("(task 123)"), "symbol or string")
    assert_validation_error(lambda: session.run("(task 'id 0 1)"), "at most one default")
    assert_validation_error(
        lambda: session.run("(entity-display-name task 0 1)"), "at most one default"
    )


def test_callable_entities_preserve_shotgrid_field_paths():
    """A dotted key stays flat even when the linked entity was also selected."""
    client = Mock()
    record = {
        "type": "Task", "id": 42,
        "entity": {"type": "Shot", "id": 7, "name": "sh010"},
        "entity.Shot.sg_sequence.Sequence.code": "sq010",
    }
    client.find.return_value = [record]
    env = {"__name__": "__main__", "sg": client}
    ocotillo.Session(env).run("""
        (import (scheme base) (ocotillo python) (ocotillo shotgun))
        (define task
          (car (find sg (query 'Task
                          (where (= project.Project.name "Desert Bloom"))
                          (select 'entity 'entity.Shot.sg_sequence.Sequence.code)))))
        (define shot ((task 'entity) 'name))
        (define sequence (task 'entity.Shot.sg_sequence.Sequence.code))
        (define exported (entity->dict task))
        """)
    assert env["shot"] == "sh010"
    assert env["sequence"] == "sq010"
    assert env["exported"] == record
    client.find.assert_called_once_with(
        "Task", [["project.Project.name", "is", "Desert Bloom"]],
        ["entity", "entity.Shot.sg_sequence.Sequence.code"],
    )


def test_entity_identity_uses_site_and_ignores_selected_fields():
    """Partial reads share identity only within the same site."""
    clients = [Mock() for _ in range(3)]
    for client, site, name in zip(clients, ("a.invalid", "a.invalid", "b.invalid"),
                                  ("name", "code", "name")):
        client.config.server = site
        client.find.return_value = [{"type": "Project", "id": 42, name: "Example"}]
    env = {"__name__": "__main__", "clients": clients}
    ocotillo.Session(env).run("""
        (import (scheme base) (ocotillo shotgun))
        (define (read-project i key)
          (car (find (vector-ref clients i) (query 'Project (select key)))))
        (define a (read-project 0 'name))
        (define valid
          (and (entity=? a (read-project 1 'code))
               (not (entity=? a (read-project 2 'name)))
               (not (entity=? a (entity 'Project 42)))))
        """)
    assert env["valid"] is True


def test_entity_validation_rejects_invalid_identity_and_query_types():
    """Malformed identities cannot cross the SDK boundary."""
    client = Mock()
    env = {"__name__": "__main__", "sg": client}
    session = ocotillo.Session(env)
    session.run("(import (scheme base) (ocotillo shotgun))")
    for value in ("0", "-1", "1.0", "#t"):
        assert_validation_error(
            lambda: session.run(f"(entity 'Task {value})"), "positive exact integer"
        )
    assert_validation_error(
        lambda: session.run("(find sg (query (entity 'Task 1) (select 'id)))"),
        "entity reference cannot be used as entity type",
    )
    client.find.assert_not_called()
    client.find.return_value = [{"type": "Task", "id": 2.0}]
    assert_validation_error(
        lambda: session.run("(find sg (query 'Task (select 'id)))"),
        "positive exact integer",
    )


def test_find_passes_linked_entity_references_as_native_dicts():
    class RecordingShotgun:
        def __init__(self):
            self.arguments = None

        def find(self, *arguments):
            self.arguments = arguments
            return []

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
    session.run("(define empty (null? result))")
    assert env["empty"] is True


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
            return []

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
    session.run("(define empty (null? result))")
    assert env["empty"] is True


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
            '{"results": {"entities": [{"type":"Version","id":9,"name":"Scooby"}]}}'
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

    session.run("""
        (define version (car result))
        (define name (version 'name))
        (define site (entity-site version))
        (define exported (entity->dict version))
        """)
    assert env["site"] == "example.invalid"
    assert env["name"] == "Scooby"
    assert env["exported"] == {"type": "Version", "id": 9, "name": "Scooby"}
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
            return []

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
    session.run("(define empty (null? result))")
    assert env["empty"] is True


def test_find_one_preserves_order_links_and_returns_false_for_no_match():
    """A list query can also retrieve its first match or Scheme #f."""
    client = Mock()
    client.config.server = "example.invalid"
    client.find_one.side_effect = [
        {"type": "Task", "id": 7, "project": {"type": "Project", "id": 42}},
        None,
    ]
    env = {"__name__": "__main__", "sg": client}
    ocotillo.Session(env).run("""
        (import (scheme base) (ocotillo shotgun))
        (define task (find-one sg
          (query 'Task (where (= sg_status_list "ip")) (select 'project)
                 (order (desc 'updated_at)) (limit 20))))
        (define valid (and (= (entity-id task) 7)
                           (= (entity-id (task 'project)) 42)
                           (equal? (entity-site (task 'project)) "example.invalid")))
        (define missing (find-one sg (query 'Task (select 'id))))
        """)
    assert env["valid"] is True
    assert env["missing"] is False
    assert client.method_calls == [
        call.find_one("Task", [["sg_status_list", "is", "ip"]], ["project"],
                      order=[{"field_name": "updated_at", "direction": "desc"}]),
        call.find_one("Task", [], ["id"]),
    ]


def test_writes_convert_links_and_preserve_server_snapshots():
    """Only explicit changes go out, and only returned fields come back."""
    client = Mock()
    client.config.server = "example.invalid"
    client.find_one.return_value = {"type": "Project", "id": 42, "name": "Show"}
    client.create.return_value = {"type": "Task", "id": 7, "content": "Prep"}
    client.update.return_value = {
        "type": "Task", "id": 7, "sg_status_list": "fin",
        "task_assignees": [{"type": "HumanUser", "id": 8, "name": "Ada"}],
    }
    due = datetime.date(2026, 12, 20)
    env = {"__name__": "__main__", "sg": client, "due": due}
    ocotillo.Session(env).run("""
        (import (scheme base) (ocotillo python) (ocotillo shotgun))
        (define project (find-one sg (query 'Project (select 'name))))
        (define task
          (create! sg 'Task
            `((project . ,project) ("content" . ,(string-append "Pr" "ep"))
              (due_date . ,due))))
        (define updated
          (update! sg task
            `((sg_status_list . "fin") (sg_flag . #f) (due_date . ,None)
              (task_assignees . ,(list (entity 'HumanUser 8))))))
        (define valid
          (and (entity=? task updated) (not (eq? task updated))
               (equal? (entity-site task) "example.invalid")
               (equal? (task 'content) "Prep") (not (task 'sg_status_list #f))
               (not (updated 'content #f)) (equal? (updated 'sg_status_list) "fin")
               (equal? ((car (updated 'task_assignees)) 'name) "Ada")
               (equal? (entity-site (car (updated 'task_assignees))) (entity-site task))))
        """)
    assert env["valid"] is True
    assert client.method_calls == [
        call.find_one("Project", [], ["name"]),
        call.create("Task", {"project": {"type": "Project", "id": 42},
                             "content": "Prep", "due_date": due}),
        call.update("Task", 7, {"sg_status_list": "fin", "sg_flag": False,
                                "due_date": None, "task_assignees": [{"type": "HumanUser", "id": 8}]}),
    ]


def test_batch_compiles_mixed_requests_in_one_sdk_call():
    """Run the SDK's batch translation and result parsing without a network."""
    client = shotgun_api3.Shotgun(
        "https://example.invalid", script_name="test", api_key="fake", connect=False
    )
    project = {"type": "Project", "id": 42, "name": "Show"}
    replies = [
        {"type": "Task", "id": 8},
        {"type": "Task", "id": 7, "sg_status_list": "fin", "project": project},
        False,
    ]
    env = {"__name__": "__main__", "sg": client, "link": project}
    session = ocotillo.Session(env)
    with patch.object(client, "_call_rpc", return_value=replies) as rpc:
        session.run("""
            (import (scheme base) (ocotillo python) (ocotillo shotgun))
            (define task (dict->entity (make-dict "type" "Task" "id" 7 "content" "Prep")))
            (define requests
              (list (create-request 'Task `((project . ,(dict->entity link))))
                    (update-request task '((sg_status_list . "fin")))
                    (delete-request (entity 'Note 9))))
            """)
        rpc.assert_not_called()
        session.run("""
            (define results (batch! sg requests))
            (define created (car results))
            (define updated (cadr results))
            (define valid
              (and (list? results) (= (length results) 3)
                   (= (entity-id created) 8) (not (created 'project #f))
                   (equal? (entity-site created) "example.invalid")
                   (= (entity-id updated) 7) (equal? (updated 'sg_status_list) "fin")
                   (equal? (entity-site (updated 'project)) "example.invalid")
                   (not (updated 'content #f)) (equal? (task 'content) "Prep")
                   (not (task 'sg_status_list #f)) (eq? (list-ref results 2) #f)))
            """)
    assert env["valid"] is True
    rpc.assert_called_once_with("batch", [
        {"request_type": "create", "type": "Task", "return_fields": ["id"],
         "fields": [{"field_name": "project", "value": {"type": "Project", "id": 42}}]},
        {"request_type": "update", "type": "Task", "id": 7,
         "fields": [{"field_name": "sg_status_list", "value": "fin"}]},
        {"request_type": "delete", "type": "Note", "id": 9},
    ])


def test_batch_checks_all_requests_before_submitting():
    """An empty batch or a single invalid request must leave the client idle."""
    client, other = Mock(), Mock()
    client.config.server = "a.invalid"
    other.config.server = "b.invalid"
    other.find_one.return_value = {"type": "Task", "id": 7}
    session = ocotillo.Session({"__name__": "__main__", "sg": client, "other": other})
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define foreign (find-one other (query 'Task (select 'id))))
        (define first (create-request "Task" '((content . "Prep"))))
        (define empty (null? (batch! sg '())))
        """)
    assert session.env["empty"] is True
    assert_validation_error(lambda: session.run("(batch! sg first)"), "list of write requests")
    for last, message in [
        ("foreign", "expected a write request"),
        ("(create-request #f '())", "entity type"),
        ("(update-request 7 '())", "expected an entity"),
        ("(update-request (entity 'Task 4) '((id . 3)))", "identity field"),
        ("(delete-request foreign)", "different site"),
        ("(update-request foreign '())", "different site"),
        ("(create-request 'Note (list (cons 'note_links (list foreign))))", "different site"),
    ]:
        assert_validation_error(
            lambda: session.run(f"(batch! sg (list first {last}))"), message
        )
    assert client.method_calls == []


def test_batch_propagates_failures_without_replaying_requests():
    """A failed batch stays a single call even with a generated list of writes."""
    client = Mock()
    client.batch.side_effect = RuntimeError("batch rejected")
    session = ocotillo.Session({"__name__": "__main__", "sg": client})
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define tasks (list (entity 'Task 2) (entity 'Task 1)))
        """)
    assert_validation_error(
        lambda: session.run("(batch! sg (map delete-request tasks))"), "batch rejected"
    )
    assert client.method_calls == [call.batch([
        {"request_type": "delete", "entity_type": "Task", "entity_id": 2},
        {"request_type": "delete", "entity_type": "Task", "entity_id": 1},
    ])]


def test_write_validation_precedes_client_calls():
    """Reject invalid targets, duplicate fields and known site conflicts."""
    client, other = Mock(), Mock()
    client.config.server = "a.invalid"
    other.config.server = "b.invalid"
    other.find_one.return_value = {"type": "Task", "id": 7}
    session = ocotillo.Session({"__name__": "__main__", "sg": client, "other": other})
    session.run("""
        (import (scheme base) (ocotillo shotgun))
        (define foreign (find-one other (query 'Task (select 'id))))
        (define local (entity 'Task 7))
        """)
    for expression, message in [
        ("(create! sg local '())", "entity type"),
        ("(create! sg 'Task #f)", "association list"),
        ("(create! sg 'Task '(content))", "field pair"),
        ("(update! sg local '((id . 9)))", "identity field"),
        ("(update! sg local '((type . \"Asset\")))", "identity field"),
        ("(update! sg local '((content . 1) (\"content\" . 2)))", "duplicate field"),
        ("(update! sg local '((\"\" . 1)))", "field name"),
        ("(update! sg 7 '((content . 1)))", "expected an entity"),
        ("(delete! sg #f)", "expected an entity"),
        ("(revive! sg 'Task)", "expected an entity"),
        ("(update! sg foreign '((content . 1)))", "different site"),
        ("(delete! sg foreign)", "different site"),
        ("(revive! sg foreign)", "different site"),
        ("(create! sg 'Note (list (cons 'entity foreign)))", "different site"),
        ("(update! sg local (list (cons 'note_links (list foreign))))", "different site"),
    ]:
        assert_validation_error(lambda: session.run(expression), message)
    assert client.method_calls == []


def test_failed_update_propagates_without_retry_or_refresh():
    """Application code owns error recovery and explicit refreshes."""
    client = Mock()
    client.update.side_effect = RuntimeError("simulated write failure")
    session = ocotillo.Session({"__name__": "__main__", "sg": client})
    session.run("(import (scheme base) (ocotillo shotgun))")
    assert_validation_error(
        lambda: session.run("""(update! sg (entity 'Task 7) '((content . "Prep")))"""),
        "simulated write failure",
    )
    assert client.method_calls == [call.update("Task", 7, {"content": "Prep"})]


def test_sdk_write_and_explicit_refresh_offline():
    """Exercise the SDK through HTTP serialization with a scripted server."""
    from shotgun_api3.shotgun import ServerCapabilities

    client = shotgun_api3.Shotgun(
        "https://example.invalid", script_name="test", api_key="fake", connect=False
    )
    client._server_caps = ServerCapabilities(
        client.config.server, {"version": [7, 4, 0], "api_max_entities_per_page": 500}
    )
    ref = {"type": "Task", "id": 7}
    replies = iter([
        ("create", ref),
        ("read", {"entities": [dict(ref, sg_status_list="ip")]}),
        ("update", [dict(ref, sg_status_list="fin")]),
        ("read", {"entities": []}),
        ("delete", True),
        ("revive", False),
    ])
    requests = []

    def fake_http(verb, path, body, headers):
        payload = json.loads(body)
        method, result = next(replies)
        assert payload["method_name"] == method
        requests.append(payload["params"][-1])
        return (200, "OK"), {"content-type": "application/json"}, json.dumps({"results": result})

    env = {"__name__": "__main__", "sg": client}
    with patch.object(client, "_make_call", side_effect=fake_http), patch.object(
        client, "_get_connection", side_effect=AssertionError("live transport forbidden")
    ):
        ocotillo.Session(env).run("""
            (import (scheme base) (ocotillo shotgun))
            (define created (create! sg "Task" '((sg_status_list . "ip"))))
            (define in-progress
              (query 'Task (where (= sg_status_list "ip")) (select 'sg_status_list)
                     (order (desc 'id)) (limit 20)))
            (define task (find-one sg in-progress))
            (define updated (update! sg task '((sg_status_list . "fin"))))
            (define refreshed (find sg in-progress))
            (define retired (delete! sg updated))
            (define restored (revive! sg updated))
            (define valid
              (and (entity=? created task) (entity=? task updated)
                   (not (created 'sg_status_list #f))
                   (equal? (task 'sg_status_list) "ip")
                   (equal? (updated 'sg_status_list) "fin")
                   (null? refreshed) retired (eq? restored #f)))
            """)
    assert env["valid"] is True
    create, single, update, refresh, delete, revive = requests
    assert create["fields"] == [{"field_name": "sg_status_list", "value": "ip"}]
    assert single["paging"]["entities_per_page"] == 1
    assert refresh["paging"]["entities_per_page"] == 20
    assert single["filters"] == refresh["filters"]
    assert update == dict(ref, fields=[{"field_name": "sg_status_list", "value": "fin"}])
    assert delete == revive == ref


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
