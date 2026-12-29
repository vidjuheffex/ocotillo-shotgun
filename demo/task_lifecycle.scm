(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client initial-task))

(define sg (make-local-client))

(define-reactive task #f)
(define-reactive retired? #f)

(define (create!)
  (set! task
    (sg:create! sg 'Task
      `((project . ,(initial-task 'project))
        (entity . ,(initial-task 'entity))
        (content . "Color review"))
      (sg:select 'content 'sg_status_list))))

(application
  (column
    (button "Create task"
      (properties (enabled (not task)))
      (on clicked () (create!)))
    (label (if task
               (string-append (task 'content) " · Task #"
                 (number->string (sg:entity-id task)) " · "
                 (if retired? "Retired" (task 'sg_status_list)))
               "No task yet"))
    (button "Retire"
      (properties (enabled (and task (not retired?))))
      (on clicked () (set! retired? (sg:delete! sg task))))
    (button "Revive"
      (properties (enabled retired?))
      (on clicked () (set! retired? (not (sg:revive! sg task)))))))
