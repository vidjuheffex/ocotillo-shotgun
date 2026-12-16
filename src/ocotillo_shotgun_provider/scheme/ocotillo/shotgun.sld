(define-library (ocotillo shotgun)
  (import (scheme base)
          (scheme list)
          (scheme process-context)
          (ocotillo python)
          (rename (only ocotillo_shotgun_provider.client configured_shotgun)
                  (configured_shotgun python-shotgun))
          (only dotenv load_dotenv)
          (srfi 177))
  (export where select filter is in all any order asc desc limit query entity entity-reference compile-filter compile-query find
          Shotgun)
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
            (else (error "filter field must be a symbol or string" field))))

    ;; ShotGrid simple-filter operators are strings in its API payload.
    (define (is field value)
      (filter field "is" value))

    (define (in field values)
      (filter field "in" values))

    ;; A linked ShotGrid entity value is distinct from the entity type passed
    ;; to query. Keep this as tagged Scheme data until Python conversion, so
    ;; ordinary query entity symbols remain unambiguous.
    (define (entity entity-type id)
      (let ((type-name (cond ((symbol? entity-type) (symbol->string entity-type))
                             ((string? entity-type) entity-type)
                             (else (error "entity: type must be a symbol or string")))))
        (if (or (= (string-length type-name) 0)
                (not (integer? id))
                (<= id 0))
            (error "entity: expected a nonempty type and positive integer id")
            (list 'shotgrid-entity-reference type-name id))))

    ;; Turn a Python ShotGrid entity record (as returned by find) into the
    ;; DSL's explicit linked-record reference. Keep access strict: malformed
    ;; records should fail rather than silently become query values.
    (define (entity-reference record)
      ;; dict-ref enforces the required keys; entity validates type and id.
      (let ((entity-type (dict-ref record "type"))
            (id (dict-ref record "id")))
        (entity entity-type id)))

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

    ;; Values in query expressions may themselves be Scheme lists (for
    ;; example, the value of an `in` filter). Convert them to Python lists,
    ;; since ShotGrid's Python client expects native Python containers.
    (define (python-value value)
      (cond ((and (pair? value)
                  (eq? (car value) 'shotgrid-entity-reference)
                  (= (length value) 3))
             (make-dict "type" (cadr value) "id" (third value)))
            ((null? value) (list->python-list '()))
            ((pair? value)
             (list->python-list (map python-value value)))
            (else value)))

    ;; Query entity declarations are names (usually symbols), not linked
    ;; entity values. Convert the latter in filter values only.
    (define (query-entity-name value)
      (if (and (pair? value)
               (eq? (car value) 'shotgrid-entity-reference))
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

    (define (option-name key)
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
                       (name (if (pair? entry) (option-name (car entry)) #f)))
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

    ;; `sg` remains explicit so applications can inject an already configured
    ;; client, including clients using authentication modes other than script auth.
    (define (find sg query-expression)
      (let ((compiled (compile-query query-expression))
            (finder (method-ref sg 'find)))
        (let ((entity (dict-ref compiled "entity"))
              (filters (dict-ref compiled "filters"))
              (fields (dict-ref compiled "fields"))
              (order-value (dict-ref compiled "order"))
              (limit-value (dict-ref compiled "limit"))
              (order-specified? (dict-ref compiled "order-specified?"))
              (limit-specified? (dict-ref compiled "limit-specified?")))
          ;; Keep the historical three-positional-argument call when no new
          ;; clauses are supplied. apply/kw expands the optional mapping into
          ;; Python keywords without confusing filter_operator positionally.
          (if (or order-specified? limit-specified?)
              (apply/kw finder entity filters fields
                        (cond
                         ((and order-specified? limit-specified?)
                          (make-dict "order" order-value "limit" limit-value))
                         (order-specified? (make-dict "order" order-value))
                         (else (make-dict "limit" limit-value))))
              (.find sg entity filters fields)))))
  )
)
