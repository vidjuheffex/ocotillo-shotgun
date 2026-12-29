(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive project-id 1)
(define-reactive events '())

(define-reactive state 'ready)
(define-computed busy? (eq? state 'loading))

(define (load-activity!)
  (define id project-id)
  (set! state 'loading)
  (guard (err (else (set! state 'failed)))
    (let ((stream (await (async (sg:activity-stream sg 'Project id (sg:limit 10))))))
      (set! events (stream 'updates)))
    (set! state 'ready)))

(application
  (column
    (form ("Project ID" (spin-box project-id
                          (properties (enabled (not busy?)) (minimum 1) (maximum 2147483647)))))
    (button "Load activity"
      (properties (enabled (not busy?)))
      (on clicked () (load-activity!)))
    (label (case state
             ((loading) "Loading…")
             ((failed) "Request failed. Try again.")
             (else "")))
    (table-view
      (rows events) (key (lambda (event) (event 'id)))
      (column "Action" (value (event) (event 'update_type)))
      (column "Record"
        (value (event) (sg:entity-display-name (event 'primary_entity #f) "—")))
      (column "By"
        (value (event) (sg:entity-display-name (event 'created_by #f) "—"))))))
