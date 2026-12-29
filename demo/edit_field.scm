(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client))

(define sg (make-local-client))

(define-reactive notes #f)

(define (rename!)
  (sg:update-field! sg notes '((name . "Department Feedback")))
  ;; Read the new label using the original internal name.
  (set! notes (sg:schema-field sg 'Task (sg:field-name notes))))

(application
  (column
    (button "Create field"
      (properties (enabled (not notes)))
      (on clicked ()
        (set! notes (sg:create-field! sg 'Task 'text "Department Notes"))))
    (label (if notes
               (string-append (notes 'name) " · "
                 (symbol->string (sg:field-name notes)))
               "No custom field"))
    (button "Rename field"
      (properties (enabled (sg:field? notes)))
      (on clicked () (rename!)))
    (button "Delete field"
      (properties (enabled (sg:field? notes)))
      (on clicked ()
        (sg:delete-field! sg notes)
        (set! notes #f)))))
