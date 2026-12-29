(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client initial-task))

(define sg (make-local-client))

(define-reactive task initial-task)
(define-reactive status (task 'sg_status_list))

(application
  (column
    (label (task 'content))
    (label (string-append "Saved status · "
                          (task 'sg_status_list)))
    (combo-box '(("In progress" . "ip") ("In review" . "rev")
                 ("Final" . "fin"))
      status)
    (button "Save status"
      (on clicked ()
        ;; Keep the new Task returned by sg:update!
        (set! task
          (sg:update! sg task `((sg_status_list . ,status))))))))
