# Schema discovery

Each discovery procedure makes one SDK call and accepts an optional Project
ID or entity as the final argument. Supply a Project to see its visibility settings.
Omitting it requests the global schema.

| Call | Result |
| --- | --- |
| `(sg:schema-entities sg)` | Association list keyed by entity type symbols. Each entry contains properties such as `name` and `visible` |
| `(sg:schema-fields sg 'Task)` | Scheme list of callable field objects |
| `(sg:schema-field sg 'Task 'sg_status_list)` | One callable field, or `#f` if the SDK returns no matching key |
| `(sg:schema sg)` | A callable snapshot of the fields for every entity type |

For example, read the configured Task statuses and pair each label with
its code. This procedure takes a client and a Project ID or entity.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (task-status-options sg project)
  (define status (sg:schema-field sg 'Task 'sg_status_list project))
  (define labels (status 'display_values '()))
  (map (lambda (code)
         (let ((entry (assoc code labels)))
           (cons (if entry (cdr entry) code) code)))
       (status 'valid_values)))
```

For multiple entity types, load the whole schema once. All lookups after
`sg:schema` in this example are local.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))
(define schema (sg:schema sg))
(define task-fields (schema 'Task))
(define status (task-fields 'sg_status_list))

(sg:field? status)                         ; #t
(sg:field-name status)                     ; sg_status_list
(sg:field-entity-type status)              ; Task
(sg:field-site status)                     ; Client server name
(status 'name)                             ; Display label
(status 'data_type)                        ; status_list
(status 'description "")                   ; Default for a missing property
(status 'editable)                         ; Can the record's value be edited?
(sg:field-property-editable? status 'name)  ; Can the field be renamed?
```

Field lookups accept symbol or string keys. Top-level attributes and
type-specific properties share this interface. The values of `data_type`
and `entity_type` are symbols. `valid_values` is a list and `display_values`
is an association list from codes to labels. A fallback applies only to
an absent property. A present `#f` or Python `None` keeps its value.
`field-property-editable?` returns `#f` when the SDK supplied no editability
metadata. SDK errors propagate to the caller.

## Schema editing

These procedures change the site schema when called. Loading the following
definitions makes no requests.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (create-notes! sg)
  (sg:create-field! sg 'Task 'text "Department Notes"
    '((description . "Internal department feedback"))))

(define (rename-notes! sg notes)
  (sg:update-field! sg notes '((name . "Department Feedback"))))

(define (hide-notes! sg notes project)
  (sg:update-field! sg notes '((visible . #f)) project))

(define (delete-notes! sg notes)
  (sg:delete-field! sg notes))
```

`create-field!` accepts an optional properties association list. It returns
a partial field with the actual internal name assigned by ShotGrid, site,
entity type, data type and original display name. You can pass it directly
to `update-field!` or `delete-field!`. To load current metadata, call
`(sg:schema-field sg (sg:field-entity-type notes) (sg:field-name notes))`.
Updates and deletes return the SDK boolean and leave existing snapshots intact.

**Only visibility is project-specific.** Changing `visible` requires a boolean
and an explicit Project ID or entity, even for a field discovered in that Project.
Other properties change globally even when a Project is supplied.
Deleting a field affects the entire entity type. Known cross-site fields
and projects are rejected before sending.
