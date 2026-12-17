(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive page 1)
(define-reactive retired? #f)
(define-reactive archived? #t)
(define-reactive tasks '())

(define (load-page!)
  (set! tasks
    (sg:find sg
      (sg:query 'Task
        (sg:select 'content 'project)
        (sg:order (sg:asc 'id))
        (sg:limit 5) (sg:page page)
        (sg:retired-only retired?)
        (sg:include-archived-projects archived?)))))

(application
  (column
    (form ("Page" (spin-box page (properties (minimum 1)))))
    (checkbox "Retired tasks only" retired?)
    (checkbox "Include archived projects" archived?)
    (button "Load page" (on clicked () (load-page!)))
    (table-view
      (rows tasks) (key sg:entity-id)
      (column "ID" (value (task) (sg:entity-id task)))
      (column "Task" (value (task) (task 'content)))
      (column "Project"
        (value (task) (sg:entity-display-name (task 'project) "—"))))))
