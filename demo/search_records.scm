(import (scheme base)
        (prefix (shotgun) sg:)
        (only (srfi 152) string-join)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive term "Layout")
(define-reactive results "")

(define (match-line record)
  (string-append (symbol->string (sg:entity-type record))
                 " · " (record 'name)
                 " · #" (number->string (sg:entity-id record))))

(define-reactive state 'ready)
(define-computed busy? (eq? state 'loading))

(define (search!)
  (define text term)
  (set! state 'loading)
  (guard (err (else (set! state 'failed)))
    (let ((matches
            (await
              (async
                (sg:text-search sg text
                  'Asset (sg:where 'Task (= sg_status_list "ip"))
                  (sg:limit 10))))))
      (set! results
        (if (null? matches) "No matches"
            (string-join (map match-line matches) "\n"))))
    (set! state 'ready)))

(application
  (column
    (text-field term (properties (enabled (not busy?))))
    (button "Search assets and in-progress tasks"
      (properties (enabled (and (not busy?) (>= (string-length term) 3))))
      (on clicked () (search!)))
    (label (case state
             ((loading) "Loading…")
             ((failed) "Request failed. Try again.")
             (else "")))
    (text-area results (properties (readOnly #t)))))
