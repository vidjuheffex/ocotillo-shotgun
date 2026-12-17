(define-library (ocotillo shotgun)
  (import (scheme base)
          (scheme process-context)
          (ocotillo python)
          (only (ocotillo classes) define-class)
          (only builtins object str)
          (rename (only ocotillo_shotgun_provider.client configured_shotgun)
                  (configured_shotgun python-shotgun))
          (only dotenv load_dotenv)
          (only (srfi 69) make-hash-table hash-table-set! hash-table-ref hash-table-walk)
          (srfi 177))
  (export where select filter is in all any order asc desc limit query
          entity entity? entity-type entity-id entity-site entity=? entity-reference
          entity-display-name
          compile-filter compile-query find find-one dict->entity entity->dict Shotgun
          create! update! delete! revive!
          create-request update-request delete-request batch!)
  (begin
    ;; Relation shorthand is expanded only inside `where`; ordinary Scheme
    ;; operators remain untouched elsewhere. Values are normal expressions.
    (define-syntax where-field
      (syntax-rules (quote)
        ((_ (quote field)) 'field)
        ((_ field) 'field)))

    (define-syntax where-filter
      (syntax-rules (and or = != contains not-contains in not-in < >)
        ((_ (and predicate ...)) (all (where-filter predicate) ...))
        ((_ (or predicate ...)) (any (where-filter predicate) ...))
        ((_ (= field value)) (is (where-field field) value))
        ((_ (!= field value))
         (filter (where-field field) "is_not" value))
        ((_ (contains field value))
         (filter (where-field field) "contains" value))
        ((_ (not-contains field value))
         (filter (where-field field) "not_contains" value))
        ((_ (in field values)) (in (where-field field) values))
        ((_ (not-in field values))
         (filter (where-field field) "not_in" values))
        ((_ (< field value))
         (filter (where-field field) "less_than" value))
        ((_ (> field value))
         (filter (where-field field) "greater_than" value))
        ((_ (is field value)) (is field value))
        ((_ (filter field relation value))
         (filter field relation value))
        ((_ (all predicate ...)) (all (where-filter predicate) ...))
        ((_ (any predicate ...)) (any (where-filter predicate) ...))
        ;; The generic rule also handles unbound relation identifiers, which
        ;; some Scheme-to-Python front ends do not compare as syntax literals.
        ((_ (relation field value))
         (where-relation 'relation (where-field field) value))
        ((_ expression) expression)))

    (define (where-relation relation field value)
      (case relation
        ((!=) (filter field "is_not" value))
        ((contains) (filter field "contains" value))
        ((not-contains) (filter field "not_contains" value))
        ((in) (in field value))
        ((not-in) (filter field "not_in" value))
        ((<) (filter field "less_than" value))
        ((>) (filter field "greater_than" value))
        (else (error "where: unknown relation shorthand" relation))))

    (define-syntax where
      (syntax-rules ()
        ((_ predicate) (list 'where (where-filter predicate)))))

    ;; all/any/is and the generic filter constructor remain available as
    ;; ordinary Scheme procedures and as the backwards-compatible escape hatch.

    (define (select . fields)
      (cons 'select fields))

    ;; General ShotGrid simple-filter relations, with is/in retained as
    ;; convenient spellings for the common operators.
    (define (filter field relation value)
      (if (not (string? relation))
          (error "filter relation must be a string" relation)
          (list 'condition (field-name field) relation value)))

    (define (asc field)
      (list 'sort-spec (field-name field) "asc"))

    (define (desc field)
      (list 'sort-spec (field-name field) "desc"))

    (define (order . specifications)
      (cons 'order specifications))

    (define (limit count)
      (list 'limit count))

    (define (third items)
      (car (cdr (cdr items))))

    (define (fourth items)
      (car (cdr (cdr (cdr items)))))

    (define (field-name field)
      (cond ((symbol? field) (symbol->string field))
            ((string? field) field)
            (else (error "field name must be a symbol or string" field))))

    ;; ShotGrid simple-filter operators are strings in its API payload.
    (define (is field value)
      (filter field "is" value))

    (define (in field values)
      (filter field "in" values))

    ;; References and partial reads share an identity. Keep the field table
    ;; private so callers can use records without importing Python interop.
    ;; The object base exposes __call__ to Ocotillo's procedure dispatch.
    ;; A dotted field path is one literal key. Follow local links by calling
    ;; the returned entity, leaving the second argument for a missing key.
    (define-class (<entity> server kind identifier data) (object)
      (constructor make-entity)
      (predicate entity?)
      (prefix "entity-")
      (ivars (public immutable site server)
             (public immutable type kind)
             (public immutable id identifier)
             (public immutable fields data))
      (methods
        (__call__ (key . fallback)
          (define (missing)
            (if (null? fallback)
                (error "entity: missing entity field" key)
                (car fallback)))
          (when (> (length fallback) 1)
            (error "entity: expected at most one default"))
          (let ((name (field-name key)))
            (cond ((string=? name "type") type)
                  ((string=? name "id") id)
                  (fields (hash-table-ref fields name missing))
                  (else (missing)))))))

    (define (checked-entity site type id fields)
      (let ((name (cond ((symbol? type) (symbol->string type))
                        ((string? type) type)
                        (else (error "entity: type must be a symbol or string")))))
        (if (or (string=? name "") (not (exact-integer? id)) (<= id 0))
            (error "entity: expected a nonempty type and positive exact integer id")
            (make-entity site (string->symbol name) id fields))))

    (define (entity type id)
      (checked-entity #f type id #f))

    ;; Resolve a label from loaded fields only, including partial links.
    (define (entity-display-name record . fallback)
      (define (field key)
        (let ((value (record key #f)))
          (and (string? value) (not (string=? value "")) value)))
      (when (> (length fallback) 1)
        (error "entity-display-name: expected at most one default"))
      (or (and (entity? record)
               (or (field 'name)
                   (field 'code)
                   (and (eq? (entity-type record) 'Task) (field 'content))))
          (and (pair? fallback) (car fallback))))

    (define (entity=? left right)
      (and (equal? (entity-site left) (entity-site right))
           (eq? (entity-type left) (entity-type right))
           (= (entity-id left) (entity-id right))))

    (define (entity-reference record)
      (if (entity? record)
          (make-entity (entity-site record) (entity-type record) (entity-id record) #f)
          (entity (dict-ref record "type") (dict-ref record "id"))))

    ;; Export all loaded fields for Python consumers. Query filters still
    ;; serialize only the entity's identity, even for a fully loaded record.
    (define (entity->dict record)
      (define (convert value)
        (cond ((entity? value) (entity->dict value))
              ((list? value) (list->python-list (map convert value)))
              (else value)))
      (let ((result (make-dict "type" (symbol->string (entity-type record))
                               "id" (entity-id record)))
            (fields (entity-fields record)))
        (when fields
          (hash-table-walk fields
            (lambda (name value) (dict-set! result name (convert value)))))
        result))

    (define (dict->entity record)
      (read-entity #f record))

    ;; Only dictionaries with both identity keys describe linked records.
    ;; Opaque values such as dates and Python None pass through unchanged.
    (define (read-value site value)
      (cond ((and (dict? value) (dict-exists? value "type") (dict-exists? value "id"))
             (read-entity site value))
            ((vector? value)
             (map (lambda (item) (read-value site item)) (vector->list value)))
            (else value)))

    (define (read-entity site record)
      (let* ((fields (make-hash-table))
             (result (checked-entity site (dict-ref record "type")
                                     (dict-ref record "id") fields)))
        (for-each
         (lambda (name)
           (unless (or (string=? name "id") (string=? name "type"))
             (hash-table-set! fields name (read-value site (dict-ref record name)))))
         (dict-keys record))
        result))

    (define (all . filters)
      (cons 'all filters))

    (define (any . filters)
      (cons 'any filters))

    (define (list-filter predicate items)
      (cond ((null? items) '())
            ((predicate (car items))
             (cons (car items) (list-filter predicate (cdr items))))
            (else (list-filter predicate (cdr items)))))

    (define (query entity . clauses)
      (let loop ((remaining clauses) (where-expression '()) (where-seen? #f)
                 (select-seen? #f) (selected-fields '()) (order-specs '())
                 (order-seen? #f) (limit-value 0) (limit-seen? #f))
        (if (null? remaining)
            (if select-seen?
                (list 'shotgrid-query
                      (query-entity-name entity)
                      where-expression
                      (map field-name selected-fields)
                      order-specs limit-value order-seen? limit-seen?)
                (error "query: select clause is required"))
            (let ((clause (car remaining)))
              (if (not (pair? clause))
                  (error "query: expected where, select, order, or limit clause" clause)
                  (case (car clause)
                    ((where)
                     (cond
                      ((or where-seen? (not (= (length clause) 2)))
                       (error "query: expected one where clause" clause))
                      ;; Only an omitted where may compile to unfiltered reads.
                      ((null? (cadr clause))
                       (error "query: where requires a nonempty predicate"))
                      (else
                       (loop (cdr remaining) (cadr clause) #t
                             select-seen? selected-fields order-specs
                             order-seen? limit-value limit-seen?))))
                    ((select)
                     (if select-seen?
                         (error "query: expected one select clause" clause)
                         (loop (cdr remaining) where-expression where-seen?
                               #t (cdr clause) order-specs order-seen?
                               limit-value limit-seen?)))
                    ((order)
                     (if order-seen?
                         (error "query: expected one order clause" clause)
                         (loop (cdr remaining) where-expression where-seen?
                               select-seen? selected-fields (cdr clause) #t
                               limit-value limit-seen?)))
                    ((limit)
                     (if (or limit-seen? (not (= (length clause) 2))
                             (not (integer? (cadr clause))) (< (cadr clause) 0))
                         (error "query: limit must be one nonnegative integer" clause)
                         (loop (cdr remaining) where-expression where-seen?
                               select-seen? selected-fields order-specs
                               order-seen? (cadr clause) #t)))
                    (else
                     (error "query: expected where, select, order, or limit clause" clause))))))))

    ;; An order specification is constructed with (asc field) or (desc field).
    ;; Multiple specs retain their order in ShotGrid's required list-of-dicts.
    (define (compile-order-spec specification)
      (if (not (and (pair? specification)
                    (eq? (car specification) 'sort-spec)
                    (= (length specification) 3)))
          (error "query: order expects asc/desc field specifications" specification)
          (make-dict "field_name" (cadr specification)
                     "direction" (third specification))))

    ;; A missing where clause is represented by the empty filter expression.
    ;; Keep it distinct from a regular condition so compile-query emits [] and
    ;; not a one-element list containing an empty filter list.

    ;; Linked fields and filters carry identity only, even for a loaded record.
    (define (python-link record)
      (make-dict "type" (symbol->string (entity-type record)) "id" (entity-id record)))

    ;; Convert Scheme lists (such as the values of an `in` filter) to SDK lists.
    (define (python-value value)
      (cond ((entity? value) (python-link value))
            ((null? value) (list->python-list '()))
            ((pair? value)
             (list->python-list (map python-value value)))
            (else value)))

    ;; Query entity declarations are names (usually symbols), not linked
    ;; entity values. Convert the latter in filter values only.
    (define (query-entity-name value)
      (if (entity? value)
          (error "query: entity reference cannot be used as entity type")
          (if (symbol? value) (symbol->string value) value)))

    ;; Simple filters are Python lists [field, operator, value]; groups are
    ;; Python dicts containing nested Python filter lists.
    (define (compile-filter filter-expression)
      (if (not (pair? filter-expression))
          (error "compile-filter: expected a filter expression" filter-expression)
          (case (car filter-expression)
            ((condition)
             (if (not (= (length filter-expression) 4))
                 (error "compile-filter: malformed condition" filter-expression)
                 (list->python-list
                  (list (cadr filter-expression)
                        (third filter-expression)
                        (python-value (fourth filter-expression))))))
            ((all any)
             (if (null? (cdr filter-expression))
                 (error "filter group must contain at least one filter" filter-expression)
                 (make-dict
                  "filter_operator"
                  (if (eq? (car filter-expression) 'all) "all" "any")
                  "filters"
                  (list->python-list (map compile-filter (cdr filter-expression))))))
            (else
             (error "unknown filter expression" filter-expression)))))

    ;; Compile into native Python objects for the Shotgun API client. This
    ;; layer deliberately has no transport, authentication, or HTTP behavior.
    (define (compile-query query-expression)
      (if (not (and (pair? query-expression)
                    (eq? (car query-expression) 'shotgrid-query)))
          (error "compile-query: expected a query" query-expression)
          (make-dict
           "entity" (cadr query-expression)
           "filters" (if (null? (third query-expression))
                         (list->python-list '())
                         (list->python-list
                          (list (compile-filter (third query-expression)))))
           "fields" (list->python-list (fourth query-expression))
           "order" (list->python-list
                    (map compile-order-spec (list-ref query-expression 4)))
           "limit" (list-ref query-expression 5)
           "order-specified?" (list-ref query-expression 6)
           "limit-specified?" (list-ref query-expression 7))))

    (define allowed-shotgun-options
      '("url" "script_name" "api_key" "login" "password"
        "auth_token" "session_token" "timeout_secs" "max_rpc_attempts"))

    (define (key-name key)
      (cond ((symbol? key) (symbol->string key))
            ((string? key) key)
            (else #f)))

    ;; Normalize an alist of (symbol-or-string . value) pairs. Do not include
    ;; offending values in diagnostics: options commonly contain credentials.
    (define (normalize-options options)
      (if (not (list? options))
          (error "Shotgun: options must be an association list")
          (let loop ((remaining options) (seen '()) (result '()))
            (if (null? remaining)
                (reverse result)
                (let* ((entry (car remaining))
                       (name (if (pair? entry) (key-name (car entry)) #f)))
                  (if (or (not name) (not (member name allowed-shotgun-options)))
                      (error "Shotgun: unknown or malformed option")
                      (if (member name seen)
                          (error "Shotgun: duplicate option")
                          (loop (cdr remaining) (cons name seen)
                                (cons (cons name (cdr entry)) result)))))))))

    (define (option-value options name)
      (let ((entry (assoc name options)))
        (if entry (cdr entry) #f)))

    (define (nonempty? value)
      (and value (string? value) (not (string=? value ""))))

    (define (environment-options)
      (let ((url (get-environment-variable "SHOTGUN_URL"))
            (script-name (get-environment-variable "SHOTGUN_SCRIPT_NAME"))
            (api-key (get-environment-variable "SHOTGUN_SCRIPT_API_KEY"))
            (login (get-environment-variable "SHOTGUN_LOGIN"))
            (password (get-environment-variable "SHOTGUN_PASSWORD"))
            (auth-token (get-environment-variable "SHOTGUN_AUTH_TOKEN"))
            (session-token (get-environment-variable "SHOTGUN_SESSION_TOKEN")))
        (append (if url (list (cons "url" url)) '())
                (if script-name (list (cons "script_name" script-name)) '())
                (if api-key (list (cons "api_key" api-key)) '())
                (if login (list (cons "login" login)) '())
                (if password (list (cons "password" password)) '())
                (if auth-token (list (cons "auth_token" auth-token)) '())
                (if session-token (list (cons "session_token" session-token)) '()))))

    (define (option-present? options name)
      (if (assoc name options) #t #f))

    (define (merge-options defaults explicit)
      (let loop ((remaining explicit) (merged defaults))
        (if (null? remaining)
            merged
            (let ((entry (car remaining)))
              (loop (cdr remaining)
                    (if (assoc (car entry) merged)
                        (map (lambda (item)
                               (if (string=? (car item) (car entry)) entry item))
                             merged)
                        (append merged (list entry))))))))

    (define (validate-credentials options)
      (let* ((script-name (option-value options "script_name"))
             (api-key (option-value options "api_key"))
             (login (option-value options "login"))
             (password (option-value options "password"))
             (auth-token (option-value options "auth_token"))
             (session-token (option-value options "session_token"))
             (script-any (or (option-present? options "script_name")
                             (option-present? options "api_key")))
             (human-any (or (option-present? options "login")
                            (option-present? options "password")
                            (option-present? options "auth_token")))
             (session-any (option-present? options "session_token")))
        (if (or (and script-any human-any)
                (and script-any session-any)
                (and human-any session-any))
            (error "Shotgun: ambiguous authentication options")
            (cond
             (script-any
              (if (not (and (nonempty? script-name) (nonempty? api-key)))
                  (error "Shotgun: script authentication requires script_name and api_key")))
             (human-any
              (if (not (and (nonempty? login) (nonempty? password)))
                  (error "Shotgun: human authentication requires login and password"))
              (if (and (option-present? options "auth_token")
                       (not (nonempty? auth-token)))
                  (error "Shotgun: auth_token must be nonempty when supplied")))
             (session-any
              (if (not (nonempty? session-token))
                  (error "Shotgun: session_token must be nonempty")))
             (else (error "Shotgun: one complete authentication mode is required"))))))

    (define (python-keyword-dict options)
      (let ((arguments
             (apply append
                    (map (lambda (entry)
                           (list (if (string=? (car entry) "url")
                                     "base_url" (car entry))
                                 (cdr entry)))
                         options))))
        (apply make-dict arguments)))

    ;; (Shotgun) takes defaults from the environment. An explicit options alist
    ;; overrides URL, and explicitly selecting any auth field selects that
    ;; complete auth configuration instead of inheriting environment auth.
    (define (Shotgun . arguments)
      (if (> (length arguments) 1)
          (error "Shotgun: expected zero or one options association list")
          (begin
            ;; Discover .env at construction time, after library import and
            ;; before reading environment options. dotenv defaults to override=False.
            (load_dotenv ".env")
            (let* ((explicit (if (null? arguments) '()
                               (normalize-options (car arguments))))
                 (environment (environment-options))
                 (explicit-auth?
                  (or (option-present? explicit "script_name")
                      (option-present? explicit "api_key")
                      (option-present? explicit "login")
                      (option-present? explicit "password")
                      (option-present? explicit "auth_token")
                      (option-present? explicit "session_token")))
                 (defaults (if explicit-auth?
                               (list-filter (lambda (entry)
                                              (string=? (car entry) "url"))
                                            environment)
                               environment))
                 (options (merge-options defaults explicit))
                 (url (option-value options "url")))
            (if (not (nonempty? url))
                (error "Shotgun: a nonempty url option or SHOTGUN_URL is required"))
            (validate-credentials options)
            ;; apply/kw expands the options mapping into Python keyword
            ;; arguments, including the required base_url constructor option.
            (apply/kw python-shotgun (python-keyword-dict options))))))

    (define (client-site sg)
      (let ((server (attribute-ref/default (attribute-ref/default sg 'config #f)
                                           'server #f)))
        (and (string? server) server)))

    ;; Both reads accept the same query. find_one fixes its own limit at one.
    (define (execute-find sg query-expression one?)
      (let* ((request (compile-query query-expression))
             (kind (dict-ref request "entity"))
             (filters (dict-ref request "filters"))
             (fields (dict-ref request "fields"))
             (options (make-dict))
             (finder (method-ref sg (if one? 'find_one 'find))))
        (when (dict-ref request "order-specified?")
          (dict-set! options "order" (dict-ref request "order")))
        (when (and (not one?) (dict-ref request "limit-specified?"))
          (dict-set! options "limit" (dict-ref request "limit")))
        (if (null? (dict-keys options))
            (finder kind filters fields)
            (apply/kw finder kind filters fields options))))

    (define (find sg query-expression)
      (let* ((site (client-site sg))
             (records (execute-find sg query-expression #f)))
        (map (lambda (record) (read-entity site record)) (vector->list records))))

    (define (find-one sg query-expression)
      (let* ((site (client-site sg))
             (record (execute-find sg query-expression #t)))
        (and (not (none? record)) (read-entity site record))))

    ;; Bare references have no site. Check both targets and linked records
    ;; before discarding their site and loaded fields at the SDK boundary.
    (define (check-write-entity site record)
      (unless (entity? record)
        (error "Shotgun write: expected an entity"))
      (when (and site (entity-site record) (not (equal? site (entity-site record))))
        (error "Shotgun write: entity belongs to a different site")))

    (define (write-data site fields)
      (define (convert value)
        (cond ((entity? value)
               (check-write-entity site value)
               (python-link value))
              ((vector? value) (convert (vector->list value)))
              ((list? value) (list->python-list (map convert value)))
              ((pair? value) (error "Shotgun write: expected a proper list"))
              ((string? value) (str value))
              (else value)))
      (unless (list? fields)
        (error "Shotgun write: expected a field association list"))
      (let ((data (make-dict)))
        (for-each
          (lambda (entry)
            (unless (pair? entry) (error "Shotgun write: expected a field pair"))
            (let ((name (key-name (car entry))))
              (unless (nonempty? name)
                (error "Shotgun write: expected a nonempty field name"))
              (when (member name '("type" "id"))
                (error "Shotgun write: cannot write an identity field" name))
              (when (dict-exists? data name)
                (error "Shotgun write: duplicate field" name))
              (dict-set! data name (convert (cdr entry)))))
          fields)
        data))

    (define (create-type kind)
      (let ((name (key-name kind)))
        (unless (nonempty? name)
          (error "Shotgun write: expected a nonempty entity type"))
        (str name)))

    ;; A write returns the SDK's projection. Do not merge old fields, change
    ;; the input entity, or issue an implicit read on behalf of the caller.
    (define (create! sg kind fields)
      (let ((site (client-site sg)))
        (read-entity site (.create sg (create-type kind) (write-data site fields)))))

    (define (update! sg record fields)
      (let ((site (client-site sg)))
        (check-write-entity site record)
        (read-entity site
          (.update sg (symbol->string (entity-type record)) (entity-id record)
                   (write-data site fields)))))

    (define (delete! sg record)
      (check-write-entity (client-site sg) record)
      (.delete sg (symbol->string (entity-type record)) (entity-id record)))

    (define (revive! sg record)
      (check-write-entity (client-site sg) record)
      (.revive sg (symbol->string (entity-type record)) (entity-id record)))

    ;; Keep the original entities until batch! knows which site to check.
    (define-record-type <write-request>
      (make-request operation target fields)
      write-request?
      (operation request-operation)
      (target request-target)
      (fields request-fields))

    (define (create-request kind fields)
      (make-request 'create kind fields))

    (define (update-request record fields)
      (make-request 'update record fields))

    (define (delete-request record)
      (make-request 'delete record '()))

    (define (compile-request site request)
      (unless (write-request? request)
        (error "batch!: expected a write request"))
      (let* ((op (request-operation request))
             (target (request-target request))
             (result (make-dict "request_type" (symbol->string op))))
        (if (eq? op 'create)
            (dict-set! result "entity_type" (create-type target))
            (begin
              (check-write-entity site target)
              (dict-set! result "entity_type" (symbol->string (entity-type target)))
              (dict-set! result "entity_id" (entity-id target))))
        (unless (eq? op 'delete)
          (dict-set! result "data" (write-data site (request-fields request))))
        result))

    (define (batch! sg requests)
      (unless (list? requests)
        (error "batch!: expected a list of write requests"))
      (if (null? requests)
          '()
          (let* ((site (client-site sg))
                 (calls (map (lambda (request) (compile-request site request)) requests))
                 (results (vector->list (.batch sg (list->python-list calls)))))
            (unless (= (length results) (length requests))
              (error "batch!: expected one result per request"))
            (map (lambda (request result)
                   (if (eq? (request-operation request) 'delete)
                       result
                       (read-entity site result)))
                 requests results))))
  )
)
