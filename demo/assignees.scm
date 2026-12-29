(import (scheme base)
        (prefix (shotgun) sg:)
        (only (srfi 152) string-join)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client initial-task))

(define sg (make-local-client))

(define-reactive task initial-task)
(define alex (sg:entity 'HumanUser 1))

;; Change one link without replacing the rest of the team.
(define (assign! change)
  (set! task
    (sg:update! sg task `((task_assignees . ,change)))))

(application
  (column
    (label (initial-task 'content))
    (label (string-join
             (map sg:entity-display-name (task 'task_assignees))
             ", "))
    (button "Add Alex"
      (on clicked () (assign! (sg:add-links alex))))
    (button "Remove Alex"
      (on clicked () (assign! (sg:remove-links alex))))))
