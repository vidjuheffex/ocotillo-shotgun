(import (scheme base)
        (prefix (shotgun) sg:)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client))

(define sg (make-local-client))

(define-reactive attachment #f)
(define-reactive review "")

(application
  (column
    (button "Upload review.txt"
      (on clicked ()
        (set! attachment (sg:upload! sg 'Version 7 "review.txt"))
        (set! review "")))
    (label (if attachment
               (sg:attachment-url sg attachment)
               "No attachment yet"))
    (button "Download review"
      (properties (enabled (sg:entity? attachment)))
      (on clicked ()
        (set! review (utf8->string (sg:download sg attachment)))))
    (text-area review (properties (readOnly #t)))))
