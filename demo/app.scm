;; Host each standalone Scheme application beside its own source.
(import (scheme base) (scheme process-context) (ocotillo python)
        (reactive) (reactive qt) (only (shotgun-demo) offline?)
        (demo-source) (demo-checks)
        (only PySide6.QtCore Qt)
        (only PySide6.QtGui QIcon))

(define (arg? key) (member key (cdr (command-line))))

(define (example-page name title hint file)
  (define scheme (read-example-file (string-append file ".scm")))
  (define python (read-example-file (string-append file ".py")))
  ;; Only the example pane is replaced. Keep the source selection and
  ;; every other tab intact, including requests running on those tabs.
  (define stops '())
  (define (dispose!)
    (for-each (lambda (stop) (stop)) stops)
    (set! stops '()))
  (define (build-example)
    (define widget #f)
    (parameterize ((present-ui (lambda (view) (set! widget view)))
                   (on-dispose (lambda (stop) (set! stops (cons stop stops)))))
      (load-example file))
    widget)
  (define view (build-example))
  (define (reset! panel)
    (dispose!)
    (.removeWidget (.layout panel) view)
    (.hide view)
    (.setParent view None)
    (.deleteLater view)
    (set! view (build-example))
    (.insertWidget (.layout panel) 0 view))
  ((on-dispose) dispose!)
  (let* ((panel (column (properties (class "card") (margins 12)) view))
         (content (row (properties (spacing 20)) (source-view scheme python) panel)))
    (unless (equal? name "basic-page")
      (.setStretch (.layout content) 0 3)
      (.setStretch (.layout content) 1 2))
    (when (member file '("async_tasks" "write_task" "task_lifecycle" "assignees"
                         "batch_tasks" "edit_field" "thumbnails"))
      (.addStretch (.layout panel) 1))
    (column (properties (objectName name) (margins '(24 20 24 20)) (spacing 16))
      (row
        (label title (properties (class "heading")))
        (stretch)
        (button "Reset demo" (on clicked () (reset! panel))))
      (label hint (properties (class "section") (wordWrap #t)))
      content)))

(define-reactive page 0)

(define (build-window)
  (define pages
    (stack (properties (objectName "demo-pages")) (selection page)))
  (define links (column (properties (margins 0) (spacing 3))))
  (define menu (scroll-area (properties (objectName "demo-menu")) links))
  (define sidebar
    (column (properties (objectName "sidebar") (margins '(10 18 10 16))
              (spacing 8) (minimumWidth 186) (maximumWidth 186))
      (label "Shotgun Demo" (properties (class "brand")))
      menu
      (label (if offline? "●   Offline" "●   Live · read only")
        (properties (class "mode")))))
  (define (section title)
    (.addWidget (.layout links) (label title (properties (class "eyebrow")))))
  (define (example key title file hint)
    (define index (.count pages))
    (define tab
      (button title
        (properties (class "nav") (objectName (string-append key "-tab"))
          (checkable #t) (autoExclusive #t) (checked (= page index)))
        (on clicked () (set! page index))))
    (.addWidget (.layout links) tab)
    (.addWidget pages (example-page (string-append key "-page") title hint file)))
  (define root
    (row (properties (margins 0) (spacing 0) (objectName "shotgun-demo")
           (windowTitle "Shotgun Demo") (styleSheet (qss (demo-path "shotgun-demo.qss"))))
      sidebar
      pages))
  (section "READS")
  (example "basic" "Basic Usage" "tasks"
    "This first query runs synchronously. Select an in-progress task to see its details.")
  (example "async" "Async/Await" "async_tasks"
    "Run the query, then click Add one while you wait.")
  (example "paging" "Task Pages" "task_pages"
    "Load five tasks at a time. Change the page or visibility options and load again.")
  (example "versions" "Latest Versions" "latest_versions"
    "Click Recent versions, then Latest per record. With sample data, six Versions become three, one per Shot.")
  (example "search" "Text Search" "search_records"
    "Enter at least three characters. Try Layout or Lighting with the sample data.")
  (example "summary" "Summaries" "task_summary"
    "Get a total and a breakdown by project and status in one request.")
  (example "notes" "Note Threads" "note_thread"
    "Read a note, its replies and attachments. Sample note IDs are 123 and 124.")
  (example "activity" "Activity Stream" "activity_stream"
    "Read recent project activity. Try project 1 or 2 with the sample data.")
  (example "fields" "Task Fields" "task_fields"
    "Look up display labels, internal names and field types in the Task schema.")
  (section "LOCAL WRITES")
  (example "writing" "Writing Data" "write_task"
    "Choose a new status, then save. Changes stay in the demo.")
  (example "lifecycle" "Task Lifecycle" "task_lifecycle"
    "Create a task with return fields, then retire and revive the same record.")
  (example "assignees" "Assignees" "assignees"
    "Add and remove Alex without replacing Sam on the task.")
  (example "batch" "Batch Writes" "batch_tasks"
    "Run three changes in one transaction. All changes stay in the demo.")
  (example "schema" "Edit Schema" "edit_field"
    "Create a field, rename its label and delete it. Watch the internal name.")
  (example "files" "Attachments" "attachments"
    "Attach review.txt to a Version, then download its contents into memory.")
  (example "thumbnails" "Thumbnails" "thumbnails"
    "Upload a poster for a Version, then share the same image with a Shot.")
  (.addStretch (.layout links) 1)
  (.setHorizontalScrollBarPolicy menu Qt.ScrollBarAlwaysOff)
  (unless (arg? "--live-host")
    (.resize root 1280 800)
    (.setWindowState root Qt.WindowMaximized))
  (when (arg? "--smoke") (setup-showcase-smoke root))
  root)

(if (arg? "--check") (check-query)
    (application
      (properties (style "Fusion")
                  (windowIcon (QIcon (demo-path "shotgun-demo.svg"))))
      (build-window)))
