;; Copyable Scheme and Python examples for each demo.
(define-library (pulse-source)
  (export source-view async-source-view writing-source-view)
  (import (scheme base) (ocotillo python)
          (only (ocotillo classes) define-class)
          (only PySide6.QtCore QRegularExpression)
          (only PySide6.QtGui QColor QSyntaxHighlighter)
          (only PySide6.QtWidgets QPlainTextEdit QWidget)
          (only (reactive qt) tabs widget properties with-painter)
          (only builtins str)
          (only ocotillo_reactive_qt qss_directory)
          (only (pulse) query-template))
  (begin
    (define (scheme-example status)
      (string-append
        "(import (scheme base) (ocotillo shotgun)\n"
        "        (rename (only (scheme list) find) (find list-find))\n"
        "        (only (srfi 152) string-join)\n"
        "        (only (ocotillo python) is-a? dot-syntax)\n"
        "        (only datetime date)\n"
        "        (reactive) (reactive qt) (reactive qt table))\n\n"
        "(define sg (Shotgun))\n"
        "(define-reactive tasks '())\n"
        "(define-reactive selected-id #f)\n\n"
        ";; Request up to 20 tasks, newest updates first.\n"
        (query-template status) "\n\n"
        ";; Look up the selected ID in the latest results.\n"
        "(define-computed selected-task\n"
        "  (and selected-id\n"
        "       (list-find (lambda (task)\n"
        "                    (= (entity-id task) selected-id))\n"
        "                  tasks)))\n"
        "\n"
        ";; Show the linked name or fall back to its code.\n"
        "(define (link-name link)\n"
        "  (if (entity? link)\n"
        "      (link 'name (link 'code \"—\"))\n"
        "      \"—\"))\n\n"
        ";; Format linked people and dates for the detail card.\n"
        "(define (text value)\n"
        "  (cond ((string? value) value)\n"
        "        ((pair? value)\n"
        "         (string-join (map link-name value) \", \"))\n"
        "        ((is-a? value date)\n"
        "         (substring (.isoformat value) 0 10))\n"
        "        (else \"—\")))\n"
        "\n"
        "(application\n"
        "  (column\n"
        "    ;; Each click replaces the list of tasks.\n"
        "    (button \"Run query\"\n"
        "      (on clicked ()\n"
        "        (set! tasks (find sg task-query))))\n\n"
        "    ;; Keep each row tied to its Task ID when sorting.\n"
        "    (table-view\n"
        "      (rows tasks)\n"
        "      (key entity-id)\n"
        "      (selection selected-id)\n"
        "      (column \"Task\" (value (task) (task 'content)))\n"
        "      (column \"Status\"\n"
        "        (value (task) (task 'sg_status_list)))\n"
        "      (column \"Project\"\n"
        "        (value (task) (link-name (task 'project #f))))\n"
        "      (column \"Shot / Asset\"\n"
        "        (value (task) (link-name (task 'entity #f)))))\n"
        "\n"
        "    ;; The labels follow both selection and query changes.\n"
        "    (label \"Selected task\")\n"
        "    (label\n"
        "      (if selected-task\n"
        "          (string-append\n"
        "            (text (selected-task 'content #f)) \" · Task #\"\n"
        "            (number->string selected-id))\n"
        "          \"Click a result to see its details here.\"))\n"
        "    (label\n"
        "      (if selected-task\n"
        "          (string-append\n"
        "            (link-name (selected-task 'project #f)) \" / \"\n"
        "            (link-name (selected-task 'entity #f))\n"
        "            \" · Status \"\n"
        "            (text (selected-task 'sg_status_list #f))\n"
        "            \"\\nAssignees \"\n"
        "            (text (selected-task 'task_assignees #f))\n"
        "            \" · Due \"\n"
        "            (text (selected-task 'due_date #f))\n"
        "            \" · Updated \"\n"
        "            (text (selected-task 'updated_at #f)))\n"
        "          \"\")\n"
        "      (properties (wordWrap #t)))))"))

    ;; Resolve the example beside this library even in the live host.
    ;; Read the examples as text. The interactive controls live in app.scm.
    (define (read-example-file name)
      (.read_text (.joinpath (qss_directory) name) "utf-8"))
    (define python-source (read-example-file "tasks.py"))
    (define async-python-source (read-example-file "async_tasks.py"))
    (define (python-example status)
      (if (string=? status "Any") python-source
          (.replace python-source "filters=[]"
            (str (string-append "filters=[[\"sg_status_list\", \"is\", \"" status "\"]]")))))

    ;; Scan each line once so a semicolon in a string stays in the string.
    ;; Match positions from Qt are already in the units setFormat expects.
    (define scheme-tokens
      (QRegularExpression
        ";.*|\"(?:\\\\.|[^\"\\\\])*\"|'[\\w-]+|#[tf]|\\b\\d+\\b|(?<=\\()[^\\s()]+"))
    (define python-tokens
      (QRegularExpression
        "#.*|f?\"(?:\\\\.|[^\"\\\\])*\"|'[^']*'|\\b\\w+\\b"))
    (define comment (QColor "#8ddbb6"))
    (define literal (QColor "#ffc990"))
    (define field (QColor "#86d7ff"))
    (define keyword (QColor "#d2adff"))
    (define accent (QColor "#64e7fc"))
    (define (scheme-color token)
      (case (string-ref token 0)
        ((#\;) comment)
        ((#\') field)
        ((#\" #\#) literal)
        (else
          (cond ((string->number token) literal)
                ((member token '("async" "await" "update!")) accent)
                ((member token '("import" "define" "define-reactive" "define-computed"
                                 "and" "lambda" "cond" "else" "if" "set!" "on")) keyword)
                (else #f)))))

    (define (python-color token)
      (case (string-ref token 0)
        ((#\#) comment)
        ((#\" #\') literal)
        (else
          (cond ((or (string->number token)
                     (and (> (string-length token) 1) (char=? (string-ref token 1) #\"))
                     (member token '("True" "False" "None"))) literal)
                ((member token '("import" "from" "as" "def" "return" "if" "else"
                                 "for" "in" "and" "or" "not" "with" "is" "try" "except" "lambda" "class" "global")) keyword)
                ((member token '("QThreadPool" "QTimer" "update")) accent)
                ((member token '("task_query" "tasks" "task" "sg" "table" "detail")) field)
                (else #f)))))

    (define-class (source-highlighter doc pattern palette) (QSyntaxHighlighter doc)
      (ivars (private tokens pattern) (private color palette))
      (methods
        (highlightBlock (line)
          (let ((matches (.globalMatch tokens line)))
            (let loop ()
              (when (.hasNext matches)
                (let* ((hit (.next matches)) (ink (color (.captured hit))))
                  (when ink (.setFormat self (.capturedStart hit) (.capturedLength hit) ink)))
                (loop))))
          None)))

    ;; Paint beside the viewport. Block positions account for wrapped lines
    ;; and partial scrolling, and the document remains plain, copyable code.
    (define-class (line-numbers editor) (QWidget editor)
      (ivars (private source editor))
      (methods
        (paintEvent (event)
          (let ((metrics (.fontMetrics source))
                (offset (.contentOffset source)))
            (with-painter (pen self)
              (.setFont pen (.font source))
              (.setPen pen (QColor "#8195b6"))
              (let loop ((block (.firstVisibleBlock source)))
                (when (.isValid block)
                  (let* ((rect (.translated (.blockBoundingGeometry source block) offset))
                         (y (.y (.toPoint (.topLeft rect)))))
                    (when (< y (.height self))
                      (let ((n (str (+ 1 (.blockNumber block)))))
                        (.drawText pen (- (.width self) (.horizontalAdvance metrics n) 10)
                                   (+ y (.ascent metrics)) n))
                      (loop (.next block))))))))
          None)))

    (define (number-lines! editor)
      (let ((gutter (make-line-numbers editor))
            (width 38))
        (define (refresh . ignored)
          (let ((area (.geometry (.viewport editor))))
            (.setGeometry gutter (- (.x area) width) (.y area) width (.height area))
            (.update gutter)))
        (.setObjectName gutter "line-numbers")
        (.setViewportMargins editor width 0 0 0)
        (.connect editor.updateRequest refresh)
        (refresh)))

    (define (code-pane name language read-example tokens color)
      (let ((editor (widget (QPlainTextEdit)
                      (properties (objectName name) (readOnly #t)
                        (accessibleName language) (plainText (read-example))))))
        (number-lines! editor)
        (.rehighlight (make-source-highlighter (.document editor) tokens color))
        editor))

    (define (async-example)
      (string-append
        "(import (scheme base) (ocotillo shotgun)\n"
        "        (reactive) (reactive qt))\n"
        "\n"
        "(define sg (Shotgun))\n"
        "(define task-query\n"
        "  (query 'Task (select 'id) (limit 20)))\n"
        "\n"
        "(define-reactive tasks '())\n"
        "(define-reactive clicks 0)\n"
        "\n"
        "(application\n"
        "  (column\n"
        "    (label \"Tasks returned\")\n"
        "    (button \"Run query\"\n"
        "      (on clicked ()\n"
        "        ;; Start the query in the background.\n"
        "        (define pending (async (find sg task-query)))\n"
        "        ;; Only this handler waits for the result.\n"
        "        (set! tasks (await pending))))\n"
        "    (label (number->string (length tasks)))\n"
        "\n"
        "    ;; Qt can handle these clicks while we wait.\n"
        "    (label \"Clicks\")\n"
        "    (button \"Add one\"\n"
        "      (on clicked ()\n"
        "        (set! clicks (+ clicks 1))))\n"
        "    (label (number->string clicks))))"))

    (define (comparison scheme-name python-name read-scheme read-python-example)
      (tabs (properties (objectName "source-languages") (accessibleName "Example language"))
        ("Scheme" (code-pane scheme-name "Scheme example" read-scheme scheme-tokens scheme-color))
        ("Python" (code-pane python-name "Python example" read-python-example python-tokens python-color))))

    (define (async-source-view)
      (comparison "async-source" "async-python-source"
        async-example (lambda () async-python-source)))

    (define (writing-source-view)
      (comparison "writing-source" "writing-python-source"
        (lambda () (read-example-file "write_task.scm"))
        (lambda () (read-example-file "write_task.py"))))

    (define (source-view read-status)
      (comparison "query-source" "python-source"
        (lambda () (scheme-example (read-status)))
        (lambda () (python-example (read-status)))))))
