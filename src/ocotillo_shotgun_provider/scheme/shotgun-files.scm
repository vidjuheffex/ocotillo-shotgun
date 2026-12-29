;; Uploads and thumbnail operations return Attachment IDs. Keep identity
;; and site without a follow-up read for the server's attachment metadata.
(define (attachment-reference site id)
  (checked-entity site 'Attachment id #f))

(define (file-path path)
  (unless (nonempty? path)
    (error "Shotgun file: expected a nonempty path"))
  (str path))

(define (upload-option name value)
  (cond
    ((string=? name "field_name")
     (let ((field (key-name value)))
       (unless (nonempty? field)
         (error "upload!: expected a nonempty field name"))
       (str field)))
    ((string=? name "display_name")
     (unless (nonempty? value)
       (error "upload!: expected a display name"))
     (str value))
    ((string=? name "tag_list")
     (unless (list? value)
       (error "upload!: tag_list must be a list of strings"))
     (for-each
       (lambda (tag)
         (unless (and (nonempty? tag) (not (string-contains tag ",")))
           (error "upload!: expected a nonempty tag without commas")))
       value)
     (str (string-join value ",")))
    ((string=? name "filmstrip_thumbnail")
     (unless (boolean? value)
       (error "share-thumbnail!: filmstrip_thumbnail must be a boolean"))
     value)
    (else value)))  ;; The SDK validates the Python datetime for created_at.

(define upload-metadata '("display_name" "tag_list" "created_at"))

(define (upload-options options allowed)
  (when (> (length options) 1)
    (error "Shotgun upload: expected one optional association list"))
  (let ((result (make-dict)))
    (unless (null? options)
      (for-each
        (lambda (entry)
          (dict-set! result (car entry) (upload-option (car entry) (cdr entry))))
        (normalize-options (car options) allowed)))
    result))

(define (upload-file! sg method target args)
  (let* ((site (client-site sg))
         (allowed (if (eq? method 'upload)
                      (cons "field_name" upload-metadata)
                      upload-metadata)))
    (with-target site target args
      (lambda (record path . options)
        (attachment-reference site
          (apply/kw (sdk-method sg method)
                    (symbol->string (entity-type record)) (entity-id record)
                    (file-path path) (upload-options options allowed)))))))

(define (upload! sg target . args)
  (upload-file! sg 'upload target args))

(define (upload-thumbnail! sg target . args)
  (upload-file! sg 'upload_thumbnail target args))

(define (upload-filmstrip! sg target . args)
  (upload-file! sg 'upload_filmstrip_thumbnail target args))

;; The SDK prefers a loaded URL over a URL constructed from the ID. Some
;; File/Link fields have a URL but no identity and pass through as dicts.
(define (download-source sg source)
  (if (and (dict? source) (nonempty? (dict-ref/default source "url" #f)))
      source
      (let ((attachment (known-target (client-site sg) 'Attachment source)))
        (if (nonempty? (attachment 'url #f))
            (entity->dict attachment)
            (python-link attachment)))))

(define (attachment-url sg attachment)
  ((sdk-method sg 'get_attachment_download_url) (download-source sg attachment)))

(define (download sg attachment)
  (bytearray ((sdk-method sg 'download_attachment) (download-source sg attachment))))

(define (download! sg attachment path)
  (call/kw (sdk-method sg 'download_attachment) (download-source sg attachment)
           (file_path (file-path path))))

(define (share-thumbnail! sg targets source . options)
  (define site (client-site sg))
  (define (link record)
    (check-entity-site site record)
    (python-link record))
  (unless (and (list? targets) (pair? targets))
    (error "share-thumbnail!: expected a nonempty list of entities"))
  ;; A path can only be followed by an options alist. A type takes an ID.
  (let ((keywords
          (if (and (string? source) (or (null? options) (list? (car options))))
              (let ((result (upload-options options (cons "filmstrip_thumbnail" upload-metadata))))
                (dict-set! result "thumbnail_path" (file-path source))
                result)
              (with-target site source options
                (lambda (record . opts)
                  (let ((result (upload-options opts '("filmstrip_thumbnail"))))
                    (dict-set! result "source_entity" (python-link record))
                    result))))))
    ;; The SDK pops its first target when uploading a local file.
    (let ((id (apply/kw (sdk-method sg 'share_thumbnail) (list->python-list (map link targets)) keywords)))
      ;; The SDK returns None when sharing clears the thumbnail.
      (and (not (none? id)) (attachment-reference site id)))))
