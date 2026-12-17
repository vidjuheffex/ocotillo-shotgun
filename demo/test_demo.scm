;; Run the demo checks without connecting to ShotGrid.
(import (scheme base) (ocotillo python) (scheme process-context)
        (srfi 64) (shotgun-demo) (demo-checks) (only datetime date datetime)
        (only demo_client DemoClient)
        (only (ocotillo shotgun) dict->entity entity entity-id update!))
(test-begin "shotgun-demo")
(define runner (test-runner-current))

(test-equal "missing content" "—" (text None))
(test-equal "missing link" "—" (link-name #f))
(test-equal "null link" "—" (link-name None))
(test-equal "link with only an ID" "9" (link-name (entity 'Asset 9)))
(test-equal "linked code fallback" "Asset"
  (text (dict->entity (make-dict "type" "Asset" "id" 1 "name" "" "code" "Asset"))))
(test-equal "project" "Night Signal" (text (initial-task 'project)))
(test-equal "assignees" "Sam" (text (initial-task 'task_assignees)))
(test-equal "no assignees" "—" (text '()))
(test-equal "date" "2026-03-04" (text (date 2026 3 4)))
(test-equal "timestamp" "2026-03-05" (text (datetime 2026 3 5 12 30)))

(define local-only
  (DemoClient (lambda () (error "A write tried to connect to ShotGrid"))))
(define updated (update! local-only initial-task '((sg_status_list . "fin"))))
(test-equal "update preserves the Task ID" (entity-id initial-task) (entity-id updated))
(test-equal "update returns the saved status" "fin" (updated 'sg_status_list))
(test-equal "the initial task stays unchanged" "ip" (initial-task 'sg_status_list))

(check-query)
(test-end "shotgun-demo")
(exit (test-exit-code runner))
