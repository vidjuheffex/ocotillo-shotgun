;; These reads request extra fields independently for each returned type.
(define (fields kind . names)
  (cons 'fields (cons kind names)))

(define (min-id id) (list 'min-id id))
(define (max-id id) (list 'max-id id))

(define (activity-options clauses stream?)
  (define options (make-dict))
  (define selections (make-dict))
  (define (name value)
    (unless (nonempty? (key-name value))
      (error "fields: expected a nonempty symbol or string"))
    (str (key-name value)))
  (define (add-clause! clause)
    (unless (and (pair? clause) (list? clause))
      (error "Shotgun: expected a fields or activity clause"))
    (cond
      ((eq? (car clause) 'fields)
       (unless (>= (length clause) 3)
         (error "fields: expected an entity type and at least one field"))
       (let ((kind (name (cadr clause))))
         (when (dict-exists? selections kind)
           (error "fields: duplicate entity type" kind))
         (dict-set! selections kind (list->python-list (map name (cddr clause))))))
      ((not stream?) (error "note-thread: expected a fields clause"))
      (else
       (let ((key (case (car clause)
                    ((min-id) "min_id")
                    ((max-id) "max_id")
                    ((limit) "limit")
                    (else (error "activity-stream: unsupported clause" (car clause))))))
         (unless (and (= (length clause) 2) (exact-integer? (cadr clause))
                      (>= (cadr clause) 0))
           (error "activity-stream: expected a nonnegative exact integer" key))
         (when (dict-exists? options key)
           (error "activity-stream: duplicate option" key))
         (dict-set! options key (cadr clause))))))
  (for-each add-clause! clauses)
  (unless (null? (dict-keys selections))
    (dict-set! options "entity_fields" selections))
  options)

(define (note-thread sg note . clauses)
  (let* ((site (client-site sg))
         (id (entity-id (known-target site 'Note note)))
         (records (apply/kw (sdk-method sg 'note_thread_read) id (activity-options clauses #f))))
    (map (lambda (record) (read-entity site record)) (vector->list records))))

;; An update ID is a stream position. Only its linked records are entities.
(define-class (<activity-update> data) (object)
  (constructor make-activity-update)
  (predicate activity-update?)
  (prefix "activity-update-")
  (ivars (public immutable fields data))
  (methods
    (__call__ (key . fallback) (result-ref "activity update" fields key fallback))))

(define-class (<activity-stream> data) (object)
  (constructor make-activity-stream)
  (predicate activity-stream?)
  (prefix "activity-stream-")
  (ivars (public immutable fields data))
  (methods
    (__call__ (key . fallback) (result-ref "activity stream" fields key fallback))))

(define (read-activity site record)
  (define (decode data stream?)
    (let ((result (make-hash-table)))
      (for-each
        (lambda (key)
          (let ((value (dict-ref data key)))
            (hash-table-set! result key
              (if (and stream? (string=? key "updates"))
                  (map (lambda (item) (make-activity-update (decode item #f)))
                       (vector->list value))
                  (read-value site value)))))
        (dict-keys data))
      result))
  (make-activity-stream (decode record #t)))

(define (activity-stream sg target . args)
  (let ((site (client-site sg)))
    (with-target site target args
      (lambda (record . clauses)
        (read-activity site
          (apply/kw (sdk-method sg 'activity_stream_read)
                    (symbol->string (entity-type record)) (entity-id record)
                    (activity-options clauses #t)))))))
