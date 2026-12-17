(import (scheme base) (ocotillo shotgun)
        (rename (only (scheme list) find) (find list-find))
        (only (srfi 152) string-join)
        (only (ocotillo python) none? dot-syntax)
        (only (shotgun-demo) sg)
        (reactive) (reactive qt))

(define-reactive tasks '())
(define-reactive selected-id #f)

;; Request up to 20 tasks, newest updates first.
(define task-query
  (query 'Task
    (where (= sg_status_list "ip"))
    (select 'id 'content 'sg_status_list 'project 'entity
            'task_assignees 'due_date 'updated_at)
    (order (desc 'updated_at) (desc 'id))
    (limit 20)))

(define (assignee-names people)
  (if (null? people)
      "—"
      (string-join
        (map (lambda (person) (entity-display-name person "—")) people)
        ", ")))

;; Look up the selected ID in the latest results.
(define-computed selected-task
  (and selected-id
       (list-find (lambda (task) (= selected-id (entity-id task)))
                  tasks)))

(define (details task)
  (define due (task 'due_date))
  (string-append
    (task 'content) " · Task #"
    (number->string (entity-id task)) "\n"
    (entity-display-name (task 'project) "—") " / "
    (entity-display-name (task 'entity) "—")
    " · Status " (task 'sg_status_list)
    "\nAssignees " (assignee-names (task 'task_assignees))
    " · Due " (if (none? due) "—" due)
    " · Updated " (.strftime (task 'updated_at) "%Y-%m-%d")))

(application
  (column
    (button "Run Query for In Progress Tasks"
      (on clicked ()
        (set! tasks (find sg task-query))))

    (table-view
      (rows tasks)
      (key entity-id)
      (selection selected-id)
      (column "Task" (value (task) (task 'content)))
      (column "Status"
        (value (task) (task 'sg_status_list)))
      (column "Project"
        (value (task) (entity-display-name (task 'project) "—")))
      (column "Shot / Asset"
        (value (task) (entity-display-name (task 'entity) "—"))))

    (label "Selected task")
    (label (if selected-task
               (details selected-task)
               "Click a result to see its details here.")
      (properties (wordWrap #t)))))
