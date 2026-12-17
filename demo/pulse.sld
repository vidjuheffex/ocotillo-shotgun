;; Demo-local domain and read query. Python is only the API/date interop boundary.
(define-library (pulse)
  (export row-limit safe-error done? sample-tasks filter-rows
          count-label overdue-label projects-label timestamp today-iso task-query
          query-template showcase-query sample-query-tasks
          checked-tasks text link-name)
  (import (scheme base) (scheme char) (ocotillo python)
          (only (scheme list) filter delete-duplicates)
          (only (srfi 152) string-contains string-trim-both string-join)
          (only (ocotillo shotgun) query where select order desc limit entity entity?
                dict->entity compile-query)
          (only datetime date datetime))
  (begin
    (define row-limit 200)
    (define safe-error
      "Refresh failed. Check credentials, permissions, connection and Project ID; then retry.")
    (define (done? status) (if (member status '("fin" "cmpt" "apr" "done")) #t #f))
    (define (today-iso) (.isoformat (date.today)))
    (define (timestamp) (.strftime (datetime.now) "%H:%M:%S"))
    (define (missing? value)
      (or (none? value) (eq? value #f) (equal? value "")))
    (define (link-name link)
      (if (entity? link)
          (let ((name (link 'name None)) (code (link 'code None)))
            (cond ((not (missing? name)) (text name))
                  ((not (missing? code)) (text code))
                  (else (number->string (link 'id)))))
          "—"))
    (define (text value)
      (cond ((missing? value) "—")
            ((entity? value) (link-name value))
            ((null? value) "—")
            ((list? value) (string-join (map text value) ", "))
            ((is-a? value date) (let ((iso (.isoformat value))) (substring iso 0 10)))
            ((string? value) value)
            ((number? value) (number->string value))
            (else "—")))
    (define (checked-tasks records)
      (let loop ((rest records) (n 0) (keys '()) (result '()))
        (if (or (null? rest) (= n row-limit)) (reverse result)
            (let ((task (car rest)))
              (unless (and (entity? task) (eq? (task 'type) 'Task))
                (error "Expected a Task entity"))
              (let ((id (task 'id)))
                (when (memv id keys) (error "Tasks require unique IDs"))
                (loop (cdr rest) (+ n 1) (cons id keys) (cons task result)))))))
    (define (sample-tasks)
      (let ((today (date.today))
            (names '#("Layout pass" "Animation polish" "Lighting review" "Compositing"
                     "FX simulation" "Matchmove" "Editorial notes" "Final delivery"))
            (statuses '#("ip" "rev" "wtg" "fin" "hld" "ip" "rev" "cmpt")))
        (let loop ((i 0) (tasks '()))
          (if (= i 32) (reverse tasks)
              (loop (+ i 1)
                (cons
                  (dict->entity
                    (make-dict "type" "Task" "id" (+ 1000 i)
                      "content" (vector-ref names (modulo i 8))
                      "sg_status_list" (vector-ref statuses (modulo i 8))
                      "project" (make-dict "type" "Project" "id" (+ 1 (modulo i 2))
                                           "name" (if (even? i) "Desert Bloom" "Night Signal"))
                      "entity" (make-dict "type" "Shot" "id" (+ i 1)
                                          "code" (string-append "SH_" (number->string (* (+ i 1) 10))))
                      "task_assignees"
                      (vector (make-dict "type" "HumanUser" "id" (+ 1 (modulo i 4))
                                         "name" (vector-ref '#("Alex" "Sam" "Morgan" "Riley") (modulo i 4))))
                      "due_date" (date.fromordinal (+ (.toordinal today) (- (modulo i 9) 3)))
                      "updated_at" today))
                  tasks))))))
    (define (filter-rows tasks search mode)
      (define (search-text task)
        (string-join
          (map (lambda (field) (text (task field None)))
               '(id content sg_status_list project entity task_assignees due_date updated_at))
          " "))
      (let ((needle (string-foldcase (string-trim-both search))))
        (filter
          (lambda (task)
            (and (string-contains (string-foldcase (search-text task)) needle)
                 (or (= mode 0) (eq? (done? (task 'sg_status_list #f)) (= mode 2)))))
          tasks)))
    (define (count-label tasks) (number->string (length tasks)))
    (define (overdue-label tasks . today)
      (let ((now (if (null? today) (today-iso) (car today))))
        (count-label
          (filter (lambda (task)
                    (let ((due (text (task 'due_date None))))
                      (and (not (string=? due "—")) (string<? due now)
                           (not (done? (task 'sg_status_list #f))))))
                  tasks))))
    (define (projects-label tasks)
      (count-label
        (delete-duplicates
          (filter (lambda (name) (not (string=? name "—")))
                  (map (lambda (task) (text (task 'project None))) tasks)))))
    (define (task-query pid)
      (if (> pid 0)
          (query 'Task
            (where (= project (entity 'Project pid)))
            (select 'id 'content 'sg_status_list 'project 'entity
                    'task_assignees 'due_date 'updated_at)
            (order (desc 'updated_at) (desc 'id)) (limit row-limit))
          (query 'Task
            (select 'id 'content 'sg_status_list 'project 'entity
                    'task_assignees 'due_date 'updated_at)
            (order (desc 'updated_at) (desc 'id)) (limit row-limit))))

    (define showcase-limit 20)

    ;; The read-only query text mirrors the DSL query built from the status picker.
    (define (query-template status)
      (string-append "(define task-query\n"
        "  (query 'Task\n"
        (if (string=? status "Any") ""
          (string-append "    (where (= sg_status_list \"" status "\"))\n"))
        "    (select 'id 'content 'sg_status_list 'project 'entity\n"
        "            'task_assignees 'due_date 'updated_at)\n"
        "    (order (desc 'updated_at) (desc 'id))\n"
        "    (limit " (number->string showcase-limit) ")))"))
    (define (showcase-query status)
      (let ((clauses (list (select 'id 'content 'sg_status_list 'project 'entity
                                   'task_assignees 'due_date 'updated_at)
                           (order (desc 'updated_at) (desc 'id))
                           (limit showcase-limit))))
        (apply query 'Task
          (if (string=? status "Any") clauses
              (cons (where (= sg_status_list status)) clauses)))))
    ;; The walkthrough queries differ by status and use the same fields and order.
    (define (sample-query-tasks task-query)
      (let* ((compiled (compile-query task-query))
             (filters (python-list->list (dict-ref compiled "filters")))
             (status (and (pair? filters) (list-ref (python-list->list (car filters)) 2)))
             (row-cap (dict-ref compiled "limit")))
        ;; Sample tasks share an update date, so descending ID gives query order.
        (let loop ((rest (reverse (sample-tasks))) (n 0) (result '()))
          (if (or (null? rest) (= n row-cap)) (reverse result)
              (let ((task (car rest)))
                (if (or (not status) (string=? status (task 'sg_status_list)))
                    (loop (cdr rest) (+ n 1) (cons task result))
                    (loop (cdr rest) n result)))))))))
