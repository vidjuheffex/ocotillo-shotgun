# Text search

`text-search` searches several entity types in one request. This example
searches all Shots, Character Assets and in-progress Tasks in Project 42.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))
(define characters (sg:where 'Asset (= sg_asset_type "Character")))
(define in-progress (sg:where 'Task (= sg_status_list "ip")))

(define matches
  (sg:text-search sg "bunny"
    'Shot characters in-progress
    (sg:projects 42)
    (sg:limit 10)))

(map sg:entity-display-name matches)
```

Use a bare symbol or string to include an entity type without filters.
The two-argument form of `where` names the type its predicate applies to.
Use each type once and combine its conditions with `and` or `or`. The
one-argument form of `where` continues to apply to ordinary queries.

`text-search` is a procedure. For example, `(apply sg:text-search sg "bunny"
(list 'Shot characters in-progress))` searches across all projects. Supply
one or more Project IDs or entities in a single `projects` clause to narrow the scope.
An empty `projects` clause raises an error. The search text must contain at
least three characters, and `limit` applies to the combined results.

Matches are callable entities in server order, or an empty list if there
are no matches. The [SDK text search](https://developers.shotgridsoftware.com/python-api/reference.html#shotgun_api3.shotgun.Shotgun.text_search)
supplies a fixed set of fields. For example, a Task match can expose
`name`, `status`, `project_id` and `links`. Use `find-one` if you need
additional fields. The Scheme procedure returns the matches directly and
omits the SDK's separate `terms` metadata.
