;; Run the demo checks without connecting to ShotGrid.
(import (scheme base) (scheme eval) (ocotillo python) (scheme process-context)
        (srfi 64) (shotgun-demo) (demo-checks) (only datetime datetime)
        (only (srfi 152) string-contains)
        (only demo_client DemoClient)
        (only (ocotillo shotgun) dict->entity entity entity-id update! batch!))
(test-begin "shotgun-demo")
(define runner (test-runner-current))

(define basic (example-environment "tasks"))
(define assignee-names (eval 'assignee-names basic))
(define details (eval 'details basic))

(test-equal "assignees" "Sam" (assignee-names (initial-task 'task_assignees)))
(test-equal "no assignees" "—" (assignee-names '()))
(test-equal "unnamed assignee" "—" (assignee-names (list (entity 'HumanUser 5))))
(test-equal "multiple assignees" "Sam, Lee"
  (assignee-names (list (car (initial-task 'task_assignees))
                        (dict->entity (make-dict "type" "HumanUser" "id" 9 "name" "Lee")))))
(define (details-with-due due)
  (details (dict->entity
             (make-dict "type" "Task" "id" 7 "content" "Lighting"
                        "project" None "entity" None "sg_status_list" "ip"
                        "task_assignees" #() "due_date" due
                        "updated_at" (datetime 2026 3 5 12 30)))))
(test-assert "missing project and entity" (string-contains (details-with-due None) "— / —"))
(test-assert "missing due date" (string-contains (details-with-due None) "Due —"))
(test-assert "date and timestamp"
  (string-contains (details-with-due "2026-03-04") "Due 2026-03-04 · Updated 2026-03-05"))

(define local-only
  (DemoClient (lambda () (error "A write tried to connect to ShotGrid"))))
(define updated (update! local-only initial-task '((sg_status_list . "fin"))))
(test-equal "update preserves the Task ID" (entity-id initial-task) (entity-id updated))
(test-equal "update returns the saved status" "fin" (updated 'sg_status_list))
(test-equal "the initial task stays unchanged" "ip" (initial-task 'sg_status_list))

(define requests (eval 'requests (example-environment "batch_tasks")))
(define results (batch! local-only requests))
(test-equal "batch creates a new Task" 1033 (entity-id (car results)))
(test-equal "batch saves the status" "fin" ((cadr results) 'sg_status_list))
(test-equal "batch deletes the obsolete Task" #t (list-ref results 2))
(test-equal "batch leaves the other examples alone" "ip" (initial-task 'sg_status_list))

(check-query)
(test-end "shotgun-demo")
(exit (test-exit-code runner))
