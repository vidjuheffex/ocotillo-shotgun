(import (scheme base)
        (prefix (ocotillo shotgun) sg:)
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

(define (read-thread!)
  (define thread
    (sg:note-thread sg note-id
      (sg:fields 'Note 'subject)
      (sg:fields 'Attachment 'filename)))
  (set! discussion (string-join (map entry-text thread) "\n\n")))

(application
  (column
    (form ("Note ID" (spin-box note-id
                       (properties (minimum 1) (maximum 2147483647)))))
    (button "Read thread" (on clicked () (read-thread!)))
    (text-area discussion (properties (readOnly #t)))))
