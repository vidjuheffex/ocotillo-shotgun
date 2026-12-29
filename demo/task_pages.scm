(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive page 1)
(define-reactive retired? #f)
(define-reactive archived? #t)
(define-reactive tasks '())

(define-reactive state 'ready)
(define-computed busy? (eq? state 'loading))

(define (load-page!)
  (define query
    (sg:query 'Task
      (sg:select 'content 'project)
      (sg:order (sg:asc 'id))
      (sg:limit 5) (sg:page page)
      (sg:retired-only retired?)
      (sg:include-archived-projects archived?)))
  (set! state 'loading)
  (guard (err (else (set! state 'failed)))
    (set! tasks (await (async (sg:find sg query))))
    (set! state 'ready)))

(application
  (column
    (form ("Page" (spin-box page (properties (enabled (not busy?)) (minimum 1)))))
    (checkbox "Retired tasks only" retired? (properties (enabled (not busy?))))
    (checkbox "Include archived projects" archived? (properties (enabled (not busy?))))
    (button "Load page"
      (properties (enabled (not busy?)))
      (on clicked () (load-page!)))
    (label (case state
             ((loading) "Loading…")
             ((failed) "Request failed. Try again.")
             (else "")))
    (table-view
      (rows tasks) (key sg:entity-id)
      (column "ID" (value (task) (sg:entity-id task)))
      (column "Task" (value (task) (task 'content)))
      (column "Project"
        (value (task) (sg:entity-display-name (task 'project) "—"))))))
