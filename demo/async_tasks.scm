(import (scheme base)
        (prefix (shotgun) sg:)
        (ocotillo executors)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define task-query
  (sg:query 'Task (sg:select 'id) (sg:limit 20)))
(define-reactive tasks '())
(define-reactive clicks 0)
(define-reactive loading? #f)

;; Optional application limit. Repeated clicks reuse this worker's connection.
(define reads (make-bounded-executor 1))
((on-dispose) (lambda () (executor-shutdown! reads)))

(define (load!)
  (define pending
    (parameterize ((current-executor reads))
      (async (sg:find sg task-query))))
  ;; Qt can still handle clicks while we wait.
  (set! loading? #t)
  (set! tasks (await pending))
  (set! loading? #f))

(application
  (column
    (label (if loading?
               "Loading tasks…"
               (string-append "Tasks returned · "
                              (number->string (length tasks)))))
    (button "Run query"
      (properties (enabled (not loading?)))
      (on clicked () (load!)))
    (label (string-append "Clicks · " (number->string clicks)))
    (button "Add one"
      (on clicked () (set! clicks (+ clicks 1))))))
