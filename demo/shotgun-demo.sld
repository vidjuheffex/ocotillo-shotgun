;; Shared client and sample Tasks for the viewer and standalone examples.
(define-library (shotgun-demo)
  (export offline? sg initial-task obsolete-task)
  (import (scheme base) (scheme process-context)
          (only (ocotillo shotgun) dict->entity Shotgun)
          (only demo_client DemoClient initial_task obsolete_task))
  (begin
    (define (arg? flag) (member flag (cdr (command-line))))
    (define offline?
      (or (arg? "--offline") (arg? "--check") (arg? "--smoke") (not (arg? "--live"))))
    (define sg (if offline? (DemoClient) (DemoClient (lambda () (Shotgun)))))
    (define initial-task (dict->entity initial_task))
    (define obsolete-task (dict->entity obsolete_task))))
