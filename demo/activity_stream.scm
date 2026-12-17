(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive project-id 1)
(define-reactive events '())

(define (load-activity!)
  (define stream
    (sg:activity-stream sg 'Project project-id (sg:limit 10)))
  (set! events (stream 'updates)))

(application
  (column
    (form ("Project ID" (spin-box project-id
                          (properties (minimum 1) (maximum 2147483647)))))
    (button "Load activity" (on clicked () (load-activity!)))
    (table-view
      (rows events) (key (lambda (event) (event 'id)))
      (column "Action" (value (event) (event 'update_type)))
      (column "Record"
        (value (event) (sg:entity-display-name (event 'primary_entity #f) "—")))
      (column "By"
        (value (event) (sg:entity-display-name (event 'created_by #f) "—"))))))
