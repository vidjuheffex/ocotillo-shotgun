;; Copyable Scheme and Python examples for each demo.
(define-library (demo-source)
  (export source-view demo-path read-example-file load-example)
  (import (scheme base) (scheme eval) (scheme load) (ocotillo python)
          (only (srfi 152) string-prefix?)
          (only (ocotillo classes) define-class)
          (only PySide6.QtCore QRegularExpression)
          (only PySide6.QtGui QColor QSyntaxHighlighter)
          (only PySide6.QtWidgets QPlainTextEdit QWidget)
          (only (reactive qt) tabs widget properties with-painter)
          (only builtins str)
          (only ocotillo_reactive_qt qss_directory))
  (begin
    ;; Resolve files beside this library even in the live host.
    (define demo-root (qss_directory))
    (define (demo-path name)
      (str (.joinpath demo-root name)))

    (define (read-example-file name)
      (.read_text (.joinpath demo-root name) "utf-8"))

    ;; Each tab has its own definitions and shares the viewer's Qt libraries.
    (define (load-example name)
      (define env (environment))
      (load (demo-path (string-append name ".scm")) env)
      env)

    ;; Scan each line once so a semicolon in a string stays in the string.
    ;; Match positions from Qt are already in the units setFormat expects.
    (define scheme-tokens
      (QRegularExpression
        ";.*|\"(?:\\\\.|[^\"\\\\])*\"|'[\\w-]+|#[tf]|\\b\\d+\\b|\\bsg:[\\w!?-]*|(?<=\\()[^\\s()]+"))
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
                ((string-prefix? "sg:" token) accent)
                ((member token '("async" "await")) accent)
                ((member token '("import" "define" "define-reactive" "define-computed"
                                 "and" "lambda" "cond" "else" "if" "set!" "on"
                                 "guard" "or" "not" "unless")) keyword)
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
                ((member token '("async" "await" "update")) accent)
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

    (define (code-pane name language source tokens color)
      (let ((editor (widget (QPlainTextEdit)
                      (properties (objectName name) (readOnly #t)
                        (accessibleName language) (plainText source)))))
        (number-lines! editor)
        (.rehighlight (make-source-highlighter (.document editor) tokens color))
        editor))

    (define (source-view scheme python)
      (tabs (properties (objectName "source-languages") (accessibleName "Example language"))
        ("Scheme" (code-pane "scheme-source" "Scheme example" scheme scheme-tokens scheme-color))
        ("Python" (code-pane "python-source" "Python example" python python-tokens python-color))))))
