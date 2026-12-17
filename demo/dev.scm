;; Backward-compatible alias. New invocations should use main.scm directly.
(import (scheme base) (scheme process-context) (only ocotillo run))
(run "main.scm" (list->vector (cdr (command-line))))
