(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client initial-task obsolete-task))

(define sg (make-local-client))

(define requests
  (list
    (sg:create-request 'Task
      `((project . ,(initial-task 'project))
        (entity . ,(initial-task 'entity))
        (content . "Lighting")))
    (sg:update-request initial-task '((sg_status_list . "fin")))
    (sg:delete-request obsolete-task)))

(define-reactive results '())

(define (summary created updated deleted?)
  (string-append
    "Created Lighting · Task #" (number->string (sg:entity-id created))
    "\n" (initial-task 'content) " · " (updated 'sg_status_list)
    "\n" (obsolete-task 'content) (if deleted? " · Deleted" " · Kept")))

(application
  (column
    (label (if (null? results)
               (string-append "Create Lighting"
                 "\nMark " (initial-task 'content) " final"
                 "\nDelete " (obsolete-task 'content))
               (apply summary results)))
    (button "Run batch"
      (properties (enabled (null? results)))
      (on clicked ()
        (set! results (sg:batch! sg requests))))))
