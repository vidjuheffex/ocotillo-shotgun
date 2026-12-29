(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define task-query
  (sg:query 'Task (sg:select 'id) (sg:limit 20)))
(define-reactive tasks '())
(define-reactive clicks 0)
(define-reactive loading? #f)
(define-reactive failed? #f)

(define (load!)
  ;; Qt can still handle clicks while we wait.
  (set! loading? #t)
  (set! failed? #f)
  (guard (err (else (set! failed? #t)))
    (set! tasks (await (async (sg:find sg task-query)))))
  (set! loading? #f))

(application
  (column
    (label (if loading?
               "Loading tasks…"
               (string-append "Tasks returned · "
                              (number->string (length tasks)))))
    (label (if failed? "Request failed. Try again." ""))
    (button "Run query"
      (properties (enabled (not loading?)))
      (on clicked () (load!)))
    (label (string-append "Clicks · " (number->string clicks)))
    (button "Add one"
      (on clicked () (set! clicks (+ clicks 1))))))
