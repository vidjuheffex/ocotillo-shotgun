(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive fields '())

(application
  (column
    (button "Inspect Task fields"
      (on clicked ()
        (set! fields (sg:schema-fields sg 'Task))))
    (table-view
      (rows fields) (key sg:field-name)
      (column "Label" (value (field) (field 'name)))
      (column "Field" (value (field) (sg:field-name field)))
      (column "Type" (value (field) (field 'data_type))))))
