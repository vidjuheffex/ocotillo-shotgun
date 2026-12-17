# Notes and activity

`note-thread` returns a Scheme list of Notes, Replies and Attachments
in server order. Each entry is a callable entity. `activity-stream` returns
a callable result with a list of updates and the IDs at either end of the
returned range.

```scheme
(import (scheme base) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))
(define thread (sg:note-thread sg 123))
(define stream (sg:activity-stream sg 'Project 42))

(map sg:entity-type thread)
(map (lambda (event) (event 'update_type)) (stream 'updates))
```

Use `fields` to request extra fields for each returned type. With the same
client, the following requests include the Note author, Reply content
and Version status. The update ID bounds are inclusive.

```scheme
(define discussion
  (sg:note-thread sg 123
    (sg:fields 'Note 'subject 'user)
    (sg:fields 'Reply 'content)
    (sg:fields 'Attachment 'this_file 'image)))

(define recent
  (sg:activity-stream sg 'Project 42
    (sg:fields 'Version 'sg_status_list)
    (sg:min-id 50) (sg:max-id 79) (sg:limit 20)))

(define updates (recent 'updates))
(define authors (map (lambda (event) (event 'created_by #f)) updates))
```

`(recent 'earliest_update_id)` and `(recent 'latest_update_id)` expose the
server's bounds. Updates arrive newest first. Use `activity-stream?` and
`activity-update?` to recognize these results. An update's `id` identifies
the event. Its `primary_entity` and `created_by` links are ordinary entities
when populated. As with entity fields, a fallback applies only to a missing
key, so a false `read` value stays false.
