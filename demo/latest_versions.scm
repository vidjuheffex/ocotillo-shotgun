(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive versions '())

;; Keep only the newest Version for each linked record.
(define latest
  (sg:preset "LATEST" '((latest_by . "ENTITIES_CREATED_AT"))))

(define (load! . presets)
  (set! versions
    (sg:find sg
      (apply sg:query 'Version
        (sg:select 'code 'entity)
        (sg:order (sg:desc 'created_at))
        (sg:limit 10) presets))))

(application
  (column
    (button "Recent versions" (on clicked () (load!)))
    (button "Latest per record" (on clicked () (load! latest)))
    (table-view
      (rows versions) (key sg:entity-id)
      (column "Version" (value (version) (version 'code)))
      (column "Linked record"
        (value (version) (sg:entity-display-name (version 'entity) "—"))))))
