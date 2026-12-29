(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive fields '())

(define-reactive state 'ready)
(define-computed busy? (eq? state 'loading))

(define (inspect!)
  (set! state 'loading)
  (guard (err (else (set! state 'failed)))
    (set! fields (await (async (sg:schema-fields sg 'Task))))
    (set! state 'ready)))

(application
  (column
    (button "Inspect Task fields"
      (properties (enabled (not busy?)))
      (on clicked () (inspect!)))
    (label (case state
             ((loading) "Loading…")
             ((failed) "Request failed. Try again.")
             (else "")))
    (table-view
      (rows fields) (key sg:field-name)
      (column "Label" (value (field) (field 'name)))
      (column "Field" (value (field) (sg:field-name field)))
      (column "Type" (value (field) (field 'data_type))))))
