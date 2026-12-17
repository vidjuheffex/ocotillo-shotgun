(import (scheme base) (ocotillo shotgun)
        (rename (only (scheme list) find) (find list-find))
        (only (shotgun-demo) sg text link-name)
        (reactive) (reactive qt))

(define-reactive status "ip")
(define-reactive tasks '())
(define-reactive selected-id #f)

;; Request up to 20 tasks, newest updates first.
(define (task-query status)
  (query 'Task
    (where (= sg_status_list status))
    (select 'id 'content 'sg_status_list 'project 'entity
            'task_assignees 'due_date 'updated_at)
    (order (desc 'updated_at) (desc 'id))
    (limit 20)))

;; Look up the selected ID in the latest results.
(define-computed selected-task
  (and selected-id
       (list-find (lambda (task) (= selected-id (entity-id task)))
                  tasks)))

(define (details task)
  (string-append
    (task 'content) " · Task #"
    (number->string (entity-id task)) "\n"
    (link-name (task 'project)) " / "
    (link-name (task 'entity))
    " · Status " (task 'sg_status_list)
    "\nAssignees " (text (task 'task_assignees))
    " · Due " (text (task 'due_date))
    " · Updated " (text (task 'updated_at))))

(application
  (column
    (row
      (combo-box '(("In progress (ip)" . "ip")
                   ("Final (fin)" . "fin"))
        status)
      (button "Run query"
        (on clicked ()
          (set! tasks (find sg (task-query status))))))

    (table-view
      (rows tasks)
      (key entity-id)
      (selection selected-id)
      (column "Task" (value (task) (task 'content)))
      (column "Status"
        (value (task) (task 'sg_status_list)))
      (column "Project"
        (value (task) (link-name (task 'project))))
      (column "Shot / Asset"
        (value (task) (link-name (task 'entity)))))

    (label "Selected task")
    (label (if selected-task
               (details selected-task)
               "Click a result to see its details here.")
      (properties (wordWrap #t)))))
