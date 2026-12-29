;; Schema objects carry the same site identity as the client's entities.
;; The field name identifies the column. The "name" property is its label.
(define-class (<field> server kind key metadata) (object)
  (constructor make-field)
  (predicate field?)
  (prefix "field-")
  (ivars (public immutable site server)
         (public immutable entity-type kind)
         (public immutable name key)
         (public immutable attributes metadata))
  (methods
    (__call__ (property . fallback)
      (when (> (length fallback) 1)
        (error "field: expected at most one default"))
      (let* ((name (field-key property))
             (entry (dict-ref/default attributes name #f)))
        (cond (entry (property-value site name entry))
              ((pair? fallback) (car fallback))
              (else (error "field: missing property" property)))))))

(define (property-value site name entry)
  (let ((value (dict-ref entry "value")))
    (cond ((and (member name '("data_type" "entity_type")) (string? value))
           (string->symbol value))
          ((and (string=? name "display_values") (dict? value))
           (map (lambda (code) (cons code (dict-ref value code))) (dict-keys value)))
          (else (read-value site value)))))

(define (field-property-editable? field property)
  (let ((entry (dict-ref/default (field-attributes field) (field-key property) #f)))
    (and entry (dict-ref/default entry "editable" #f))))

(define (schema-name value)
  (let ((name (key-name value)))
    (unless (nonempty? name)
      (error "schema: expected a nonempty symbol or string" value))
    (str name)))

(define (schema-project sg projects)
  (when (> (length projects) 1)
    (error "schema: expected one optional Project entity or ID"))
  (and (pair? projects)
       (python-link (known-target (client-site sg) 'Project (car projects)))))

;; Keep the SDK's value/editable pairs intact while exposing both levels
;; of field properties through the same lookup.
(define (read-field site kind name record)
  (let ((attributes (dict-copy record)))
    (when (dict-exists? attributes "properties")
      (let ((nested (dict-ref attributes "properties")))
        (dict-delete! attributes "properties")
        (dict-update! attributes nested)))
    (make-field site (string->symbol kind) (string->symbol name) attributes)))

(define (schema-entities sg . projects)
  (define (describe record)
    (map (lambda (key)
           (cons (string->symbol key) (dict-ref (dict-ref record key) "value")))
         (dict-keys record)))
  (let* ((project (schema-project sg projects))
         (result (if project
                     (call/kw (sdk-method sg 'schema_entity_read) (project_entity project))
                     ((sdk-method sg 'schema_entity_read)))))
    (map (lambda (kind) (cons (string->symbol kind) (describe (dict-ref result kind))))
         (dict-keys result))))

(define (read-fields site kind records)
  (map (lambda (name) (read-field site kind name (dict-ref records name)))
       (dict-keys records)))

(define (schema-fields sg entity-type . projects)
  (let ((kind (schema-name entity-type))
        (project (schema-project sg projects)))
    (read-fields (client-site sg) kind
      (if project
          (call/kw (sdk-method sg 'schema_field_read) kind (project_entity project))
          ((sdk-method sg 'schema_field_read) kind)))))

(define (schema-field sg entity-type field . projects)
  (let* ((kind (schema-name entity-type))
         (name (schema-name field))
         (project (schema-project sg projects))
         (result (if project
                     (call/kw (sdk-method sg 'schema_field_read) kind name (project_entity project))
                     ((sdk-method sg 'schema_field_read) kind name))))
    (and (dict-exists? result name)
         (read-field (client-site sg) kind name (dict-ref result name)))))

;; Full schema lookups close over local data. No accessor calls the SDK.
(define (schema sg . projects)
  (let* ((site (client-site sg))
         (project (schema-project sg projects))
         (records (if project
                      (call/kw (sdk-method sg 'schema_read) (project_entity project))
                      ((sdk-method sg 'schema_read)))))
    (lambda (entity-type)
      (let* ((kind (schema-name entity-type))
             (fields (dict-ref records kind)))
        (lambda (field)
          (let ((name (schema-name field)))
            (read-field site kind name (dict-ref fields name))))))))

(define (check-schema-field sg field)
  (unless (field? field)
    (error "schema: expected a field"))
  (let ((site (client-site sg)))
    (when (and site (field-site field) (not (equal? site (field-site field))))
      (error "schema: field belongs to a different site"))))

;; The SDK returns only the generated internal name. Keep the known
;; identity, display name and type without fetching server defaults.
(define (create-field! sg entity-type data-type display-name . options)
  (unless (and (nonempty? display-name) (<= (length options) 1))
    (error "create-field!: expected a display name and optional properties"))
  (let* ((site (client-site sg))
         (kind (schema-name entity-type))
         (type (schema-name data-type))
         (label (str display-name))
         (properties (and (pair? options) (write-data site (car options) #f))))
    (when (and properties (dict-exists? properties "name"))
      (error "create-field!: name is already supplied as the display name"))
    (when (and properties (dict-exists? properties "visible"))
      (error "create-field!: set visibility with update-field! and a Project"))
    (let ((name (if properties
                    ((sdk-method sg 'schema_field_create) kind type label properties)
                    ((sdk-method sg 'schema_field_create) kind type label))))
      (make-field site (string->symbol kind) (string->symbol name)
        (make-dict "name" (make-dict "value" label)
                   "entity_type" (make-dict "value" kind)
                   "data_type" (make-dict "value" type))))))

(define (update-field! sg field properties . projects)
  (check-schema-field sg field)
  (let ((kind (symbol->string (field-entity-type field)))
        (name (symbol->string (field-name field)))
        (data (write-data (client-site sg) properties #f))
        (project (schema-project sg projects)))
    (when (dict-exists? data "visible")
      (unless project
        (error "update-field!: visible requires an explicit Project"))
      (unless (boolean? (dict-ref data "visible"))
        (error "update-field!: visible must be a boolean")))
    (if project
        (call/kw (sdk-method sg 'schema_field_update) kind name data (project_entity project))
        ((sdk-method sg 'schema_field_update) kind name data))))

(define (delete-field! sg field)
  (check-schema-field sg field)
  ((sdk-method sg 'schema_field_delete) (symbol->string (field-entity-type field))
                           (symbol->string (field-name field))))
