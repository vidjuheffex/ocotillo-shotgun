# Summaries and groups

`summarize` asks ShotGrid to calculate totals and grouped results in one
request. This example counts Tasks by Project and status. It prints the
overall count and a breakdown for each Project.

```scheme
(import (scheme base) (scheme write) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))

(define report
  (sg:summarize sg
    (sg:query 'Task
      (sg:select (sg:count 'id 'task-count))
      (sg:include-archived-projects #f)
      (sg:group-by 'project 'sg_status_list))))

(define (show-count label result)
  (display label)
  (display " ")
  (display (result 'task-count))
  (newline))

(define (show-status status)
  (display "  ")
  (show-count (sg:group-name status) status))

(define (show-project project)
  (show-count (sg:group-name project) project)
  (for-each show-status (sg:groups project)))

(show-count "Total" report)
(for-each show-project (sg:groups report))
```

Each aggregation takes a source field and an optional alias. For example,
`(sg:count 'id 'task-count)` exposes the count as `(report 'task-count)`.
Without the alias, read it as `(report 'id)`. You can select several
aggregations. ShotGrid allows one per source field, and each result name
must be unique. Aliases apply to totals and all subgroups.

| Aggregations | Procedures |
| --- | --- |
| Counts and numbers | `record-count`, `count`, `sum`, `average`, `minimum`, `maximum` |
| Dates | `earliest`, `latest` |
| Percentages and statuses | `percentage`, `status-percentage`, `status-list` |
| Checkboxes | `checked`, `unchecked` |

The [SDK summary reference](https://developers.shotgridsoftware.com/python-api/reference.html#shotgun_api3.shotgun.Shotgun.summarize)
describes field-specific operations and grouping types. Use `where` and
`include-archived-projects` as for ordinary reads. Summary queries reject
`order`, `limit`, `page`, `retired-only` and `preset`. Use `find` or
`find-one` for queries that select ordinary fields.

## Grouping levels

Omit `group-by` for totals alone. Each argument adds a level, outermost
first. A bare field groups by exact value in ascending order. Use `asc`
or `desc` for exact grouping with an explicit direction, or `group` for a
specific SDK grouping type. For example, this definition groups by project
and then creation month, newest month first.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define (monthly-tasks sg projects)
  (sg:summarize sg
    (sg:query 'Task
      (sg:where (sg:in 'project projects))
      (sg:select (sg:count 'id 'task-count) (sg:latest 'due_date))
      (sg:group-by 'project (sg:group 'created_at 'month 'desc)))))
```

- `summary?` recognizes the top-level report. `group?` recognizes a group.
  Both accept a field name or alias and an optional default for a missing key.
- `groups` returns the next level as a Scheme list in server order, or
  `'()` at a leaf.
- `group-name` returns the display label. `group-value` returns the underlying
  value. A linked record becomes a callable entity with the client's site.
  You can pass that entity directly into another query.
