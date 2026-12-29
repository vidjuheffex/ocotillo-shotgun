"""Offline tests for Scheme's environment-based ShotGrid connector."""

import datetime
import io
import json
import os
import tempfile
import socket
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, call, patch

import ocotillo
import shotgun_api3

from ocotillo_shotgun_provider.client import worker_client


def scheme_connector(directory=None):
    def connect(options=None):
        session = ocotillo.Session()
        if options is None:
            expression = "(Shotgun)"
        else:
            entries = []
            for index, (key, value) in enumerate(options):
                session[f"option_{index}"] = value
                entries.append(f"(cons {json.dumps(key)} option_{index})")
            expression = f"(Shotgun (list {' '.join(entries)}))"
        previous_directory = os.getcwd()
        try:
            if directory is None:
                with tempfile.TemporaryDirectory() as isolated_directory:
                    os.chdir(isolated_directory)
                    session.eval(f"""
                        (import (scheme base) (shotgun))
                        (define result {expression})
                        """)
            else:
                os.chdir(directory)
                session.eval(f"""
                    (import (scheme base) (shotgun))
                    (define result {expression})
                    """)
        finally:
            os.chdir(previous_directory)
        return session["result"]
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
        requests.assert_not_called()
        assert worker_client(client) is client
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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define result
          (find sg (query 'Project (select 'id 'name))))
        (define valid
          (and (list? result)
               (entity=? (car result) (entity 'Project 42))
               (string=? ((car result) 'name) "Example")))
        """)
    assert client.arguments == ("Project", [], ["id", "name"])
    assert session["valid"] is True


def test_find_rejects_empty_computed_predicate_before_calling_client():
    """An empty computed predicate must never become an unfiltered read."""
    client = Mock()
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define predicate '())
        """)
    assert_validation_error(
        lambda: session.eval("(find sg (query 'Task (where predicate) (select 'id)))"),
        "where requires a nonempty predicate",
    )
    client.find.assert_not_called()


def test_find_preserves_empty_membership_collection():
    """An empty collection inside a condition still supplies a predicate."""
    client = Mock()
    client.find.return_value = []
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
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
    session.eval("(define empty (null? result))")
    assert session["empty"] is True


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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (ocotillo python) (shotgun))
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
    assert session["shotdicts"] == [
        {"type": "Shot", "id": 120, "code": "sh010"},
        {"type": "Shot", "id": 121, "code": "sh020"},
    ]
    assert session["versiondicts"] == [{"type": "Version", "id": 900, "code": "v001"}]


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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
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
    assert session["valid"] is True and session["empty"] is True
    assert session["absent"] == "fallback"
    assert session["due"] is None and session["active"] is False
    assert session["start"] is date and session["metadata"] is metadata
    assert session["exported"] == task and session["exported"] is not task
    assert session["exported"]["project"] is not task["project"]
    assert session["reference"] == {"type": "Task", "id": 123}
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
    session.eval('(define original (task "content"))')
    assert session["original"] == "Animation"
    assert_validation_error(lambda: session.eval("(task 'unknown)"), "missing entity field")
    assert_validation_error(lambda: session.eval("(task 123)"), "symbol or string")
    assert_validation_error(lambda: session.eval("(task 'id 0 1)"), "at most one default")
    assert_validation_error(
        lambda: session.eval("(entity-display-name task 0 1)"), "at most one default"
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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (ocotillo python) (shotgun))
        (define task
          (car (find sg (query 'Task
                          (where (= project.Project.name "Desert Bloom"))
                          (select 'entity 'entity.Shot.sg_sequence.Sequence.code)))))
        (define shot ((task 'entity) 'name))
        (define sequence (task 'entity.Shot.sg_sequence.Sequence.code))
        (define exported (entity->dict task))
        """)
    assert session["shot"] == "sh010"
    assert session["sequence"] == "sq010"
    assert session["exported"] == record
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
    session = ocotillo.Session()
    session["clients"] = clients
    session.eval("""
        (import (scheme base) (shotgun))
        (define (read-project i key)
          (car (find (vector-ref clients i) (query 'Project (select key)))))
        (define a (read-project 0 'name))
        (define valid
          (and (entity=? a (read-project 1 'code))
               (not (entity=? a (read-project 2 'name)))
               (not (entity=? a (entity 'Project 42)))))
        """)
    assert session["valid"] is True


def test_entity_validation_rejects_invalid_identity_and_query_types():
    """Malformed identities cannot cross the SDK boundary."""
    client = Mock()
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("(import (scheme base) (shotgun))")
    for value in ("0", "-1", "1.0", "#t"):
        assert_validation_error(
            lambda: session.eval(f"(entity 'Task {value})"), "positive exact integer"
        )
    assert_validation_error(
        lambda: session.eval("(find sg (query (entity 'Task 1) (select 'id)))"),
        "entity reference cannot be used as entity type",
    )
    client.find.assert_not_called()
    client.find.return_value = [{"type": "Task", "id": 2.0}]
    assert_validation_error(
        lambda: session.eval("(find sg (query 'Task (select 'id)))"),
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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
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
    session.eval("(define empty (null? result))")
    assert session["empty"] is True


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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval('''
        (import (scheme base) (shotgun))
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
    session.eval("(define empty (null? result))")
    assert session["empty"] is True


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

    session = ocotillo.Session()
    session["sg"] = client
    with patch.object(client, "_make_call", side_effect=fake_http) as http:
        session.eval('''
            (import (scheme base) (shotgun))
            (define result
              (find sg
                    (query 'Version
                           (where (filter 'name "contains" "Scooby"))
                           (select 'id 'name)
                           (order (desc 'created_at) (asc 'name))
                           (limit 25))))
            ''')

    session.eval("""
        (define version (car result))
        (define name (version 'name))
        (define site (entity-site version))
        (define exported (entity->dict version))
        """)
    assert session["site"] == "example.invalid"
    assert session["name"] == "Scooby"
    assert session["exported"] == {"type": "Version", "id": 9, "name": "Scooby"}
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
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define result
          (find sg (query 'Project (select 'id 'name))))
        """)
    assert client.arguments == ("Project", [], ["id", "name"])
    session.eval("(define empty (null? result))")
    assert session["empty"] is True


def test_find_one_preserves_order_links_and_returns_false_for_no_match():
    """A list query can also retrieve its first match or Scheme #f."""
    client = Mock()
    client.config.server = "example.invalid"
    client.find_one.side_effect = [
        {"type": "Task", "id": 7, "project": {"type": "Project", "id": 42}},
        None,
    ]
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define task (find-one sg
          (query 'Task (where (= sg_status_list "ip")) (select 'project)
                 (order (desc 'updated_at)) (limit 20))))
        (define valid (and (= (entity-id task) 7)
                           (= (entity-id (task 'project)) 42)
                           (equal? (entity-site (task 'project)) "example.invalid")))
        (define missing (find-one sg (query 'Task (select 'id))))
        """)
    assert session["valid"] is True
    assert session["missing"] is False
    assert client.method_calls == [
        call.find_one("Task", [["sg_status_list", "is", "ip"]], ["project"],
                      order=[{"field_name": "updated_at", "direction": "desc"}]),
        call.find_one("Task", [], ["id"]),
    ]


def test_typed_ids_for_writes_and_batch_requests():
    """Use explicit type and ID without fetching the target or changing the payload."""
    client = Mock()
    task = {"type": "Task", "id": 7, "content": "Review"}
    client.update.return_value = task
    client.batch.return_value = [task, True]
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (prefix (shotgun) sg:))
        (define changes '((content . "Review")))
        (sg:update! sg 'Task 7 changes)
        (sg:delete! sg "Note" 8)
        (sg:revive! sg 'Note 8)
        (sg:batch! sg (list (sg:update-request "Task" 7 changes)
                            (sg:delete-request 'Note 8)))
        """)
    assert client.method_calls == [
        call.update("Task", 7, {"content": "Review"}),
        call.delete("Note", 8), call.revive("Note", 8),
        call.batch([
            {"request_type": "update", "entity_type": "Task", "entity_id": 7,
             "data": {"content": "Review"}},
            {"request_type": "delete", "entity_type": "Note", "entity_id": 8},
        ]),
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
    session = ocotillo.Session()
    session["sg"] = client
    session["due"] = due
    session.eval("""
        (import (scheme base) (ocotillo python) (shotgun))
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
    assert session["valid"] is True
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
    session = ocotillo.Session()
    session["sg"] = client
    session["link"] = project
    with patch.object(client, "_call_rpc", return_value=replies) as rpc:
        session.eval("""
            (import (scheme base) (ocotillo python) (shotgun))
            (define task (dict->entity (make-dict "type" "Task" "id" 7 "content" "Prep")))
            (define requests
              (list (create-request 'Task `((project . ,(dict->entity link))))
                    (update-request task '((sg_status_list . "fin")))
                    (delete-request (entity 'Note 9))))
            """)
        rpc.assert_not_called()
        session.eval("""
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
    assert session["valid"] is True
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
    session = ocotillo.Session()
    session["sg"] = client
    session["other"] = other
    session.eval("""
        (import (scheme base) (shotgun))
        (define foreign (find-one other (query 'Task (select 'id))))
        (define first (create-request "Task" '((content . "Prep"))))
        (define empty (null? (batch! sg '())))
        """)
    assert session["empty"] is True
    assert_validation_error(lambda: session.eval("(batch! sg first)"), "list of write requests")
    for last, message in [
        ("foreign", "expected a write request"),
        ("(create-request #f '())", "entity type"),
        ("(update-request 7 '())", "expected an entity"),
        ("(update-request (entity 'Task 4) '((id . 3)))", "identity field"),
        ("(delete-request foreign)", "different site"),
        ("(update-request foreign '())", "different site"),
        ("(create-request 'Note (list (cons 'note_links (list foreign))))", "different site"),
        ("(create-request 'Task '() (limit 1))", "select clause"),
        ("(create-request 'Task `((task_assignees . ,(add-links foreign))))", "require an update"),
        ("(update-request (entity 'Task 4) `((links . ,(remove-links foreign))))", "different site"),
    ]:
        assert_validation_error(
            lambda: session.eval(f"(batch! sg (list first {last}))"), message
        )
    assert client.method_calls == []


def test_batch_propagates_failures_without_replaying_requests():
    """A failed batch stays a single call even with a generated list of writes."""
    client = Mock()
    client.batch.side_effect = RuntimeError("batch rejected")
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define tasks (list (entity 'Task 2) (entity 'Task 1)))
        """)
    assert_validation_error(
        lambda: session.eval("(batch! sg (map delete-request tasks))"), "batch rejected"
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
    session = ocotillo.Session()
    session["sg"] = client
    session["other"] = other
    session.eval("""
        (import (scheme base) (shotgun))
        (define foreign (find-one other (query 'Task (select 'id))))
        (define local (entity 'Task 7))
        """)
    for expression, message in [
        ("(create! sg local '())", "entity type"),
        ("(create! sg 'Task #f)", "association list"),
        ("(create! sg 'Task '(content))", "field pair"),
        ("(create! sg 'Task '() (select 'id) (select 'content))", "select clause"),
        ("(create! sg 'Task '() (select 42))", "field name"),
        ("(create! sg 'Task `((links . ,(add-links local))))", "require an update"),
        ("(update! sg local `((links . ,(add-links local foreign))))", "different site"),
        ("(update! sg local `((links . ,(remove-links 7))))", "expected an entity"),
        ("(update! sg local `((links . ,(list (add-links local)))))", "direct update"),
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
        assert_validation_error(lambda: session.eval(expression), message)
    assert client.method_calls == []


def test_failed_update_propagates_without_retry_or_refresh():
    """Application code owns error recovery and explicit refreshes."""
    client = Mock()
    client.update.side_effect = RuntimeError("simulated write failure")
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("(import (scheme base) (shotgun))")
    assert_validation_error(
        lambda: session.eval("""(update! sg (entity 'Task 7) '((content . "Prep")))"""),
        "simulated write failure",
    )
    assert client.method_calls == [call.update("Task", 7, {"content": "Prep"})]


@contextmanager
def scripted_sdk(responses):
    """Capture serialized RPC parameters while returning ordered offline responses."""
    from shotgun_api3.shotgun import ServerCapabilities

    client = shotgun_api3.Shotgun(
        "https://example.invalid", script_name="test", api_key="fake", connect=False
    )
    client._server_caps = ServerCapabilities(
        client.config.server, {"version": [7, 4, 0], "api_max_entities_per_page": 500}
    )
    replies = iter(responses)
    requests = []

    def fake_http(verb, path, body, headers):
        payload = json.loads(body)
        method, result = next(replies)
        assert payload["method_name"] == method
        requests.append(payload["params"][-1])
        return (200, "OK"), {"content-type": "application/json"}, json.dumps({"results": result})

    with patch.object(client, "_make_call", side_effect=fake_http), patch.object(
        client, "_get_connection", side_effect=AssertionError("live transport forbidden")
    ):
        yield client, requests
    assert next(replies, None) is None, "missing SDK request"


def test_sdk_write_and_explicit_refresh_offline():
    """Exercise the SDK through HTTP serialization with a scripted server."""
    ref = {"type": "Task", "id": 7}
    replies = [
        ("create", ref),
        ("read", {"entities": [dict(ref, sg_status_list="ip")]}),
        ("update", [dict(ref, sg_status_list="fin")]),
        ("read", {"entities": []}),
        ("delete", True),
        ("revive", False),
    ]
    with scripted_sdk(replies) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (shotgun))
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
    assert session["valid"] is True
    create, single, update, refresh, delete, revive = requests
    assert create["fields"] == [{"field_name": "sg_status_list", "value": "ip"}]
    assert single["paging"]["entities_per_page"] == 1
    assert refresh["paging"]["entities_per_page"] == 20
    assert single["filters"] == refresh["filters"]
    assert update == dict(ref, fields=[{"field_name": "sg_status_list", "value": "fin"}])
    assert delete == revive == ref


def test_read_options_forward_only_supplied_keywords():
    """A false flag is different from an omitted flag for both read methods."""
    client = Mock()
    client.find.return_value = []
    client.find_one.return_value = None
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define (versions archived?)
          (query 'Version (select 'code) (limit 0)
                 (retired-only #f) (include-archived-projects archived?)
                 (preset "LATEST" '((latest_by . "ENTITIES_CREATED_AT")))))
        (find sg (versions #t))
        (find-one sg (versions #f))
        (find sg (query 'Task (page 3) (select 'id) (limit 10)))
        """)
    presets = [{"preset_name": "LATEST", "latest_by": "ENTITIES_CREATED_AT"}]
    assert client.method_calls == [
        call.find("Version", [], ["code"], limit=0, retired_only=False,
                  include_archived_projects=True, additional_filter_presets=presets),
        call.find_one("Version", [], ["code"], retired_only=False,
                      include_archived_projects=False, additional_filter_presets=presets),
        call.find("Task", [], ["id"], page=3, limit=10),
    ]


def test_invalid_read_options_make_no_requests():
    """Reject ambiguous or malformed clauses before the SDK can issue a read."""
    client = Mock()
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("(import (scheme base) (shotgun))")
    for clauses, message in [
        ("(page 1)", "positive limit"),
        ("(limit 0) (page 2)", "positive limit"),
        ("(limit 1.0) (page 2)", "exact integer"),
        ("(limit 20) (page 0)", "positive exact integer"),
        ("(limit 20) (page 1.0)", "positive exact integer"),
        ("(limit 20) (page 1) (page 2)", "duplicate"),
        ("(retired-only #f) (retired-only #t)", "duplicate"),
        ("(include-archived-projects #f) (include-archived-projects #f)", "duplicate"),
        ("(retired-only 0)", "boolean"),
        ("(include-archived-projects 'yes)", "boolean"),
        ('''(preset "" '())''', "preset"),
        ('''(preset "LATEST" #f)''', "association list"),
        ('''(preset "LATEST" '(latest_by))''', "parameter"),
        ('''(preset "LATEST" '((preset_name . "other")))''', "reserved"),
        ('''(preset "LATEST" '((key . 1) ("key" . 2)))''', "duplicate"),
    ]:
        expression = f"(find sg (query 'Task (select 'id) {clauses}))"
        assert_validation_error(lambda: session.eval(expression), message)
    assert_validation_error(
        lambda: session.eval("(find-one sg (query 'Task (select 'id) (page 2) (limit 10)))"),
        "find-one: page",
    )
    assert client.method_calls == []


def test_sdk_paged_read_with_presets():
    """A paged read requests only the selected page, including for an empty result."""
    with scripted_sdk([("read", {"entities": []})]) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (prefix (shotgun) sg:))
            (define versions
              (sg:query 'Version (sg:select 'code)
                (sg:where (= project (sg:entity 'Project 42)))
                (sg:order (sg:desc 'id)) (sg:limit 20) (sg:page 2)
                (sg:retired-only #t) (sg:include-archived-projects #f)
                (sg:preset "LATEST" '((latest_by . "ENTITIES_CREATED_AT")))))
            (define empty (null? (sg:find sg versions)))
            """)
    assert session["empty"] is True
    request, = requests
    assert request["paging"] == {"current_page": 2, "entities_per_page": 20}
    assert request["return_only"] == "retired"
    assert request["include_archived_projects"] is False
    assert request["sorts"] == [{"field_name": "id", "direction": "desc"}]
    assert request["filters"]["conditions"][0]["values"] == [{"type": "Project", "id": 42}]
    assert request["additional_filter_presets"] == [
        {"preset_name": "LATEST", "latest_by": "ENTITIES_CREATED_AT"}
    ]


def test_sdk_text_search_with_reusable_clauses():
    """Keep filters scoped to each type and return callable matches in SDK order."""
    matches = [
        {"type": "Task", "id": 12, "name": "FX", "project_id": 42,
         "links": ["Shot", "bunny_010"], "status": "ip", "image": None},
        {"type": "Asset", "id": 3, "name": "Bunny", "project_id": 43,
         "links": ["", ""], "status": "fin"},
    ]
    response = {"terms": ["bunny"], "matches": matches}
    with scripted_sdk([("query_display_name_cache", [response])]) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (prefix (shotgun) sg:))
            (define (active kind status)
              (sg:where kind
                (and (= sg_status_list status)
                     (or (contains content "FX") (= entity (sg:entity 'Shot 7))))))
            (define characters (sg:where 'Asset (= sg_asset_type "Character")))
            (define scope (sg:projects 42 (sg:entity 'Project 43)))
            (define clauses (list 'Shot (active 'Task "ip") characters scope (sg:limit 10)))
            (define results (apply sg:text-search sg "bunny" clauses))
            (define task (car results))
            (define valid
              (and (list? results) (sg:entity? task)
                   (equal? (map sg:entity-type results) '(Task Asset))
                   (equal? (map sg:entity-display-name results) '("FX" "Bunny"))
                   (equal? (sg:entity-site task) "example.invalid")
                   (equal? (task 'links) '("Shot" "bunny_010"))
                   (equal? (task 'status) "ip")
                   (eq? (task 'sg_status_list 'missing) 'missing)))
            (define exported (sg:entity->dict task))
            """)
    assert session["valid"] is True
    assert session["exported"] == matches[0]
    assert requests == [{
        "text": "bunny",
        "entity_types": {
            "Shot": {"logical_operator": "and", "conditions": []},
            "Task": {"logical_operator": "and", "conditions": [
                {"logical_operator": "and", "conditions": [
                    {"path": "sg_status_list", "relation": "is", "values": ["ip"]},
                    {"logical_operator": "or", "conditions": [
                        {"path": "content", "relation": "contains", "values": ["FX"]},
                        {"path": "entity", "relation": "is", "values": [{"type": "Shot", "id": 7}]},
                    ]},
                ]},
            ]},
            "Asset": {"logical_operator": "and", "conditions": [
                {"path": "sg_asset_type", "relation": "is", "values": ["Character"]},
            ]},
        },
        "project_ids": [42, 43],
        "max_results": 10,
    }]


def test_sdk_note_thread_and_activity():
    """Request per-type fields and preserve thread and update order without extra reads."""
    author = {"type": "HumanUser", "id": 38, "name": "Jane"}
    thread = [
        {"type": "Note", "id": 123, "subject": "Review", "user": author},
        {"type": "Attachment", "id": 456, "image": "preview.jpg"},
        {"type": "Reply", "id": 9, "content": "Approved"},
    ]
    meta = {"type": "new_entity", "entity_id": 7}
    stream = {
        "entity_type": "Project", "entity_id": 42,
        "earliest_update_id": 50, "latest_update_id": 79,
        "updates": [
            {"id": 79, "update_type": "create", "created_by": author, "read": False,
             "primary_entity": {"type": "Version", "id": 7, "sg_status_list": "rev"},
             "meta": meta},
            {"id": 50, "update_type": "update"},
        ],
    }
    replies = [("note_thread_contents", thread), ("activity_stream", [stream])]
    with scripted_sdk(replies) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (prefix (shotgun) sg:))
            (define thread
              (sg:note-thread sg 123
                (sg:fields 'Note 'subject 'user)
                (sg:fields 'Reply 'content)
                (sg:fields "Attachment" "image")))
            (define stream
              (sg:activity-stream sg 'Project 42
                (sg:fields 'Version 'sg_status_list) (sg:fields 'Shot 'sg_sequence)
                (sg:min-id 50) (sg:max-id 79) (sg:limit 20)))
            (define updates (stream 'updates))
            (define event (car updates))
            (define version (event 'primary_entity))
            (define metadata (event 'meta))
            (define valid
              (and (equal? (map sg:entity-type thread) '(Note Attachment Reply))
                   (equal? ((car thread) 'subject) "Review")
                   (equal? (sg:entity-site (cadr thread)) "example.invalid")
                   (sg:activity-stream? stream) (not (sg:entity? stream))
                   (= (stream 'earliest_update_id) 50) (= (stream 'latest_update_id) 79)
                   (equal? (map (lambda (item) (item 'id)) updates) '(79 50))
                   (sg:activity-update? event) (not (sg:entity? event))
                   (eq? (event 'read #t) #f) (equal? (event "update_type") "create")
                   (eq? ((cadr updates) 'read 'unknown) 'unknown)
                   (sg:entity=? (event 'created_by) ((car thread) 'user))
                   (equal? (version 'sg_status_list) "rev")
                   (equal? (sg:entity-site version) "example.invalid")))
            """)
    assert session["valid"] is True
    assert session["metadata"] == meta
    assert requests == [
        {"note_id": 123, "entity_fields": {
            "Note": ["subject", "user"], "Reply": ["content"], "Attachment": ["image"]}},
        {"type": "Project", "id": 42, "min_id": 50, "max_id": 79, "limit": 20,
         "entity_fields": {"Version": ["sg_status_list"], "Shot": ["sg_sequence"]}},
    ]


def test_thread_and_activity_default_arguments():
    """Direct IDs and records use the same call and preserve SDK defaults."""
    client = Mock()
    client.note_thread_read.return_value = []
    client.activity_stream_read.return_value = {"updates": []}
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (prefix (shotgun) sg:))
        (define thread (sg:note-thread sg 123))
        (define other (sg:note-thread sg (sg:entity 'Note 123)))
        (define stream (sg:activity-stream sg (sg:entity 'Project 42)))
        (define valid (and (null? thread) (null? other) (null? (stream 'updates))))
        """)
    assert session["valid"] is True
    assert_validation_error(lambda: session.eval("(stream 'missing)"), "missing activity stream")
    assert client.method_calls == [
        call.note_thread_read(123), call.note_thread_read(123),
        call.activity_stream_read("Project", 42),
    ]


def test_invalid_targets_and_activity_options_make_no_requests():
    """Reject invalid identities and contradictory option shapes before calling the SDK."""
    client, other = Mock(), Mock()
    client.config.server = "a.invalid"
    other.config.server = "b.invalid"
    other.find_one.return_value = {"type": "Note", "id": 123}
    session = ocotillo.Session()
    session["sg"] = client
    session["other"] = other
    session.eval("""
        (import (scheme base) (shotgun))
        (define foreign (find-one other (query 'Note (select 'id))))
        """)
    for expression, message in [
        ("(note-thread sg foreign)", "different site"),
        ("(activity-stream sg foreign)", "different site"),
        ("(note-thread sg (entity 'Task 123))", "Note"),
        ("(note-thread sg #t)", "positive exact integer"),
        ("(note-thread sg 0)", "positive exact integer"),
        ("(download sg -1)", "positive exact integer"),
        ("(schema sg 42.0)", "positive exact integer"),
        ('''(text-search sg "fox" 'Shot (projects 0))''', "positive exact integer"),
        ("(delete! sg 'Task -1)", "positive exact integer"),
        ("(delete-request 'Task 0)", "positive exact integer"),
        ("(activity-stream sg 42)", "expected an entity"),
        ("(activity-stream sg 'Project 0)", "positive exact integer"),
        ("(note-thread sg 7 (limit 1))", "fields clause"),
        ("(note-thread sg 7 (fields 'Note))", "at least one field"),
        ('''(note-thread sg 7 (fields 'Note ""))''', "nonempty"),
        ('''(note-thread sg 7 (fields 'Note 'user) (fields "Note" 'subject))''', "duplicate"),
        ("(activity-stream sg 'Shot 7 (min-id -1))", "nonnegative"),
        ("(activity-stream sg 'Shot 7 (max-id 1.5))", "nonnegative"),
        ("(activity-stream sg 'Shot 7 (limit 1) (limit 2))", "duplicate"),
        ("(activity-stream sg 'Shot 7 (select 'code))", "unsupported clause"),
    ]:
        assert_validation_error(lambda: session.eval(expression), message)
    assert client.method_calls == []


def test_text_search_defaults_and_empty_matches():
    """Search accepts ordinary type names and passes only supplied SDK options."""
    client = Mock()
    client.text_search.return_value = {"matches": [], "terms": ["fox"]}
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define empty (null? (text-search sg "fox" 'Task "Shot")))
        (define scope (projects (entity 'Project 42)))
        (text-search sg "fox" scope 'Shot)
        (text-search sg "fox" (limit 5) (where "Task" (= sg_status_list "ip")))
        """)
    assert session["empty"] is True
    assert client.method_calls == [
        call.text_search("fox", {"Task": [], "Shot": []}),
        call.text_search("fox", {"Shot": []}, project_ids=[42]),
        call.text_search("fox", {"Task": [["sg_status_list", "is", "ip"]]}, limit=5),
    ]


def test_invalid_text_search_never_broadens_scope():
    """An invalid scope or duplicate type must fail before the client is called."""
    client, other = Mock(), Mock()
    client.config.server = "a.invalid"
    other.config.server = "b.invalid"
    other.find_one.return_value = {"type": "Project", "id": 3}
    session = ocotillo.Session()
    session["sg"] = client
    session["other"] = other
    session.eval("""
        (import (scheme base) (shotgun))
        (define foreign (find-one other (query 'Project (select 'id))))
        (define local (entity 'Project 42))
        (define filtered (where 'Task (= sg_status_list "ip")))
        (define empty-predicate '())
        """)
    for arguments, message in [
        ('''"ab" 'Shot''', "three characters"),
        ('''"fox" (limit 20)''', "at least one entity type"),
        ('''"fox" ""''', "nonempty entity type"),
        ('''"fox" 'Shot "Shot"''', "duplicate entity type"),
        ('''"fox" filtered 'Task''', "duplicate entity type"),
        ('''"fox" filtered filtered''', "duplicate entity type"),
        ('''"fox" (where (= code "fox"))''', "where requires an entity type"),
        ('''"fox" (where 'Task empty-predicate)''', "expected a filter expression"),
        ('''"fox" (where 'Task '())''', "filter expression"),
        ('''"fox" 'Task (projects)''', "at least one Project"),
        ('''"fox" 'Task (projects (entity 'Task 42))''', "Project"),
        ('''"fox" 'Task (projects local foreign)''', "different site"),
        ('''"fox" 'Task (projects local) (projects local)''', "duplicate option"),
        ('''"fox" 'Task (limit -1)''', "nonnegative"),
        ('''"fox" 'Task (limit 2) (limit 3)''', "duplicate option"),
        ('''"fox" 'Task (select 'content)''', "unsupported clause"),
    ]:
        assert_validation_error(lambda: session.eval(f"(text-search sg {arguments})"), message)
    assert_validation_error(
        lambda: session.eval("(find sg (query 'Task filtered (select 'id)))"), "text-search"
    )
    assert client.method_calls == []


def test_sdk_summary_totals_and_nested_groups():
    """Send one summary request and decode each level using the same aliases."""
    result = {
        "summaries": {"id": 5, "due_date": "2027-02-14"},
        "groups": [{
            "group_name": "Desert Bloom",
            "group_value": {"type": "Project", "id": 42, "name": "Desert Bloom"},
            "summaries": {"id": 5, "due_date": "2027-02-14"},
            "groups": [
                {"group_name": "In Progress", "group_value": "ip",
                 "summaries": {"id": 3, "due_date": "2027-02-14"}},
                {"group_name": "Pending", "group_value": "pnd",
                 "summaries": {"id": 2, "due_date": None}},
            ],
        }],
    }
    with scripted_sdk([("summarize", result)]) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (only (ocotillo python) none?) (prefix (shotgun) sg:))
            (define report
              (sg:summarize sg
                (sg:query 'Task
                  (sg:where (= project (sg:entity 'Project 42)))
                  (sg:select (sg:count 'id 'task-count) (sg:latest 'due_date))
                  (sg:group-by 'project (sg:desc 'sg_status_list))
                  (sg:include-archived-projects #f))))
            (define project (car (sg:groups report)))
            (define link (sg:group-value project))
            (define statuses (sg:groups project))
            (define valid
              (and (sg:summary? report) (not (sg:group? report))
                   (not (sg:entity? report)) (procedure? report)
                   (= (report 'task-count) 5) (eq? (report 'id 'missing) 'missing)
                   (equal? (report 'due_date) "2027-02-14")
                   (sg:group? project) (not (sg:summary? project))
                   (equal? (sg:group-name project) "Desert Bloom")
                   (sg:entity? link) (= (sg:entity-id link) 42)
                   (equal? (link 'name) "Desert Bloom")
                   (equal? (sg:entity-site link) "example.invalid")
                   (= (project "task-count") 5)
                   (equal? (map sg:group-value statuses) '("ip" "pnd"))
                   (equal? (map sg:group-name statuses) '("In Progress" "Pending"))
                   (equal? (map (lambda (s) (s 'task-count)) statuses) '(3 2))
                   (none? ((cadr statuses) 'due_date 'missing))
                   (null? (sg:groups (car statuses)))))
            """)
        assert session["valid"] is True
        assert_validation_error(lambda: session.eval("(report 'unknown)"), "missing summary field")
    assert requests == [{
        "type": "Task",
        "filters": {"logical_operator": "and", "conditions": [
            {"path": "project", "relation": "is", "values": [{"type": "Project", "id": 42}]}
        ]},
        "summaries": [{"field": "id", "type": "count"}, {"field": "due_date", "type": "latest"}],
        "grouping": [
            {"field": "project", "type": "exact", "direction": "asc"},
            {"field": "sg_status_list", "type": "exact", "direction": "desc"},
        ],
        "include_archived_projects": False,
    }]


def test_summary_without_grouping_and_aliases_matching_metadata():
    """Keep default calls minimal and leave metadata names available as aliases."""
    client = Mock()
    client.summarize.side_effect = [
        {"summaries": {"id": 0}, "groups": []},
        {"summaries": {"id": 1, "duration": 10}, "groups": [{
            "group_name": "March", "group_value": "2026-03",
            "summaries": {"id": 1, "duration": 10},
        }]},
    ]
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define empty (summarize sg (query 'Task (select (count 'id)))))
        (define report
          (summarize sg (query 'Task
                          (group-by (group 'created_at 'month))
                          (select (count 'id "groups") (sum "duration" 'name)))))
        (define march (car (groups report)))
        (define valid
          (and (= (empty 'id) 0) (null? (groups empty))
               (= (report 'groups) 1) (= (march 'groups) 1)
               (= (march 'name) 10) (equal? (group-name march) "March")))
        """)
    assert session["valid"] is True
    assert client.method_calls == [
        call.summarize("Task", [], [{"field": "id", "type": "count"}]),
        call.summarize("Task", [], [{"field": "id", "type": "count"},
                                    {"field": "duration", "type": "sum"}],
                       grouping=[{"field": "created_at", "type": "month", "direction": "asc"}]),
    ]


def test_invalid_summaries_never_call_the_client():
    """Reject duplicate fields, alias collisions and incompatible query clauses."""
    client = Mock()
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define selection (select (count 'id)))
        """)
    for clauses, message in [
        ("(select)", "requires aggregations"),
        ("(select 'id)", "requires aggregations"),
        ("(select 'id (sum 'duration))", "only aggregations"),
        ("(select (sum 'duration) 'id)", "only aggregations"),
        ("""(select (sum 'duration) (average "duration" 'avg))""", "one aggregation per field"),
        ("""(select (count 'id "duration") (sum 'duration))""", "duplicate result name"),
        ("(select (count 'id 'a 'b))", "at most one alias"),
        ("""(select (count 'id ""))""", "nonempty name"),
        ("selection (group-by)", "at least one field"),
        ("selection (group-by 'project) (group-by 'step)", "duplicate"),
        ("selection (group-by (group 'updated_at 'month 'down))", "asc or desc"),
        ("selection (limit 20) (page 2)", "unsupported query clause"),
        ("selection (order (asc 'id))", "unsupported query clause"),
        ("selection (retired-only #t)", "unsupported query clause"),
        ("""selection (preset "LATEST" '())""", "unsupported query clause"),
    ]:
        expression = f"(summarize sg (query 'Task {clauses}))"
        assert_validation_error(lambda: session.eval(expression), message)
    for finder in ("find", "find-one"):
        expression = f"({finder} sg (query 'Task selection))"
        assert_validation_error(lambda: session.eval(expression), "use summarize")
    assert_validation_error(
        lambda: session.eval("(find sg (query 'Task (select 'id) (group-by 'project)))"),
        "group-by requires aggregations",
    )
    assert client.method_calls == []


def test_project_ids_for_schema_reads_and_field_visibility():
    """Expand numeric Project scopes for every project-aware schema call."""
    client = Mock()
    client.schema_read.return_value = {}
    client.schema_entity_read.return_value = {}
    client.schema_field_read.return_value = {"sg_notes": {}}
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (schema sg 42)
        (schema-entities sg 42)
        (schema-fields sg 'Task 42)
        (define notes (schema-field sg 'Task 'sg_notes 42))
        (update-field! sg notes '((visible . #t)) 42)
        """)
    project = {"type": "Project", "id": 42}
    assert client.method_calls == [
        call.schema_read(project_entity=project),
        call.schema_entity_read(project_entity=project),
        call.schema_field_read("Task", project_entity=project),
        call.schema_field_read("Task", "sg_notes", project_entity=project),
        call.schema_field_update("Task", "sg_notes", {"visible": True}, project_entity=project),
    ]


def test_schema_discovery_and_local_lookups():
    """Read all four projections and inspect nested properties without extra requests."""
    project = {"type": "Project", "id": 42}
    entities = {"Task": {"name": {"value": "Task"}, "visible": {"value": False}}}
    fields = {"sg_status_list": {
        "name": {"value": "Status", "editable": True},
        "data_type": {"value": "status_list", "editable": False},
        "editable": {"value": True, "editable": False},
        "mandatory": {"value": False, "editable": True},
        "properties": {
            "valid_values": {"value": ["ip", "fin"], "editable": True},
            "display_values": {"value": {"ip": "In Progress", "fin": "Final"}, "editable": False},
            "default_value": {"value": None, "editable": True},
        },
    }}
    replies = [
        ("schema_entity_read", entities), ("schema_field_read", fields),
        ("schema_field_read", fields), ("schema_read", {"Task": fields}),
    ]
    with scripted_sdk(replies) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session["record"] = dict(project, name="Show")
        session.eval("""
            (import (scheme base) (only (ocotillo python) none?) (prefix (shotgun) sg:))
            (define project (sg:dict->entity record))
            (define entities (sg:schema-entities sg project))
            (define fields (sg:schema-fields sg 'Task project))
            (define status (sg:schema-field sg "Task" "sg_status_list" project))
            (define schema (sg:schema sg project))
            (define task-fields (schema 'Task))
            (define (valid-field? field)
              (and (sg:field? field) (procedure? field) (not (sg:entity? field))
                   (eq? (sg:field-name field) 'sg_status_list)
                   (eq? (sg:field-entity-type field) 'Task)
                   (equal? (sg:field-site field) "example.invalid")
                   (equal? (field "name") "Status")
                   (eq? (field 'data_type) 'status_list)
                   (field 'editable) (not (field 'mandatory #t))
                   (sg:field-property-editable? field 'name)
                   (sg:field-property-editable? field "valid_values")
                   (not (sg:field-property-editable? field 'editable))
                   (not (sg:field-property-editable? field 'data_type))
                   (eq? (field 'description 'missing) 'missing)
                   (none? (field 'default_value 'missing))
                   (equal? (field 'valid_values) '("ip" "fin"))
                   (equal? (cdr (assoc "ip" (field 'display_values))) "In Progress")))
            (define valid
              (and (equal? entities '((Task (name . "Task") (visible . #f))))
                   (equal? (map sg:field-name fields) '(sg_status_list))
                   (valid-field? (car fields)) (valid-field? status)
                   (valid-field? (task-fields "sg_status_list"))
                   (equal? (((schema "Task") 'sg_status_list) 'valid_values) '("ip" "fin"))))
            """)
        assert session["valid"] is True
        assert_validation_error(lambda: session.eval("(status 'absent)"), "missing property")
    assert requests == [
        {"project": project}, {"type": "Task", "project": project},
        {"type": "Task", "field_name": "sg_status_list", "project": project},
        {"project": project},
    ]


def test_global_schema_and_empty_results():
    """Omitting a project keeps the SDK defaults, including on empty sites."""
    client = Mock()
    client.schema_entity_read.return_value = {}
    client.schema_field_read.return_value = {}
    client.schema_read.return_value = {}
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define valid
          (and (null? (schema-entities sg)) (null? (schema-fields sg "Task"))
               (not (schema-field sg 'Task 'missing)) (procedure? (schema sg))))
        """)
    assert session["valid"] is True
    assert client.method_calls == [
        call.schema_entity_read(), call.schema_field_read("Task"),
        call.schema_field_read("Task", "missing"), call.schema_read(),
    ]


def test_schema_writes_use_generated_field_identity():
    """Use the server-assigned name for edits without refreshing or mutating the field."""
    replies = [
        ("schema_field_create", "sg_review_1"), ("schema_field_update", True),
        ("schema_field_update", True), ("schema_field_delete", False),
    ]
    with scripted_sdk(replies) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (prefix (shotgun) sg:))
            (define field
              (sg:create-field! sg 'Task 'list "Review" '((valid_values . ("A" "B")))))
            (define renamed (sg:update-field! sg field '((name . "Review Stage"))))
            (define hidden (sg:update-field! sg field '((visible . #f)) (sg:entity 'Project 42)))
            (define deleted (sg:delete-field! sg field))
            (define valid
              (and renamed hidden (eq? deleted #f)
                   (sg:field? field) (eq? (sg:field-name field) 'sg_review_1)
                   (eq? (sg:field-entity-type field) 'Task)
                   (equal? (sg:field-site field) "example.invalid")
                   (equal? (field 'name) "Review") (eq? (field 'data_type) 'list)
                   (eq? (field 'default_value 'unknown) 'unknown)))
            """)
    assert session["valid"] is True
    target = {"type": "Task", "field_name": "sg_review_1"}
    assert requests == [
        {"type": "Task", "data_type": "list", "properties": [
            {"property_name": "name", "value": "Review"},
            {"property_name": "valid_values", "value": ["A", "B"]},
        ]},
        dict(target, properties=[{"property_name": "name", "value": "Review Stage"}]),
        dict(target, properties=[{"property_name": "visible", "value": False}],
             project={"type": "Project", "id": 42}),
        target,
    ]


def test_invalid_schema_arguments_make_no_requests():
    """Check project type, explicit visibility scope and site identity before sending."""
    client, other = Mock(), Mock()
    client.config.server = "a.invalid"
    other.config.server = "b.invalid"
    client.schema_field_read.return_value = {"sg_notes": {"name": {"value": "Notes"}}}
    other.schema_field_create.return_value = "sg_notes"
    other.find_one.return_value = {"type": "Project", "id": 42}
    session = ocotillo.Session()
    session["sg"] = client
    session["other"] = other
    session.eval("""
        (import (scheme base) (shotgun))
        (define project (entity 'Project 42))
        (define local (schema-field sg 'Task 'sg_notes project))
        (define foreign (create-field! other "Task" "text" "Notes"))
        (define elsewhere (find-one other (query 'Project (select 'id))))
        """)
    other.schema_field_create.assert_called_once_with("Task", "text", "Notes")
    client.reset_mock()
    for expression, message in [
        ("(schema sg (entity 'Task 42))", "Project"),
        ("(schema-entities sg project project)", "Project"),
        ("(schema-fields sg 'Task elsewhere)", "different site"),
        ('(schema-field sg "Task" "")', "nonempty"),
        ("(update-field! sg local '((visible . #t)))", "explicit Project"),
        ("(update-field! sg local '((visible . 1)) project)", "boolean"),
        ("(update-field! sg local '((visible . #f)) elsewhere)", "different site"),
        ("(update-field! sg local '((name . 1) (name . 2)))", "duplicate"),
        ("(update-field! sg foreign '((visible . #t)) project)", "different site"),
        ("(delete-field! sg foreign)", "different site"),
        ("(delete-field! sg project)", "expected a field"),
        ('''(create-field! sg 'Task 'text "Notes" '((visible . #t)))''', "visibility"),
        ('''(create-field! sg 'Task 'text "Notes" '((name . "Other")))''', "display name"),
    ]:
        assert_validation_error(lambda: session.eval(expression), message)
    assert client.method_calls == []


def test_file_operations_by_id():
    """Resolve numeric attachments and typed upload targets without extra reads."""
    client = Mock()
    client.upload.return_value = 456
    client.upload_thumbnail.return_value = 457
    client.upload_filmstrip_thumbnail.return_value = 458
    client.share_thumbnail.return_value = 457
    client.download_attachment.side_effect = [b"movie", "copy.mov"]
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (upload! sg 'Version 7 "clip.mov" '((field_name . sg_uploaded_movie)))
        (upload-thumbnail! sg "Version" 7 "poster.jpg")
        (upload-filmstrip! sg 'Version 7 "strip.jpg")
        (share-thumbnail! sg (list (entity 'Shot 3)) 'Version 7)
        (attachment-url sg 456)
        (download sg 456)
        (download! sg 456 "copy.mov")
        """)
    attachment = {"type": "Attachment", "id": 456}
    assert client.method_calls == [
        call.upload("Version", 7, "clip.mov", field_name="sg_uploaded_movie"),
        call.upload_thumbnail("Version", 7, "poster.jpg"),
        call.upload_filmstrip_thumbnail("Version", 7, "strip.jpg"),
        call.share_thumbnail([{"type": "Shot", "id": 3}], source_entity={"type": "Version", "id": 7}),
        call.get_attachment_download_url(attachment),
        call.download_attachment(attachment),
        call.download_attachment(attachment, file_path="copy.mov"),
    ]


def test_sdk_uploads_and_thumbnail_sharing():
    """Exercise real SDK file handling and inspect forms immediately before transport."""
    forms = []

    def send_form(url, params):
        data = dict(params)
        for key in ("file", "thumb_image"):
            if key in data:
                with data[key] as stream:
                    data[key] = stream.read()
        forms.append((url.rsplit("/", 1)[1], data))
        return f"1:{100 + len(forms)}"

    with scripted_sdk([]) as (client, _), tempfile.TemporaryDirectory() as directory, \
            patch.object(client, "_send_form", side_effect=send_form):
        path = Path(directory) / "review.jpg"
        path.write_bytes(b"local test data")
        session = ocotillo.Session()
        session["sg"] = client
        session["path"] = str(path)
        session["stamp"] = datetime.datetime(2026, 12, 17, 12, 30)
        session.eval("""
            (import (scheme base) (prefix (shotgun) sg:))
            (define version (sg:entity 'Version 123))
            (define targets (list (sg:entity 'Shot 42) (sg:entity 'Asset 87)))
            (define movie
              (sg:upload! sg version path
                `((field_name . sg_uploaded_movie)
                  ("display_name" . "Animation Review")
                  (tag_list . ("animation" "review"))
                  (created_at . ,stamp))))
            (define poster (sg:upload-thumbnail! sg version path))
            (define strip (sg:upload-filmstrip! sg version path))
            (define shared (sg:share-thumbnail! sg targets version '((filmstrip_thumbnail . #t))))
            (define uploaded (sg:share-thumbnail! sg targets path))
            (define attachments (list movie poster strip shared uploaded))
            (define valid
              (and (equal? (map sg:entity-id targets) '(42 87))
                   (equal? (map sg:entity-id attachments) '(101 102 103 104 106))
                   (equal? (map sg:entity-type attachments)
                           '(Attachment Attachment Attachment Attachment Attachment))
                   (equal? (sg:entity-site movie) "example.invalid")
                   (sg:entity=? poster (sg:entity-reference poster))
                   (eq? (movie 'url 'missing) 'missing)))
            """)
    assert session["valid"] is True
    assert [method for method, _ in forms] == [
        "upload_file", "publish_thumbnail", "publish_thumbnail",
        "share_thumbnail", "publish_thumbnail", "share_thumbnail",
    ]
    upload, poster, strip, shared, uploaded, reused = [data for _, data in forms]
    assert upload["file"] == b"local test data"
    assert (upload["entity_type"], upload["entity_id"]) == ("Version", 123)
    assert upload["field_name"] == "sg_uploaded_movie"
    assert upload["display_name"] == "Animation Review"
    assert upload["tag_list"] == "animation,review"
    assert upload["created_at"] == session["stamp"].isoformat()
    assert poster["thumb_image"] == strip["thumb_image"] == b"local test data"
    assert "filmstrip" not in poster and strip["filmstrip"] is True
    assert shared == {"entities": "Shot_42,Asset_87", "source_entity": "Version_123",
                      "filmstrip_thumbnail": 1}
    assert (uploaded["entity_type"], uploaded["entity_id"]) == ("Shot", 42)
    assert reused["entities"] == "Asset_87" and reused["source_entity"] == "Shot_42"


def test_sdk_attachment_downloads():
    """Preserve queried URLs, return Scheme bytevectors and stream to disk via the SDK."""
    payload = b"\x00\xff\x80\x01"
    url = "https://media.invalid/clip.mov?token=offline"
    version = {"type": "Version", "id": 7,
               "sg_uploaded_movie": {"type": "Attachment", "id": 45, "url": url},
               "sg_file": {"url": url, "name": "clip.mov"}}
    replies = [("read", {"entities": [version]})]
    with scripted_sdk(replies) as (client, _), tempfile.TemporaryDirectory() as directory, \
            patch.object(client, "_build_opener") as opener, \
            patch.object(client, "get_auth_cookie_handler", return_value=None):
        destination = Path(directory) / "copy.mov"
        opener.return_value.open.side_effect = [io.BytesIO(payload), io.BytesIO(payload)]
        session = ocotillo.Session()
        session["sg"] = client
        session["path"] = str(destination)
        session.eval("""
            (import (scheme base) (shotgun))
            (define version (find-one sg (query 'Version (select 'sg_uploaded_movie 'sg_file))))
            (define movie (version 'sg_uploaded_movie))
            (define direct (attachment-url sg movie))
            (define file-url (attachment-url sg (version 'sg_file)))
            (define ref (entity-reference movie))
            (define by-id (attachment-url sg ref))
            (define data (download sg movie))
            (define valid (and (bytevector? data) (equal? data #u8(0 255 128 1))))
            (define saved (download! sg ref path))
            """)
        assert session["valid"] is True
        assert session["direct"] == session["file-url"] == url
        assert session["by-id"] == "https://example.invalid/file_serve/attachment/45"
        assert session["saved"] == str(destination)
        assert destination.read_bytes() == payload
        assert [c.args[0].full_url for c in opener.return_value.open.call_args_list] == [
            url, session["by-id"]
        ]


def test_file_validation_precedes_transfer():
    """Check every target and source before transferring a file or opening a destination."""
    client, other = Mock(), Mock()
    client.config.server = "a.invalid"
    other.config.server = "b.invalid"
    other.find_one.return_value = {"type": "Attachment", "id": 3}
    session = ocotillo.Session()
    session["sg"] = client
    session["other"] = other
    session["path"] = "test.jpg"
    session.eval("""
        (import (scheme base) (shotgun))
        (define foreign (find-one other (query 'Attachment (select 'id))))
        (define version (entity 'Version 7))
        (define movie (entity 'Attachment 1))
        """)
    for expression, message in [
        ("(download sg version)", "Attachment"),
        ("(attachment-url sg foreign)", "different site"),
        ("(download! sg foreign path)", "different site"),
        ('(download! sg movie "")', "path"),
        ("(upload! sg foreign path)", "different site"),
        ("(upload! sg version path '((invalid . 1)))", "unknown"),
        ('''(upload! sg version path '((field_name . a) ("field_name" . b)))''', "duplicate"),
        ('''(upload! sg version path '((tag_list . "a,b")))''', "list of strings"),
        ('''(upload! sg version path '((tag_list . ("a,b"))))''', "commas"),
        ("(upload-thumbnail! sg version path '((field_name . image)))", "unknown"),
        ("(upload-filmstrip! sg version path '() '())", "optional"),
        ("(share-thumbnail! sg '() path)", "nonempty list"),
        ("(share-thumbnail! sg (list version foreign) path)", "different site"),
        ("(share-thumbnail! sg (list version) foreign)", "different site"),
        ("(share-thumbnail! sg (list version) path '((filmstrip_thumbnail . 1)))", "boolean"),
    ]:
        assert_validation_error(lambda: session.eval(expression), message)
    assert client.method_calls == []


def test_file_methods_preserve_defaults_and_propagate_errors():
    """A failed upload is never replayed and sharing can clear an existing thumbnail."""
    client = Mock()
    client.upload.side_effect = RuntimeError("upload failed")
    client.share_thumbnail.return_value = None
    session = ocotillo.Session()
    session["sg"] = client
    session.eval("""
        (import (scheme base) (shotgun))
        (define source (entity 'Shot 1))
        (define cleared (share-thumbnail! sg (list (entity 'Version 2)) source))
        """)
    assert session["cleared"] is False
    assert_validation_error(lambda: session.eval('(upload! sg source "clip.mov")'), "upload failed")
    assert client.method_calls == [
        call.share_thumbnail([{"type": "Version", "id": 2}],
                             source_entity={"type": "Shot", "id": 1}),
        call.upload("Shot", 1, "clip.mov"),
    ]


def test_sdk_create_selection_and_link_changes():
    """Immediate and batch writes send the same fields and per-field modes."""
    ref = {"type": "Task", "id": 7}
    created = dict(ref, content="Prep", sg_status_list="wtg")
    replies = [("create", created), ("update", [ref]), ("batch", [created, ref])]
    with scripted_sdk(replies) as (client, requests):
        session = ocotillo.Session()
        session["sg"] = client
        session.eval("""
            (import (scheme base) (prefix (shotgun) sg:))
            (define alice (sg:entity 'HumanUser 42))
            (define bob (sg:entity 'HumanUser 43))
            (define fields '((content . "Prep")))
            (define selection (sg:select 'content "sg_status_list"))
            (define task (sg:create! sg 'Task fields selection))
            (define changes
              `((task_assignees . ,(sg:add-links alice bob))
                (sg_reviewers . ,(sg:remove-links bob))
                (sg_status_list . "ip")))
            (sg:update! sg task changes)
            (define results
              (sg:batch! sg
                (list (sg:create-request 'Task fields selection)
                      (sg:update-request task changes))))
            (define valid (and (equal? (task 'sg_status_list) "wtg")
                               (equal? ((car results) 'sg_status_list) "wtg")))
            """)
    assert session["valid"] is True
    create, update, batch = requests
    assert create["return_fields"] == ["content", "sg_status_list"]
    alice, bob = ({"type": "HumanUser", "id": i} for i in (42, 43))
    assert update["fields"] == [
        {"field_name": "task_assignees", "value": [alice, bob], "multi_entity_update_mode": "add"},
        {"field_name": "sg_reviewers", "value": [bob], "multi_entity_update_mode": "remove"},
        {"field_name": "sg_status_list", "value": "ip"},
    ]
    assert batch == [dict(create, request_type="create"), dict(update, request_type="update")]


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
            assert seen == []
            assert worker_client(client) is client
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
        assert configured.config.session_token is None
        assert worker_client(configured).config.session_token == "offline-issued-session"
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
                session.eval('''
                    (import (scheme base) (shotgun))
                    (define result (Shotgun '((timeout_secs . 12) (max_rpc_attempts . 1))))
                    ''')
            assert session["result"].config.timeout_secs == 12
            assert_validation_error(lambda: session.eval('''
                (Shotgun '((timeout_secs . 12) ("timeout_secs" . "duplicate-secret")))
                '''), "duplicate", secrets=("duplicate-secret",))
        finally:
            os.chdir(previous)


def test_unused_handle_and_invalid_sites_never_contact_the_server():
    with offline_requests() as requests:
        connect = scheme_connector()
        client = connect([("url", "https://example.invalid"), ("session_token", "offline")])
        assert client.config.server == "example.invalid"
        for url in ("ftp://example.invalid", "https://", "https://example.invalid:99999"):
            assert_validation_error(lambda: connect([("url", url), ("session_token", "offline")]),
                                    secrets=("offline",))
        requests.assert_not_called()


def test_concurrent_first_use_then_main_thread_login():
    import threading

    gate = threading.Barrier(4, timeout=5)
    calls = []

    def observe(client, method):
        calls.append((client, method))

    with offline_requests(observe):
        root = scheme_connector()([
            ("url", "https://example.invalid"), ("login", "artist"),
            ("password", "secret"), ("auth_token", "once"),
        ])
        session = ocotillo.Session()
        session["resolve"] = worker_client
        session["root"] = root
        session["ready"] = gate.wait
        session.eval("""
            (import (scheme base) (srfi 290) (ocotillo executors))
            (define (start i) (async (ready) (resolve root)))
            (call-with-executor (make-bounded-executor 4)
              (lambda (pool)
                (parameterize ((current-executor pool))
                  (await-all (map start '(1 2 3 4))))))
        """)
        peers = {client for client, method in calls if method == "info"}
        assert len(peers) == 4 and root not in peers
        assert len(calls) == 5
        assert [method for _, method in calls].count("get_session_token") == 1
        assert all(client.config.session_token == "offline-issued-session" for client in peers)
        assert worker_client(root) is worker_client(root) is root
        assert calls[5:] == [(root, "info")]


def test_one_time_code_is_not_replayed_after_exchange_failure():
    methods = []

    def fail(client, method):
        methods.append(method)
        if method == "get_session_token":
            raise RuntimeError("code rejected")

    with offline_requests(fail):
        root = scheme_connector()([
            ("url", "https://example.invalid"), ("login", "artist"),
            ("password", "secret"), ("auth_token", "once"),
        ])
        assert_validation_error(lambda: worker_client(root), "code rejected")
        assert_validation_error(lambda: worker_client(root), "fresh two-factor code")
    assert root.config.user_login is root.config.user_password is root.config.auth_token is None
    assert methods == ["info", "get_session_token"]


def test_worker_clients_are_reused_isolated_and_closed_on_their_own_threads():
    import threading

    gate = threading.Barrier(2, timeout=5)
    reads, writes, closed, rpc = [], [], [], []

    def read(client, *args, **kwargs):
        reads.append((threading.current_thread(), client))
        gate.wait()
        return []

    def delete(client, kind, record_id):
        writes.append((threading.current_thread(), client))
        return True

    def close(client):
        closed.append((threading.current_thread(), client))

    with offline_requests(lambda client, method: rpc.append(method)), \
            patch.object(shotgun_api3.Shotgun, "delete", delete), \
            patch.object(shotgun_api3.Shotgun, "find", read), \
            patch.object(shotgun_api3.Shotgun, "_close_connection", close):
        root = scheme_connector()([
            ("url", "https://example.invalid"), ("login", "artist"),
            ("password", "secret"), ("auth_token", "once"),
            ("timeout_secs", 12), ("max_rpc_attempts", 1),
        ])
        session = ocotillo.Session()
        session["sg"] = root
        session.eval("""
            (import (scheme base) (shotgun) (srfi 290) (ocotillo executors))
            (define q (query 'Task (select 'id)))
            (define (submit n) (async (find sg q) (delete! sg 'Task n)))
            (call-with-executor (make-bounded-executor 2)
              (lambda (pool)
                (parameterize ((current-executor pool))
                  (await-all (map submit '(1 2 3 4 5 6))))))
        """)
    assert rpc == ["info", "get_session_token", "info"]
    assert root.config.session_token == "offline-issued-session"
    assert root.config.user_login is root.config.user_password is root.config.auth_token is None
    assert len(reads) == 6 and len(set(reads)) == 2
    assert len(writes) == 6 and set(writes) == set(reads)
    assert len(set(thread for thread, _ in reads)) == 2
    assert len(set(client for _, client in reads)) == 2
    assert len(closed) == 2 and set(closed) == set(reads)
    for _, client in closed:
        assert client is not root
        assert client.config.session_token == "offline-issued-session"
        assert client.config.user_login is client.config.user_password is client.config.auth_token is None
        assert client.config.timeout_secs == 12 and client.config.max_rpc_attempts == 1


def test_worker_identity_and_external_client_ownership():
    with offline_requests():
        first, second = [
            scheme_connector()([("url", "https://example.invalid"), ("session_token", token)])
            for token in ("first", "second")
        ]
        external = shotgun_api3.Shotgun("https://example.invalid", session_token="foreign", connect=False)
        assert worker_client(first) is first
        session = ocotillo.Session()
        session["resolve"] = worker_client
        session["first"], session["second"], session["external"] = first, second, external
        session.eval("""
            (import (scheme base) (srfi 290))
            (define clients (await (async (vector (resolve first) (resolve second)
                                                   (resolve external) (resolve first)))))
        """)
        a, b, c, again = session["clients"]
        assert a is again and a is not first and b is not second
        assert (a.config.session_token, b.config.session_token) == ("first", "second")
        assert c is external


def test_worker_retries_failed_creation_and_closes_partial_client():
    opened, closed = [], []

    def observe(client, method):
        opened.append(client)
        if len(opened) == 1:
            raise RuntimeError("offline failure")

    with offline_requests(observe), patch.object(
            shotgun_api3.Shotgun, "_close_connection", lambda client: closed.append(client)):
        root = scheme_connector()([("url", "https://example.invalid"),
                                   ("script_name", "test"), ("api_key", "dummy")])
        session = ocotillo.Session()
        session["root"], session["resolve"] = root, worker_client
        session.eval("""
            (import (scheme base) (srfi 290) (ocotillo executors))
            (call-with-executor (make-bounded-executor 1)
              (lambda (pool)
                (parameterize ((current-executor pool))
                  (guard (err (else #f)) (await (async (resolve root))))
                  (await (async (resolve root))))))
        """)
    assert len(opened) == 2 and closed == opened


if __name__ == "__main__":
    tests = [value for name, value in globals().copy().items()
             if name.startswith("test_") and callable(value)]
    for test in tests:
        test()
    print(f"all {len(tests)} connection tests passed")
