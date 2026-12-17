(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
        (only (srfi 152) string-join)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive report "")

(define counts
  (sg:query 'Task
    (sg:select (sg:count 'id 'tasks))
    (sg:group-by 'project 'sg_status_list)))

(define (total group)
  (string-append (sg:group-name group) " · "
                 (number->string (group 'tasks))))

(define (project-lines project)
  (string-append (total project) "\n    "
    (string-join (map total (sg:groups project)) "\n    ")))

(define (summarize!)
  (define result (sg:summarize sg counts))
  (set! report
    (string-append "All tasks · " (number->string (result 'tasks))
      "\n\n"
      (string-join (map project-lines (sg:groups result)) "\n\n"))))

(application
  (column
    (button "Count tasks by project and status"
      (on clicked () (summarize!)))
    (text-area report (properties (readOnly #t)))))
