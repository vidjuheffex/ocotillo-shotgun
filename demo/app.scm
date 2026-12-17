;; Host each standalone Scheme application beside its own source.
(import (scheme base) (scheme process-context) (ocotillo python)
        (only ocotillo Session)
        (reactive) (reactive qt) (only (shotgun-demo) offline?)
        (demo-source) (demo-checks)
        (only PySide6.QtCore Qt))

(define (arg? key) (member key (cdr (command-line))))

(define (example-page name title hint file)
  (define path (string-append file ".scm"))
  (define scheme (read-example-file path))
  (define python (read-example-file (string-append file ".py")))
  (define session (Session (make-dict "__name__" file)))
  (define view #f)
  ;; Capture the application's widget instead of starting a second event loop.
  (parameterize ((present-ui (lambda (widget) (set! view widget))))
    (.run session scheme path))
  (let* ((panel (column (properties (class "card") (margins 12)) view))
         (content (row (properties (spacing 20)) (source-view scheme python) panel)))
    (unless (equal? name "basic-page")
      (.setStretch (.layout content) 0 3)
      (.setStretch (.layout content) 1 2)
      (.addStretch (.layout panel) 1))
    (column (properties (objectName name) (margins '(24 20 24 20)) (spacing 16))
      (label title (properties (class "heading")))
      (label hint (properties (class "section") (wordWrap #t)))
      content)))

(define-reactive page 0)

(define (sidebar)
  (define (tab title name index)
    (button title
      (properties (class "nav") (objectName name)
        (checkable #t) (autoExclusive #t) (checked (= page index)))
      (on clicked () (set! page index))))
  (define panel
    (column (properties (objectName "sidebar") (margins '(12 22 12 18))
              (spacing 6) (minimumWidth 172) (maximumWidth 172))
      (label "Shotgun Demo" (properties (class "brand")))
      (label "DEMOS" (properties (class "eyebrow")))
      (tab "Basic Usage" "basic-tab" 0)
      (tab "Async/Await" "async-tab" 1)
      (tab "Writing Data" "writing-tab" 2)
      (tab "Batch Writes" "batch-tab" 3)
      (label (if offline? "●   Offline" "●   Live · read only")
        (properties (class "mode")))))
  (.insertStretch (.layout panel) 6 1)
  panel)

(define (build-window)
  (define pages
    (stack (properties (objectName "demo-pages"))
      (selection page)
      (example-page "basic-page" "Basic Usage"
        "Run the query, then select an in-progress task to see its details." "tasks")
      (example-page "async-page" "Async/Await"
        "Run the query, then click Add one while you wait." "async_tasks")
      (example-page "writing-page" "Writing Data"
        "Choose a new status, then save. Changes stay in the demo." "write_task")
      (example-page "batch-page" "Batch Writes"
        "Run three changes in one transaction. All changes stay in the demo." "batch_tasks")))
  (define root
    (row (properties (margins 0) (spacing 0) (objectName "shotgun-demo")
           (windowTitle "Shotgun Demo") (styleSheet (qss "shotgun-demo.qss")))
      (sidebar)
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
