(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
        (only (srfi 152) string-join)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive term "Layout")
(define-reactive results "")

(define (match-line record)
  (string-append (symbol->string (sg:entity-type record))
                 " · " (record 'name)
                 " · #" (number->string (sg:entity-id record))))

(define (search!)
  (define matches
    (sg:text-search sg term
      'Asset (sg:where 'Task (= sg_status_list "ip"))
      (sg:limit 10)))
  (set! results
    (if (null? matches) "No matches"
        (string-join (map match-line matches) "\n"))))

(application
  (column
    (text-field term)
    (button "Search assets and in-progress tasks"
      (properties (enabled (>= (string-length term) 3)))
      (on clicked () (search!)))
    (text-area results (properties (readOnly #t)))))
