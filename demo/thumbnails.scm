(import (scheme base)
        (prefix (shotgun) sg:)
        (only (ocotillo python) dot-syntax)
        (only PySide6.QtGui QPixmap)
        (reactive) (reactive qt)
        (only (shotgun-demo) make-local-client))

(define sg (make-local-client))

(define version (sg:entity 'Version 7))
(define shot (sg:entity 'Shot 1))
(define path "../docs/assets/logo.png")
(define-reactive poster "")
(define-reactive shared "")

(define (preview attachment)
  (define pixmap (QPixmap))
  (.loadFromData pixmap (sg:download sg attachment))
  (.scaledToWidth pixmap 120))

(application
  (column
    (button "Upload Version thumbnail"
      (on clicked ()
        (set! poster
          (preview (sg:upload-thumbnail! sg version path)))))
    (image poster (properties (minimumHeight 140)))
    (button "Share with Shot"
      (properties (enabled (not (string? poster))))
      (on clicked ()
        (set! shared
          (preview (sg:share-thumbnail! sg (list shot) version)))))
    (image shared (properties (minimumHeight 140)))))
