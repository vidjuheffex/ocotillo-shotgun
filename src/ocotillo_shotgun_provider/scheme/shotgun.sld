(define-library (shotgun)
  (import (scheme base)
          (scheme process-context)
          (ocotillo python)
          (only (ocotillo executors) make-worker-local)
          (only (ocotillo classes) define-class)
          (only builtins object str bytearray)
          (only (srfi 152) string-contains string-join)
          (rename (only ocotillo_shotgun_provider.client configured_shotgun worker_client)
                  (configured_shotgun python-shotgun))
          (only dotenv load_dotenv)
          (only (srfi 69) make-hash-table hash-table-set! hash-table-ref hash-table-walk)
          (srfi 177))
  (export where select filter is in all any order asc desc limit query
          page retired-only include-archived-projects preset
          text-search projects
          note-thread activity-stream fields min-id max-id
          activity-stream? activity-update?
          summarize summary? groups group-by group group? group-name group-value
          record-count count sum maximum minimum average earliest latest
          percentage status-percentage status-list checked unchecked
          entity entity? entity-type entity-id entity-site entity=? entity-reference
          entity-display-name
          schema schema-entities schema-fields schema-field
          field? field-name field-entity-type field-site field-property-editable?
          create-field! update-field! delete-field!
          upload! download download! attachment-url
          upload-thumbnail! upload-filmstrip! share-thumbnail!
          compile-filter compile-query find find-one dict->entity entity->dict Shotgun
          create! update! delete! revive! add-links remove-links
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

    ;;> Construct a query predicate using relation shorthand. The one-argument form is for queries; the entity-qualified form is for text search.
    (define-syntax where
      (syntax-rules ()
        ((_ predicate) (list 'where (where-filter predicate)))
        ((_ kind predicate) (list 'where kind (where-filter predicate)))))

    ;; all/any/is and the generic filter constructor remain available as
    ;; ordinary Scheme procedures and as the backwards-compatible escape hatch.

    ;;> Select fields or summary aggregations for a query.
    (define (select . fields)
      (cons 'select fields))

    ;; General ShotGrid simple-filter relations, with is/in retained as
    ;; convenient spellings for the common operators.
    ;;> Construct a simple ShotGrid filter from a field, relation string and value.
    (define (filter field relation value)
      (if (not (string? relation))
          (error "filter relation must be a string" relation)
          (list 'condition (field-key field) relation value)))

    ;;> Construct an ascending sort specification.
    (define (asc field)
      (list 'sort-spec (field-key field) "asc"))

    ;;> Construct a descending sort specification.
    (define (desc field)
      (list 'sort-spec (field-key field) "desc"))

    ;;> Combine sort specifications in their supplied order.
    (define (order . specifications)
      (cons 'order specifications))

    ;;> Set the maximum number of records. Zero means no limit.
    (define (limit count)
      (list 'limit count))

    (define (projects . records)
      (cons 'projects records))

    ;;> Select a positive page number; queries using it require a positive limit.
    (define (page number)
      (list 'page number))

    (define (retired-only enabled?)
      (list 'retired-only enabled?))

    (define (include-archived-projects enabled?)
      (list 'include-archived-projects enabled?))

    (define (preset name parameters)
      (list 'preset name parameters))

    (define (third items)
      (car (cdr (cdr items))))

    (define (fourth items)
      (car (cdr (cdr (cdr items)))))

    (define (field-key field)
      (cond ((symbol? field) (symbol->string field))
            ((string? field) field)
            (else (error "field name must be a symbol or string" field))))

    ;; ShotGrid keys summary results by source field. Keep the alias local
    ;; so the same selection can decode totals and every level of grouping.
    (define-record-type <aggregate>
      (make-aggregate operation field alias)
      aggregate?
      (operation aggregate-operation)
      (field aggregate-field)
      (alias aggregate-alias))

    (define (summary-name value)
      (let ((name (field-key value)))
        (when (string=? name "")
          (error "summarize: expected a nonempty name"))
        name))

    (define (aggregation operation)
      (lambda (field . alias)
        (when (> (length alias) 1)
          (error "summarize: expected at most one alias" operation))
        (let ((name (summary-name field)))
          (make-aggregate operation name
            (if (null? alias) name (summary-name (car alias)))))))

    (define record-count (aggregation "record_count"))
    (define count (aggregation "count"))
    (define sum (aggregation "sum"))
    (define maximum (aggregation "maximum"))
    (define minimum (aggregation "minimum"))
    (define average (aggregation "average"))
    (define earliest (aggregation "earliest"))
    (define latest (aggregation "latest"))
    (define percentage (aggregation "percentage"))
    (define status-percentage (aggregation "status_percentage"))
    (define status-list (aggregation "status_list"))
    (define checked (aggregation "checked"))
    (define unchecked (aggregation "unchecked"))

    (define-record-type <group-spec>
      (make-group-spec field kind direction)
      group-spec?
      (field group-field)
      (kind group-kind)
      (direction group-direction))

    (define (group field kind . direction)
      (let ((sort (if (null? direction) "asc" (field-key (car direction)))))
        (unless (and (<= (length direction) 1) (member sort '("asc" "desc")))
          (error "group: expected asc or desc"))
        (make-group-spec (summary-name field) (summary-name kind) sort)))

    (define (group-by . levels)
      (define (normalize level)
        (cond ((group-spec? level) level)
              ((and (pair? level) (eq? (car level) 'sort-spec) (= (length level) 3))
               (group (cadr level) 'exact (third level)))
              (else (group level 'exact))))
      (cons 'group-by (map normalize levels)))

    ;; ShotGrid simple-filter operators are strings in its API payload.
    ;;> Construct an equality filter.
    (define (is field value)
      (filter field "is" value))

    ;;> Construct a membership filter.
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
          (let ((name (field-key key)))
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

    ;;> Construct an unloaded entity reference from its type and positive integer identifier.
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

    ;;> Compare entity identity, including site, type and identifier.
    (define (entity=? left right)
      (and (equal? (entity-site left) (entity-site right))
           (eq? (entity-type left) (entity-type right))
           (= (entity-id left) (entity-id right))))

    ;;> Return an unloaded reference preserving the entity identity.
    (define (entity-reference record)
      (if (entity? record)
          (make-entity (entity-site record) (entity-type record) (entity-id record) #f)
          (entity (dict-ref record "type") (dict-ref record "id"))))

    ;; Export all loaded fields for Python consumers. Query filters still
    ;; serialize only the entity's identity, even for a fully loaded record.
    ;;> Convert an entity and its loaded fields to a Python dictionary.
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

    ;;> Convert a Python entity dictionary to a Scheme entity.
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

    ;;> Combine filters using logical conjunction.
    (define (all . filters)
      (cons 'all filters))

    ;;> Combine filters using logical disjunction.
    (define (any . filters)
      (cons 'any filters))

    (define (list-filter predicate items)
      (cond ((null? items) '())
            ((predicate (car items))
             (cons (car items) (list-filter predicate (cdr items))))
            (else (list-filter predicate (cdr items)))))

    ;; Keep clauses keyed by name so an explicit #f or zero stays distinct
    ;; from an omitted option. Only presets may occur more than once.
    (define-record-type <query>
      (make-query kind clauses)
      query?
      (kind query-kind)
      (clauses query-clauses))

    (define (check-clause clause)
      (unless (and (pair? clause) (list? clause))
        (error "query: expected a clause" clause))
      (case (car clause)
        ((where)
         (when (= (length clause) 3)
           (error "query: a where clause with an entity type belongs in text-search"))
         (unless (and (= (length clause) 2) (not (null? (cadr clause))))
           (error "query: where requires a nonempty predicate")))
        ((select) #t)  ;; Checked together with group-by in query.
        ((group-by)
         (when (null? (cdr clause))
           (error "query: group-by requires at least one field")))
        ((order) #t)  ;; Individual sort specs are checked by compile-order-spec.
        ((limit)
         (unless (and (= (length clause) 2) (exact-integer? (cadr clause))
                      (>= (cadr clause) 0))
           (error "query: limit must be a nonnegative exact integer")))
        ((page)
         (unless (and (= (length clause) 2) (exact-integer? (cadr clause))
                      (> (cadr clause) 0))
           (error "query: page must be a positive exact integer")))
        ((retired-only include-archived-projects)
         (unless (and (= (length clause) 2) (boolean? (cadr clause)))
           (error "query: expected a boolean" (car clause))))
        ((preset)
         (unless (and (= (length clause) 3) (nonempty? (cadr clause))
                      (list? (third clause)))
           (error "query: preset requires a name and parameter association list")))
        (else (error "query: unknown clause" (car clause)))))

    (define (summary-selection? fields)
      (and (pair? fields) (aggregate? (car fields))))

    (define (check-summary clauses fields)
      (for-each
        (lambda (clause)
          (unless (memq (car clause) '(select where group-by include-archived-projects))
            (error "summarize: unsupported query clause" (car clause))))
        clauses)
      (let loop ((remaining fields) (sources '()) (aliases '()))
        (unless (null? remaining)
          (let ((item (car remaining)))
            (unless (aggregate? item)
              (error "summarize: select requires only aggregations"))
            (let ((source (aggregate-field item)) (alias (aggregate-alias item)))
              (when (member source sources)
                (error "summarize: only one aggregation per field" source))
              (when (member alias aliases)
                (error "summarize: duplicate result name" alias))
              (loop (cdr remaining) (cons source sources) (cons alias aliases)))))))

    ;;> Construct a validated query for an entity type. A \ref{select} clause is required.
    (define (query entity . clauses)
      (let loop ((remaining clauses) (seen '()))
        (unless (null? remaining)
          (check-clause (car remaining))
          (let ((tag (caar remaining)))
            (when (and (not (eq? tag 'preset)) (memq tag seen))
              (error "query: duplicate clause" tag))
            (loop (cdr remaining) (cons tag seen)))))
      (unless (assq 'select clauses)
        (error "query: select clause is required"))
      (let ((fields (cdr (assq 'select clauses))))
        (cond ((summary-selection? fields) (check-summary clauses fields))
              ((assq 'group-by clauses) (error "query: group-by requires aggregations"))
              (else
               (for-each
                 (lambda (field)
                   (when (aggregate? field)
                     (error "summarize: select requires only aggregations"))
                   (field-key field))
                 fields))))
      (let ((count (assq 'limit clauses)))
        (when (and (assq 'page clauses) (or (not count) (zero? (cadr count))))
          (error "query: page requires a positive limit")))
      (make-query (query-entity-name entity) clauses))

    ;; An order specification is constructed with (asc field) or (desc field).
    ;; Multiple specs retain their order in ShotGrid's required list-of-dicts.
    (define (compile-order-spec specification)
      (if (not (and (pair? specification)
                    (eq? (car specification) 'sort-spec)
                    (= (length specification) 3)))
          (error "query: order expects asc/desc field specifications" specification)
          (make-dict "field_name" (cadr specification)
                     "direction" (third specification))))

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
    ;;> Compile a Scheme filter into the Python SDK filter representation.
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

    (define (compile-preset clause)
      (let ((result (make-dict "preset_name" (str (cadr clause)))))
        (for-each
          (lambda (entry)
            (let ((key (and (pair? entry) (key-name (car entry)))))
              (unless (nonempty? key)
                (error "preset: expected a parameter name and value"))
              (when (dict-exists? result key)
                (error "preset: duplicate or reserved parameter" key))
              (dict-set! result key (python-value (cdr entry)))))
          (third clause))
        result))

    (define (compile-find-options! result clauses fields)
      (let ((sort (assq 'order clauses))
            (count (assq 'limit clauses))
            (page (assq 'page clauses))
            (retired (assq 'retired-only clauses))
            (presets (list-filter (lambda (c) (eq? (car c) 'preset)) clauses)))
        (dict-set! result "fields" (list->python-list (map field-key fields)))
        (dict-set! result "order" (list->python-list
                                    (if sort (map compile-order-spec (cdr sort)) '())))
        (dict-set! result "limit" (if count (cadr count) 0))
        (dict-set! result "order-specified?" (and sort #t))
        (dict-set! result "limit-specified?" (and count #t))
        (when page (dict-set! result "page" (cadr page)))
        (when retired (dict-set! result "retired_only" (cadr retired)))
        (unless (null? presets)
          (dict-set! result "additional_filter_presets"
                     (list->python-list (map compile-preset presets))))))

    (define (compile-summary-options! result clauses fields)
      (define (compile-aggregate item)
        (make-dict "field" (aggregate-field item) "type" (aggregate-operation item)))
      (define (compile-group spec)
        (make-dict "field" (group-field spec) "type" (group-kind spec)
                   "direction" (group-direction spec)))
      (dict-set! result "summary_fields" (list->python-list (map compile-aggregate fields)))
      (let ((levels (assq 'group-by clauses)))
        (when levels
          (dict-set! result "grouping" (list->python-list (map compile-group (cdr levels)))))))

    ;; Both kinds of query use the same entity, filters and archive flag.
    ;;> Compile a query into Python SDK arguments without issuing a network request.
    (define (compile-query expression)
      (unless (query? expression)
        (error "compile-query: expected a query" expression))
      (let* ((clauses (query-clauses expression))
             (fields (cdr (assq 'select clauses)))
             (predicate (assq 'where clauses))
             (archived (assq 'include-archived-projects clauses))
             (result
               (make-dict "entity" (query-kind expression)
                          "filters" (list->python-list
                                      (if predicate (list (compile-filter (cadr predicate))) '())))))
        (when archived (dict-set! result "include_archived_projects" (cadr archived)))
        (if (summary-selection? fields)
            (compile-summary-options! result clauses fields)
            (compile-find-options! result clauses fields))
        result))

    (define allowed-shotgun-options
      '("url" "script_name" "api_key" "login" "password"
        "auth_token" "session_token" "timeout_secs" "max_rpc_attempts"))

    (define (key-name key)
      (cond ((symbol? key) (symbol->string key))
            ((string? key) key)
            (else #f)))

    ;; Normalize an alist of (symbol-or-string . value) pairs. Do not include
    ;; offending values in diagnostics: options commonly contain credentials.
    (define (normalize-options options allowed)
      (if (not (list? options))
          (error "Shotgun: options must be an association list")
          (let loop ((remaining options) (seen '()) (result '()))
            (if (null? remaining)
                (reverse result)
                (let* ((entry (car remaining))
                       (name (if (pair? entry) (key-name (car entry)) #f)))
                  (if (or (not name) (not (member name allowed)))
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
                               (normalize-options (car arguments) allowed-shotgun-options)))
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
            (apply/kw python-shotgun make-worker-local (python-keyword-dict options))))))

    (define (sdk-method sg name)
      (method-ref (worker_client sg) name))

    (define (client-site sg)
      (let ((server (attribute-ref/default (attribute-ref/default sg 'config #f)
                                           'server #f)))
        (and (string? server) server)))

    (define (request-options request keys)
      (let ((options (make-dict)))
        (for-each
          (lambda (key)
            (when (dict-exists? request key)
              (dict-set! options key (dict-ref request key))))
          keys)
        options))

    ;; Both reads accept the same query. find_one fixes its own limit at one.
    (define (execute-find sg query-expression one?)
      (let* ((request (compile-query query-expression))
             (kind (dict-ref request "entity"))
             (filters (dict-ref request "filters"))
             (fields (dict-ref/default request "fields" #f))
             (options (request-options request
                        '("page" "retired_only" "include_archived_projects"
                          "additional_filter_presets"))))
        (unless fields
          (error "find: use summarize for aggregate queries"))
        (when (and one? (dict-exists? request "page"))
          (error "find-one: page is only supported by find"))
        (when (dict-ref request "order-specified?")
          (dict-set! options "order" (dict-ref request "order")))
        (when (and (not one?) (dict-ref request "limit-specified?"))
          (dict-set! options "limit" (dict-ref request "limit")))
        (let ((finder (sdk-method sg (if one? 'find_one 'find))))
          (if (null? (dict-keys options))
              (finder kind filters fields)
              (apply/kw finder kind filters fields options)))))

    (define (find sg query-expression)
      (let* ((site (client-site sg))
             (records (execute-find sg query-expression #f)))
        (map (lambda (record) (read-entity site record)) (vector->list records))))

    (define (find-one sg query-expression)
      (let* ((site (client-site sg))
             (record (execute-find sg query-expression #t)))
        (and (not (none? record)) (read-entity site record))))

    ;; The SDK expects a dictionary of entity types, each with its own
    ;; filter list. Reject duplicates so an earlier filter cannot be lost.
    (define (text-search sg text . clauses)
      (define site (client-site sg))
      (define types (make-dict))
      (define options (make-dict))
      (define (add-type! kind filters)
        (let ((name (key-name kind)))
          (unless (nonempty? name)
            (error "text-search: expected a nonempty entity type"))
          (when (dict-exists? types name)
            (error "text-search: duplicate entity type" name))
          (dict-set! types (str name) (list->python-list filters))))
      (define (add-option! key value)
        (when (dict-exists? options key)
          (error "text-search: duplicate option" key))
        (dict-set! options key value))
      (define (project-id project)
        (entity-id (known-target site 'Project project)))
      (define (add-clause! clause)
        (cond
          ((or (symbol? clause) (string? clause)) (add-type! clause '()))
          ((not (and (pair? clause) (list? clause)))
           (error "text-search: expected an entity type or search clause"))
          (else
           (case (car clause)
             ((where)
              (unless (= (length clause) 3)
                (error "text-search: where requires an entity type and predicate"))
              (add-type! (cadr clause) (list (compile-filter (third clause)))))
             ((projects)
              ;; An empty project_ids list searches the entire site.
              (when (null? (cdr clause))
                (error "text-search: projects requires at least one Project"))
              (add-option! "project_ids" (list->python-list (map project-id (cdr clause)))))
             ((limit)
              (check-clause clause)
              (add-option! "limit" (cadr clause)))
             (else (error "text-search: unsupported clause" (car clause)))))))
      (unless (and (string? text) (>= (string-length text) 3))
        (error "text-search: expected at least three characters"))
      (for-each add-clause! clauses)
      (when (null? (dict-keys types))
        (error "text-search: expected at least one entity type"))
      (let ((result (apply/kw (sdk-method sg 'text_search) (str text) types options)))
        (map (lambda (match) (read-entity site match))
             (vector->list (dict-ref result "matches")))))

    ;; Metadata lives outside the selected values. Names such as "groups"
    ;; and "name" are available as aliases at every level.
    (define (result-ref kind fields key fallback)
      (when (> (length fallback) 1)
        (error (string-append kind ": expected at most one default")))
      (hash-table-ref fields (field-key key)
        (lambda ()
          (if (null? fallback)
              (error (string-append "missing " kind " field") key)
              (car fallback)))))

    (define-class (<summary> data children) (object)
      (constructor make-summary)
      (predicate summary?)
      (prefix "summary-")
      (ivars (public immutable fields data)
             (public immutable groups children))
      (methods
        (__call__ (key . fallback) (result-ref "summary" fields key fallback))))

    (define-class (<group> label raw data children) (object)
      (constructor make-group)
      (predicate group?)
      (prefix "group-")
      (ivars (public immutable name label)
             (public immutable value raw)
             (public immutable fields data)
             (public immutable groups children))
      (methods
        (__call__ (key . fallback) (result-ref "summary" fields key fallback))))

    (define (groups result)
      (cond ((summary? result) (summary-groups result))
            ((group? result) (group-groups result))
            (else (error "groups: expected a summary or group"))))

    (define (read-summary site selection report)
      (define (read-fields node)
        (let ((data (dict-ref node "summaries"))
              (fields (make-hash-table)))
          (for-each
            (lambda (item)
              (let ((source (aggregate-field item)))
                (when (dict-exists? data source)
                  (hash-table-set! fields (aggregate-alias item)
                                   (read-value site (dict-ref data source))))))
            selection)
          fields))
      (define (read-groups node)
        (map (lambda (child)
               (make-group (dict-ref child "group_name")
                           (read-value site (dict-ref child "group_value"))
                           (read-fields child)
                           (read-groups child)))
             (vector->list (dict-ref/default node "groups" #()))))
      (make-summary (read-fields report) (read-groups report)))

    (define (summarize sg expression)
      (let* ((request (compile-query expression))
             (kind (dict-ref request "entity"))
             (filters (dict-ref request "filters"))
             (fields (dict-ref/default request "summary_fields" #f))
             (options (request-options request '("grouping" "include_archived_projects"))))
        (unless fields
          (error "summarize: select requires aggregations"))
        (read-summary (client-site sg) (cdr (assq 'select (query-clauses expression)))
          (apply/kw (sdk-method sg 'summarize) kind filters fields options))))

    ;; Bare references have no site. Check known sites before passing IDs
    ;; or entity links across the SDK boundary.
    (define (check-entity-site site record)
      (unless (entity? record)
        (error "Shotgun: expected an entity"))
      (when (and site (entity-site record) (not (equal? site (entity-site record))))
        (error "Shotgun: entity belongs to a different site")))

    ;; Only a parameter with a known type can take a bare ID.
    (define (known-target site kind target)
      (let ((record (if (entity? target) target (entity kind target))))
        (check-entity-site site record)
        (unless (eq? (entity-type record) kind)
          (error "Shotgun: wrong entity type, expected" kind))
        record))

    ;; Consume either a record or a type and ID, leaving the operation's
    ;; remaining arguments intact. Never discard a loaded record's site.
    (define (with-target site target args proc)
      (cond
        ((entity? target)
         (check-entity-site site target)
         (apply proc target args))
        ((and (key-name target) (pair? args))
         (apply proc (entity target (car args)) (cdr args)))
        (else (error "Shotgun: expected an entity or an entity type and ID"))))

    ;; Only a field's outermost value can request a different update mode.
    ;; Ordinary lists of links still replace the field.
    (define-record-type <link-change>
      (make-link-change mode links)
      link-change?
      (mode change-mode)
      (links change-links))

    (define (add-links first . rest)
      (make-link-change "add" (cons first rest)))

    (define (remove-links first . rest)
      (make-link-change "remove" (cons first rest)))

    (define (write-data site fields modes)
      (define (link record)
        (check-entity-site site record)
        (python-link record))
      (define (convert value)
        (cond ((entity? value) (link value))
              ((link-change? value)
               (error "Shotgun write: link changes must be direct update field values"))
              ((vector? value) (convert (vector->list value)))
              ((list? value) (list->python-list (map convert value)))
              ((pair? value) (error "Shotgun write: expected a proper list"))
              ((string? value) (str value))
              (else value)))
      (define (field-value name value)
        (if (link-change? value)
            (begin
              (unless modes
                (error "Shotgun write: link changes require an update"))
              (dict-set! modes name (change-mode value))
              (list->python-list (map link (change-links value))))
            (convert value)))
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
              (dict-set! data name (field-value name (cdr entry)))))
          fields)
        data))

    (define (create-type kind)
      (let ((name (key-name kind)))
        (unless (nonempty? name)
          (error "Shotgun write: expected a nonempty entity type"))
        (str name)))

    (define (create-selection options)
      (and (pair? options)
           (let ((clause (car options)))
             (unless (and (null? (cdr options)) (pair? clause) (list? clause)
                          (eq? (car clause) 'select))
               (error "Shotgun create: expected one optional select clause"))
             (list->python-list (map field-key (cdr clause))))))

    ;; A write returns the SDK's projection. Do not merge old fields, change
    ;; the input entity, or issue an implicit read on behalf of the caller.
    (define (create! sg kind fields . options)
      (let* ((site (client-site sg))
             (name (create-type kind))
             (data (write-data site fields #f))
             (selection (create-selection options)))
        (read-entity site
          (if selection
              (call/kw (sdk-method sg 'create) name data (return_fields selection))
              ((sdk-method sg 'create) name data)))))

    (define (update! sg target . args)
      (let ((site (client-site sg)))
        (with-target site target args
          (lambda (record fields)
            (let* ((kind (symbol->string (entity-type record)))
                   (id (entity-id record))
                   (modes (make-dict))
                   (data (write-data site fields modes)))
              (read-entity site
                (if (null? (dict-keys modes))
                    ((sdk-method sg 'update) kind id data)
                    (call/kw (sdk-method sg 'update) kind id data (multi_entity_update_modes modes)))))))))

    (define (delete! sg target . args)
      (with-target (client-site sg) target args
        (lambda (record)
          ((sdk-method sg 'delete) (symbol->string (entity-type record)) (entity-id record)))))

    (define (revive! sg target . args)
      (with-target (client-site sg) target args
        (lambda (record)
          ((sdk-method sg 'revive) (symbol->string (entity-type record)) (entity-id record)))))

    ;; Keep the original entities until batch! knows which site to check.
    (define-record-type <write-request>
      (make-request operation target fields selection)
      write-request?
      (operation request-operation)
      (target request-target)
      (fields request-fields)
      (selection request-selection))

    (define (create-request kind fields . options)
      (make-request 'create kind fields (create-selection options)))

    (define (update-request target . args)
      (with-target #f target args
        (lambda (record fields) (make-request 'update record fields #f))))

    (define (delete-request target . args)
      (with-target #f target args
        (lambda (record) (make-request 'delete record '() #f))))

    (define (compile-request site request)
      (unless (write-request? request)
        (error "batch!: expected a write request"))
      (let* ((op (request-operation request))
             (target (request-target request))
             (result (make-dict "request_type" (symbol->string op))))
        (if (eq? op 'create)
            (dict-set! result "entity_type" (create-type target))
            (begin
              (check-entity-site site target)
              (dict-set! result "entity_type" (symbol->string (entity-type target)))
              (dict-set! result "entity_id" (entity-id target))))
        (case op
          ((create)
           (dict-set! result "data" (write-data site (request-fields request) #f))
           (when (request-selection request)
             (dict-set! result "return_fields" (request-selection request))))
          ((update)
           (let ((modes (make-dict)))
             (dict-set! result "data" (write-data site (request-fields request) modes))
             (unless (null? (dict-keys modes))
               (dict-set! result "multi_entity_update_modes" modes)))))
        result))

    (define (batch! sg requests)
      (unless (list? requests)
        (error "batch!: expected a list of write requests"))
      (if (null? requests)
          '()
          (let* ((site (client-site sg))
                 (calls (map (lambda (request) (compile-request site request)) requests))
                 (results (vector->list ((sdk-method sg 'batch) (list->python-list calls)))))
            (unless (= (length results) (length requests))
              (error "batch!: expected one result per request"))
            (map (lambda (request result)
                   (if (eq? (request-operation request) 'delete)
                       result
                       (read-entity site result)))
                 requests results))))
  )
  (include "shotgun-schema.scm" "shotgun-files.scm" "shotgun-activity.scm"))
