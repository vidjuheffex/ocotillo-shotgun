# Writing changes

Use `create!`, `update!`, `delete!` and `revive!` for individual records.
To submit related changes together, see [Batch writes](#batch-writes).

## Save changes with `update!`

The following example defines a procedure that marks one Task final and
returns the refreshed list. Loading the definitions makes no requests.
Calling the procedure **changes the specified Task on the connected site**.

```scheme
(import (scheme base) (ocotillo shotgun))

(define in-progress
  (query 'Task
    (where (= sg_status_list "ip"))
    (select 'content 'sg_status_list)
    (order (desc 'updated_at) (desc 'id))
    (limit 20)))

(define (mark-final! sg task)
  (update! sg task '((sg_status_list . "fin")))
  (find sg in-progress))
```

The second call is explicit because a final Task no longer belongs in the
in-progress results. Applications decide when to refresh. If a write succeeds
and the refresh fails, retry the read separately.

| Procedure | Result |
| --- | --- |
| `(create! sg 'Task fields)` | A new entity with the fields the SDK returned, often just type and ID. Pass a final `select` clause to request additional fields |
| `(update! sg task fields)` | A new entity with the SDK's response. The original Task keeps its previous values |
| `(delete! sg task)` | The SDK's boolean indicating whether the record was retired |
| `(revive! sg task)` | The SDK's boolean indicating whether the record was restored |

For an existing record, pass an entity or give its type and ID directly.
For example, `(update! sg 'Task 42 fields)`, `(delete! sg 'Task 42)` and
`(revive! sg 'Task 42)` all target Task 42. The same forms work with
`update-request` and `delete-request` in a batch, omitting the client.
Write only the fields you intend to change, using an association list with
unique symbol or string keys. The keys `id` and `type` belong to the target.

```scheme
(import (scheme base) (ocotillo shotgun))

(define (create-task! sg project title assignees)
  (create! sg 'Task
    `((project . ,project)
      (content . ,title)
      (task_assignees . ,assignees))
    (select 'content 'sg_status_list 'created_at)))
```

Here `project` is an entity and `assignees` is a list of entities. Each link
sends only type and ID. Use an empty list to send an empty collection,
`#f` for a boolean false, and `None` from `(ocotillo python)` for a Python null.
The library rejects a target or link from a known different site before
calling the SDK. For references with an unknown site, the caller is
responsible for choosing the correct client.

## Adding and removing links

For a multi-entity field, pass one or more entities to `add-links` or
`remove-links` to change membership directly on the server. A plain list
replaces all links, and an empty list clears the field.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (start-task! sg task alice bob)
  (sg:update! sg task
    `((task_assignees . ,(sg:add-links alice bob))
      (sg_status_list . "ip"))))

(define (unassign! sg task artist)
  (sg:update! sg task
    `((task_assignees . ,(sg:remove-links artist)))))

(define (replace-team! sg task artists)
  (sg:update! sg task
    `((task_assignees . ,artists))))
```

Each field can occur once per update. Use link changes directly as field
values in `update!` or `update-request`. Creating an entity takes a plain
list of links. The library checks the site of every entity before sending.

Write results can omit fields you previously read. Use `entity=?` to
compare identity and `find-one` to request a particular set of fields again.
SDK exceptions propagate to the caller. The library adds no retries or
automatic refreshes. The SDK retains its configured transport behavior
and its special handling of thumbnail uploads.

If you also need list operations, `(prefix (scheme list) list-)` keeps
`list-find` and `list-delete!` separate from the ShotGrid operations.

## Batch writes

`create-request`, `update-request` and `delete-request` each describe one
write. They take the same arguments as their immediate counterparts except
for the client. This includes the optional `select` on `create-request`
and `add-links` or `remove-links` on `update-request`. Only `batch!`
sends the list to ShotGrid.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (reorganize-tasks! sg project shot task obsolete)
  (define requests
    (list
      (sg:create-request 'Task
        `((project . ,project) (entity . ,shot) (content . "Lighting")))
      (sg:update-request task '((sg_status_list . "fin")))
      (sg:delete-request obsolete)))
  (sg:batch! sg requests))
```

Calling this procedure on a live client creates a Lighting Task, marks
`task` final and retires `obsolete`. Try the [Batch Writes demo](demo.md#local-writes)
to run it against local data.

`batch!` checks every request, including targets and links, before sending
one [SDK transaction](https://developers.shotgridsoftware.com/python-api/reference.html#shotgun_api3.shotgun.Shotgun.batch).
The writes succeed or fail together. Results follow request order. Here the
list contains the new Task, the updated Task and the delete boolean. Each
entity contains only the fields the SDK returned. An empty list returns
`'()` without a client call. SDK errors propagate to the caller.
