;; Entry-point dispatcher. Keep this file small: Reactive watches app.scm,
;; so its live host never recursively relaunches this dispatcher.
(import (scheme base) (scheme process-context)
        (only ocotillo run)
        (only (reactive qt live) open-live-window)
        (only (ocotillo python) dot-syntax)
        (only PySide6.QtWidgets QApplication))

(define arguments (cdr (command-line)))
(define dev? (or (and (pair? arguments) (equal? (car arguments) "--dev"))
                 (equal? (get-environment-variable "SHOTGRID_PULSE_DEV") "1")))
(define forwarded
  (if (and (pair? arguments) (equal? (car arguments) "--dev"))
      (cdr arguments)
      arguments))

(if dev?
    ;; The live host owns the top-level window across view rebuilds.
    (let ((window (apply open-live-window "app.scm" "--live-host" forwarded)))
      (.showMaximized window)
      (let ((status (.exec (QApplication.instance))))
        (.close window)
        (exit status)))
  (run "app.scm" (list->vector forwarded)))
