# Queries and filters

Use `query` to describe a read and `find` to execute it. The first argument
to `query` names the entity type. Choose the fields to return with `select`.
Omit `where` to include every record of that type.

```scheme
(import (scheme base) (ocotillo shotgun))

(define sg (Shotgun))
(define projects (find sg (query 'Project (select 'id 'name))))
```

The first example imports the library without a prefix. In examples that use
`(prefix (ocotillo shotgun) sg:)`, the same procedures are called
`sg:query`, `sg:find` and `sg:select`.

## Read records with `find` and `find-one`

`(find sg task-query)` returns a list in server order. Each item is a
[callable entity](entities.md). If nothing matches, the list is empty.

`(find-one sg task-query)` returns the first matching entity or `#f`. It uses
the same filters, selected fields and ordering as `find`. The SDK fixes the
result limit at one, so you can reuse a query with any list limit.
Both read procedures accept the boolean flags and presets. Only `find`
supports `page`. Passing a paged query to `find-one` raises an error before the read.

To find the most recently updated Task, order by update time and use
the ID to break ties.

```scheme
(define task-query
  (query 'Task
    (select 'content 'updated_at)
    (order (desc 'updated_at) (desc 'id))))

(define latest (find-one sg task-query))
(and latest (latest 'content))
```

## Filter by fields and links

Inside `where`, the field is a literal name and the value is a Scheme
expression. These operators have their usual Scheme meanings elsewhere.

| Predicate | ShotGrid relation |
| --- | --- |
| `=`, `!=` | `is`, `is_not` |
| `contains`, `not-contains` | `contains`, `not_contains` |
| `in`, `not-in` | `in`, `not_in` with a list of values |
| `<`, `>` | `less_than`, `greater_than` |
| `and`, `or` | Match all or any of the nested conditions |

This query finds Versions in Project 42 that are in review or linked to
one of two Shots.

```scheme
(find sg
      (query 'Version                         ; search Version records
             (where (and (= project (entity 'Project 42))
                         (or (= sg_status_list "rev")
                             (in 'entity (list (entity 'Shot 120)
                                               (entity 'Shot 121))))))
             (select 'code 'project 'entity)))
```

Here `'Version` is the entity declaration for the query, while `(entity 'Project 42)` and `(entity 'Shot 120)` are linked-record references used as filter values. Omitting `where` queries all entities of the selected type.

## Reuse a filter

Use `is`, `in`, `all`, `any` or `filter` to construct filters in a
procedure. The result can appear inside a larger `where` expression.

```scheme
(define (approved-status)
  (in 'sg_status_list '("rev" "pnd")))

(query 'Version
       (where (and (approved-status)
                   (!= code "obsolete")
                   (> frame 100)))
       (select 'id 'code))
```

The `in` collection compiles to a Python list. Each entity link becomes
a dictionary containing its type and ID. For any other relation supported
by the field, use `(filter 'field "relation" value)`.

## Compare with Python

The following calls request the same fields on Versions linked to Project 42.

**Scheme**

```scheme
(find sg
      (query 'Version
             (where (= project (entity 'Project 42)))
             (select 'id 'code 'project 'entity)))
```

**Python**

```python
sg.find(
    "Version",
    [["project", "is", {"type": "Project", "id": 42}]],
    ["id", "code", "project", "entity"],
)
```

## Ordering and limits

`filter` accepts any ShotGrid simple-filter relation string. `is` and `in` are conveniences for the common relations. `order` accepts one or more `(asc field)` / `(desc field)` sort specifications, and `limit` accepts a nonnegative exact integer. These clauses can appear alongside `where` and `select` in any order.

**Scheme**

```scheme
(find sg
      (query 'Version
             (where (filter 'code "contains" "Scooby"))
             (select 'id 'code)
             (order (desc 'created_at) (asc 'code))
             (limit 25)))
```

**Python**

```python
sg.find(
    "Version",
    [["code", "contains", "Scooby"]],
    ["id", "code"],
    order=[
        {"field_name": "created_at", "direction": "desc"},
        {"field_name": "code", "direction": "asc"},
    ],
    limit=25,
)
```

`find` calls the supplied client's `find` method with three positional arguments and only the keywords requested by the query. The client must return a list of records containing `type` and `id`.

## Pages, retired records and archived projects

This procedure reads one page of retired Tasks from unarchived projects.
Loading the definition makes no requests.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (retired-tasks sg number)
  (sg:find sg
    (sg:query 'Task
      (sg:select 'content 'project 'updated_at)
      (sg:retired-only #t)
      (sg:include-archived-projects #f)
      (sg:order (sg:desc 'updated_at) (sg:desc 'id))
      (sg:limit 20)
      (sg:page number))))
```

- `page` starts at 1 and requires an explicit positive `limit`. Both must be exact integers. Use a unique tie-breaker like `id` for stable ordering. Records can still move between requests if the data changes. The server may cap page size.
- `retired-only` defaults to `#f`. ShotGrid returns active and retired records in separate queries. A retired entity can be passed to `revive!`.
- `include-archived-projects` defaults to `#t`. Set it to `#f` to exclude records from archived projects.

## Filter presets

Combine `where` with ShotGrid's [filter presets](https://developers.shotgridsoftware.com/python-api/reference.html#additional-filter-presets).
This example retrieves the most recently created Version for each linked entity in a project.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (latest-versions sg project)
  (sg:find sg
    (sg:query 'Version
      (sg:where (= project project))
      (sg:select 'code 'entity 'created_at)
      (sg:preset "LATEST" '((latest_by . "ENTITIES_CREATED_AT"))))))
```

`preset` takes the SDK preset name as a string and an association list of parameters.
Use symbol or string keys. The name supplies `preset_name` automatically.
You can repeat `preset` clauses. The library passes them to ShotGrid in order.
ShotGrid determines which presets and parameters apply to each entity type.

For another side-by-side example, see [Project queries in Python and Scheme](embedding.md#project-queries-in-python-and-scheme).

## Inspect a query offline

Use `compile-filter` to inspect one condition or `compile-query` to inspect
the arguments for a complete request. Both work without a client.

```scheme
(import (scheme base) (scheme write) (prefix (ocotillo shotgun) sg:))

(define active (sg:is 'sg_status_list "ip"))
(write (sg:compile-filter active))
(newline)
(write (sg:compile-query
         (sg:query 'Task (sg:where active) (sg:select 'content))))
(newline)
```

The [offline example](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/example.scm)
shows how to inspect individual entries in the resulting Python dictionary.
