(import (scheme base) (ocotillo shotgun)
        (reactive) (reactive qt)
        (only (ocotillo python) attribute-set! make-dict dict-ref)
        (only types SimpleNamespace))

;; Simulate the SDK response without a connection.
(define sg (SimpleNamespace))
(attribute-set! sg "update"
  (lambda (kind id fields)
    (make-dict "type" kind "id" id
               "sg_status_list" (dict-ref fields "sg_status_list"))))

(define-reactive task
  (dict->entity
    (make-dict "type" "Task" "id" 1029 "sg_status_list" "ip")))
(define-reactive status "ip")

(application
  (column
    (label "Task #1029 · Matchmove")
    (label (string-append "Saved status · " (task 'sg_status_list)))
    (combo-box '(("In progress" . "ip") ("In review" . "rev")
                 ("Final" . "fin"))
      status
      (bind currentData currentIndexChanged))
    (button "Save status"
      (properties (enabled (not (equal? status (task 'sg_status_list)))))
      (on clicked ()
        ;; Keep the new Task returned by update!
        (set! task
          (update! sg task `((sg_status_list . ,status))))))))
