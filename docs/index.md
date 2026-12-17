# Ocotillo Shotgun

Ocotillo Shotgun brings the ShotGrid Python API to
[Ocotillo Scheme](https://vidjuheffex.github.io/ocotillo/docs/) with an
embedded query language and callable records.

[Get started](getting-started.md) with a live site or
[run the demo](demo.md) with sample data.

## From a Task to its Project

This example prints the Project and Task names for the five most recently
updated Tasks. It gets both names in one request.

```scheme
(import (scheme base) (scheme write) (prefix (ocotillo shotgun) sg:))

(define sg (sg:Shotgun))
(define tasks
  (sg:find sg
    (sg:query 'Task
      (sg:select 'content 'project)
      (sg:order (sg:desc 'updated_at))
      (sg:limit 5))))

(define (show-task task)
  (display (sg:entity-display-name (task 'project) "Unknown project"))
  (display " / ")
  (display (task 'content))
  (newline))

(for-each show-task tasks)
```

## Browse the reference

| To do this | Read |
| --- | --- |
| Choose fields, combine filters or page through results | [Queries and filters](queries.md) |
| Work with IDs, missing values and linked records | [Entities and links](entities.md) |
| Look up records across multiple types | [Text search](text-search.md) |
| Count Tasks by Project or calculate totals | [Summaries and groups](summaries.md) |
| Read a conversation or an activity feed | [Notes and activity](activity.md) |
| Create, update, retire or restore records | [Writes and batches](writes.md) |
| Upload a movie or share a preview | [Files and thumbnails](files.md) |
| Discover fields and change their properties | [Schema](schema.md) |
| Use an existing Python client | [Embedding in Python](embedding.md) |
