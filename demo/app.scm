;; Offline-first walkthrough from a ShotGrid Task query to a reactive detail card.
(import (scheme base) (ocotillo python) (scheme process-context)
        (only (ocotillo shotgun) Shotgun find entity-id query select limit dict->entity update!)
        (rename (only (scheme list) find) (find list-find))
        (reactive)
        (reactive qt)
        (reactive qt table)
        (only (pulse) checked-tasks count-label sample-query-tasks showcase-query text link-name)
        (pulse-source)
        (pulse-checks)
        (only types SimpleNamespace)
        (only time sleep)
        (only PySide6.QtCore Qt)
        (only PySide6.QtWidgets QHeaderView))

(define args (cdr (command-line)))
(define (arg? key) (member key args))
(define offline? (or (arg? "--offline") (arg? "--smoke") (not (arg? "--live"))))
(define sg #f)
(define-reactive tasks '())
(define-reactive selected-id #f)
(define-reactive template-status "Any")
(define-reactive query-message "Run the query to load tasks.")
(define-computed task-query (showcase-query template-status))
(define-computed selected-task
  (and selected-id (list-find (lambda (task) (= selected-id (entity-id task))) tasks)))

(define (run-query!)
  (guard (condition
           (else (set! query-message "Could not load tasks. Previous results retained.")))
    (unless (or offline? sg)
      (set! sg (Shotgun '((timeout_secs . 12) (max_rpc_attempts . 1)))))
    (set! tasks
      (checked-tasks
        (if offline? (sample-query-tasks task-query) (find sg task-query))))
    (set! query-message
      (if (null? tasks)
          "No tasks matched. Try another status."
          (string-append (count-label tasks) (if (null? (cdr tasks)) " task" " tasks") " returned · "
            (if (string=? template-status "Any") "All statuses" template-status))))))

(define page-layout (properties (margins '(24 20 24 20)) (spacing 16)))
(define wrapped (properties (wordWrap #t)))
(define section-title (properties (class "section")))

(define (results-view)
  (let* ((table (table-view
                  (properties (objectName "query-results") (alternatingRowColors #t) (minimumHeight 260))
                  (rows tasks)
                  (key entity-id)
                  (selection selected-id)
                  (column "Task" (value (task) (text (task 'content None))))
                  (column "Status" (value (task) (text (task 'sg_status_list None))))
                  (column "Project" (value (task) (link-name (task 'project #f))))
                  (column "Shot / Asset" (value (task) (link-name (task 'entity #f))))))
         (header (.horizontalHeader table)))
    (.hide (.verticalHeader table))
    (.setSectionResizeMode header QHeaderView.Stretch)
    (.setSectionResizeMode header 0 QHeaderView.Interactive)
    (.resizeSection header 0 140)
    (.setSectionResizeMode header 1 QHeaderView.ResizeToContents)
    table))

(define (task-detail)
  (column (properties (class "card") (margins '(16 12 16 12)) (spacing 5))
    (label "Selected task" (properties section-title))
    (label (if selected-task
               (string-append (text (selected-task 'content None)) " · Task #" (number->string (entity-id selected-task)))
               "Click a result to see its details here.")
      (properties wrapped (objectName "task-detail")))
    (label (if selected-task
               (string-append
                 (link-name (selected-task 'project #f)) "  /  " (link-name (selected-task 'entity #f))
                 "  ·  Status " (text (selected-task 'sg_status_list None)) "\n"
                 "Assignees " (text (selected-task 'task_assignees None))
                 "  ·  Due " (text (selected-task 'due_date None))
                 "  ·  Updated " (text (selected-task 'updated_at None)))
               "")
      (properties wrapped (visible (and selected-task #t))))))

(define (basic-page)
  (column (properties page-layout (objectName "basic-page"))
    (label "Basic Usage" (properties (class "heading")))
    (row (properties (spacing 20))
      (source-view (lambda () template-status))
      (column (properties (spacing 10))
        (label "1. Pick a status and run the query." (properties section-title))
        (row (properties (spacing 8))
          (combo-box '(("All statuses" . "Any") ("In progress (ip)" . "ip") ("Final (fin)" . "fin"))
            template-status
            (properties (accessibleName "Task status"))
            (bind currentData currentIndexChanged))
          (button "Run query"
            (properties (class "primary") (objectName "run-query"))
            (on clicked () (run-query!))))
        (label query-message (properties wrapped (objectName "query-message") (class "notice")))
        (label "2. Click a result to update the detail card." (properties section-title))
        (results-view)
        (task-detail)))))

(define (example-row source controls)
  (define content (row (properties (spacing 20)) source controls))
  (.setStretch (.layout content) 0 3)
  (.setStretch (.layout content) 1 2)
  (.addStretch (.layout controls) 1)
  content)

(define (async-page)
  (define sg #f)
  (define task-query (query 'Task (select 'id) (limit 20)))
  (define-reactive tasks '())
  (define-reactive clicks 0)
  (define-reactive loading? #f)
  (define-reactive message
    (if offline? "The sample query takes two seconds." "Request up to 20 Task IDs."))

  (define (load!)
    (set! loading? #t)
    (set! message "Waiting for the query… Try the counter.")
    (guard (condition
             (else (set! message "Could not load tasks. Try again.")))
      (define pending
        (async
          (if offline?
              (begin (sleep 2) (sample-query-tasks task-query))
              (begin
                (unless sg
                  (set! sg (Shotgun '((timeout_secs . 12) (max_rpc_attempts . 1)))))
                (find sg task-query)))))
      (set! tasks (await pending))
      (set! message "Query complete."))
    (set! loading? #f))

  (define controls
    (column (properties (margins 0) (spacing 16) (minimumWidth 220))
      (column (properties (class "card") (margins 22) (spacing 12))
        (label "Tasks returned" (properties section-title))
        (row (properties (spacing 12))
          (label (number->string (length tasks))
            (properties (class "metric") (objectName "task-count")))
          (button "Run query"
            (properties (class "primary") (objectName "run-query") (enabled (not loading?)))
            (on clicked () (load!))))
        (label message (properties wrapped (objectName "query-message") (class "hint"))))
      (column (properties (class "card") (margins 22) (spacing 12))
        (label "Clicks" (properties section-title))
        (row (properties (spacing 12))
          (label (number->string clicks)
            (properties (class "metric") (objectName "click-count")))
          (button "Add one"
            (properties (class "primary") (objectName "increment"))
            (on clicked () (set! clicks (+ clicks 1)))))
        (label "Each click updates the counter immediately." (properties wrapped (class "hint"))))))
  (column (properties page-layout (objectName "async-page"))
    (label "Async/Await" (properties (class "heading")))
    (label "Run the query, then click Add one while you wait." (properties wrapped section-title))
    (example-row (async-source-view) controls)))

(define (writing-page)
  ;; Always use a local SDK stand-in here, including when reads are live.
  (define sg
    (let ((client (SimpleNamespace)))
      (attribute-set! client "update"
        (lambda (kind id fields)
          (make-dict "type" kind "id" id
                     "sg_status_list" (dict-ref fields "sg_status_list"))))
      client))
  (define statuses '(("In progress" . "ip") ("In review" . "rev") ("Final" . "fin")))
  (define-reactive task
    (dict->entity (make-dict "type" "Task" "id" 1029 "sg_status_list" "ip")))
  (define-reactive status "ip")
  (define-computed saved (task 'sg_status_list))
  (define-computed changed? (not (equal? saved status)))
  (define (status-name code)
    (car (list-find (lambda (entry) (equal? (cdr entry) code)) statuses)))

  (define controls
    (column (properties (margins 0) (spacing 16) (minimumWidth 220))
      (column (properties (class "card") (margins 22) (spacing 14))
        (label "Matchmove · Task #1029" (properties section-title))
        (label "Saved status" (properties (class "hint")))
        (label (string-append (status-name saved) " (" saved ")")
          (properties (class "saved") (objectName "saved-status")))
        (label "New status" (properties (class "hint")))
        (combo-box statuses status
          (properties (accessibleName "New status") (objectName "status-choice"))
          (bind currentData currentIndexChanged))
        (button "Save status"
          (properties (class "primary") (objectName "save-status") (enabled changed?))
          (on clicked ()
            (set! task (update! sg task `((sg_status_list . ,status)))))))
      (label "Simulated write · This change stays in the demo."
        (properties wrapped (class "notice")))))
  (column (properties page-layout (objectName "writing-page"))
    (label "Writing Data" (properties (class "heading")))
    (label "Choose a new status, then save it to update the sample Task." (properties wrapped section-title))
    (example-row (writing-source-view) controls)))

(define (sidebar pages)
  (define (tab title name index)
    (button title
      (properties (class "nav") (objectName name)
        (checkable #t) (autoExclusive #t) (checked (= index 0)))
      (on clicked () (.setCurrentIndex pages index))))
  (define panel
    (column (properties (objectName "sidebar") (margins '(12 22 12 18))
              (spacing 6) (minimumWidth 172) (maximumWidth 172))
      (label "Shotgun Demo" (properties (class "brand")))
      (label "DEMOS" (properties (class "eyebrow")))
      (tab "Basic Usage" "basic-tab" 0)
      (tab "Async/Await" "async-tab" 1)
      (tab "Writing Data" "writing-tab" 2)
      (label (if offline? "●   Sample data" "●   Live · read only")
        (properties (class "mode")))))
  (.insertStretch (.layout panel) 5 1)
  panel)

(define (build-window)
  (define pages
    (stack (properties (objectName "demo-pages"))
      (basic-page)
      (async-page)
      (writing-page)))
  (define root
    (row (properties (margins 0) (spacing 0) (objectName "pulse")
           (windowTitle "Shotgun Demo") (styleSheet (qss "pulse.qss")))
      (sidebar pages)
      pages))
  (unless (arg? "--live-host")
    (.resize root 1280 800)
    (.setWindowState root Qt.WindowMaximized))
  (when (arg? "--smoke") (setup-showcase-smoke root))
  root)

(if (arg? "--check") (check-query)
    (application
      (properties (style "Fusion"))
      (build-window)))
