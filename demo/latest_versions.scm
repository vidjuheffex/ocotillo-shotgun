(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive versions '())

;; Keep only the newest Version for each linked record.
(define latest
  (sg:preset "LATEST" '((latest_by . "ENTITIES_CREATED_AT"))))

(define-reactive state 'ready)
(define-computed busy? (eq? state 'loading))

(define (load! . presets)
  (define query
    (apply sg:query 'Version
      (sg:select 'code 'entity)
      (sg:order (sg:desc 'created_at))
      (sg:limit 10) presets))
  (set! state 'loading)
  (guard (err (else (set! state 'failed)))
    (set! versions (await (async (sg:find sg query))))
    (set! state 'ready)))

(application
  (column
    (button "Recent versions"
      (properties (enabled (not busy?)))
      (on clicked () (load!)))
    (button "Latest per record"
      (properties (enabled (not busy?)))
      (on clicked () (load! latest)))
    (label (case state
             ((loading) "Loading…")
             ((failed) "Request failed. Try again.")
             (else "")))
    (table-view
      (rows versions) (key sg:entity-id)
      (column "Version" (value (version) (version 'code)))
      (column "Linked record"
        (value (version) (sg:entity-display-name (version 'entity) "—"))))))
