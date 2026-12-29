(import (scheme base)
        (prefix (shotgun) sg:)
        (only (srfi 152) string-join)
        (reactive) (reactive qt)
        (only (shotgun-demo) sg))

(define-reactive note-id 123)
(define-reactive discussion "")

(define (entry-text entry)
  (case (sg:entity-type entry)
    ((Note) (string-append (entry 'subject) "\n" (entry 'content)))
    ((Reply) (string-append (sg:entity-display-name (entry 'user) "Reply")
                            "\n" (entry 'content)))
    ((Attachment) (string-append "Attachment · " (entry 'filename)))))

(define-reactive state 'ready)
(define-computed busy? (eq? state 'loading))

(define (read-thread!)
  (define id note-id)
  (set! state 'loading)
  (guard (err (else (set! state 'failed)))
    (let ((thread
            (await
              (async
                (sg:note-thread sg id
                  (sg:fields 'Note 'subject)
                  (sg:fields 'Attachment 'filename))))))
      (set! discussion (string-join (map entry-text thread) "\n\n")))
    (set! state 'ready)))

(application
  (column
    (form ("Note ID" (spin-box note-id
                       (properties (enabled (not busy?)) (minimum 1) (maximum 2147483647)))))
    (button "Read thread"
      (properties (enabled (not busy?)))
      (on clicked () (read-thread!)))
    (label (case state
             ((loading) "Loading…")
             ((failed) "Request failed. Try again.")
             (else "")))
    (text-area discussion (properties (readOnly #t)))))
