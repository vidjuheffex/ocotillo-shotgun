# Entities and links

`find` returns a Scheme list of callable entities in SDK order, or `'()` for no matches.

```scheme
(import (scheme base) (ocotillo shotgun))

(define sg (Shotgun))
(define tasks
  (find sg
        (query 'Task
               (where (= project.Project.name "Desert Bloom"))
               (select 'content 'sg_status_list 'project 'entity.Shot.code)
               (limit 20))))

(define (task-row task)
  (map task '(id content sg_status_list)))

(map task-row tasks)
```

An entity takes a symbol or string and an optional default. A missing key raises an error unless you supply a default. An existing key keeps its value, including `#f`, Python `None`, and the empty list.

```scheme
(define (task-summary task)
  (list (task 'content)
        (task "description" "")
        (task 'entity.Shot.code "—")))
```

## Dotted paths and local links

ShotGrid field hopping uses a literal key such as `entity.Shot.code` in `where`, `select`, and result lookups. Selecting that path alone does not load `entity`. When you select `project` itself and the link is populated, `((task 'project) 'name)` calls the linked Project. The second argument to `(task 'project 'name)` is a fallback value. Neither form issues a network request.

## Display names

`(entity-display-name record)` returns the first nonempty
string in `name`, `code`, or, for Tasks, `content`. It reads only loaded fields
and never queries ShotGrid. An unnamed record, an ID-only reference, `#f`
or Python `None` gives `#f` unless you pass a fallback.

```scheme
(define (project-name task)
  (entity-display-name (task 'project #f) "—"))
```

Use `(task 'name #f)` to read just the literal `name` field. For nullable
fields in general, use `none?` from `(ocotillo python)`. Scheme treats
Python `None` as true, so `or` alone will not replace it.

## Record identity

- `(entity 'Project 42)` constructs a callable reference. References and read results both satisfy `entity?`. Use `entity-type` and `entity-id` to get the symbolic type and positive exact integer ID.
- Linked dictionaries with both `"type"` and `"id"` become entities. Lists become Scheme lists. For a populated list of assignees, use `(map entity-id (task 'task_assignees))`.
- `entity=?` compares site, type, and ID regardless of selected fields. `entity-site` returns the client's configured server name (including an explicit port) or `#f` when unknown. Manual references and entities built from dictionaries have unknown sites. Two unknown sites compare equal, and an unknown site differs from a known site.
- `(entity-reference task)` retains the entity's identity and drops its extra fields. It also accepts raw Python records. Use `dict->entity` to import a Python record with its fields intact. The SDK receives only type and ID for links in filters, so use records from the target site.

You can reuse a list of returned entities directly in a second query.

```scheme
(define shots
  (find sg
    (query 'Shot (where (= project (entity 'Project 42))) (select 'id))))

(define versions
  (if (null? shots)
      '()
      (find sg
        (query 'Version (where (in entity shots)) (select 'code 'entity)))))
```

These are separate reads. Pair results by linked entity identity if needed. Passing an entity into a filter includes only its type and ID. For explicit Python export, `(entity->dict task)` creates a dictionary containing all loaded fields, including nested records and lists. It omits site metadata. See [Python embedding](embedding.md) for a complete example.

## Passing an ID or an entity

If you already have a record, pass it directly. If you have its ID, use
the shortest form that identifies the record. Neither form fetches it first.

| Target | With an ID | With an entity |
| --- | --- | --- |
| Note | `(sg:note-thread sg 123)` | `(sg:note-thread sg note)` |
| Attachment | `(sg:download sg 456)` | `(sg:download sg movie)` |
| Project scope | `(sg:schema sg 42)` | `(sg:schema sg project)` |
| Any entity | `(sg:activity-stream sg 'Project 42)` | `(sg:activity-stream sg project)` |

An ID must be a positive exact integer. IDs refer to the client's site.
Passing a loaded record lets the library reject a known site mismatch.
For a link inside a filter, a field value or a mixed list of targets, use
a record or a reference such as `(sg:entity 'Shot 7)`. A number alone
doesn't identify the type of a link.
