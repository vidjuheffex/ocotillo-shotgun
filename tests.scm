;; Focused checks for native Python query arguments. The API call itself is
;; covered from Python with a client-shaped test double.
(import (scheme base) (scheme write) (ocotillo python) (shotgun) (only operator eq))

(define (third items)
  (car (cdr (cdr items))))

(define (check label expected actual)
  (if (equal? expected actual)
      (begin (display "ok: ") (display label) (newline))
      (error "test failed" label expected actual)))

(define (filters-of query-data)
  (python-list->list (dict-ref query-data "filters")))

(define (fields-of query-data)
  (python-list->list (dict-ref query-data "fields")))

(define (order-of query-data)
  (python-list->list (dict-ref query-data "order")))

(define (python-dict->alist value keys)
  (map (lambda (key) (dict-ref value key)) keys))

(define simple-query
  (compile-query
   (query "Asset" (where (is 'code "Tree")) (select 'code))))

(define macro-query
  (compile-query
   (query 'Version
          (where (and (= project (entity 'Project 327))
                      (or (= sg_status_list "rev")
                          (= sg_status_list "pnd"))))
          (select 'code))))
(define macro-query-filters (filters-of macro-query))
(define macro-query-and (car macro-query-filters))
(define macro-query-children
  (python-list->list (dict-ref macro-query-and "filters")))
(define macro-query-or (cadr macro-query-children))
(check "where macro compiles = field identifiers and nested and/or groups"
       '("all" 2 "project" "is" "Project" 327 "any" 2
         (("sg_status_list" "rev") ("sg_status_list" "pnd")))
       (list (dict-ref macro-query-and "filter_operator")
             (length macro-query-children)
             (car (python-list->list (car macro-query-children)))
             (cadr (python-list->list (car macro-query-children)))
             (dict-ref (third (python-list->list (car macro-query-children))) "type")
             (dict-ref (third (python-list->list (car macro-query-children))) "id")
             (dict-ref macro-query-or "filter_operator")
             (length (python-list->list (dict-ref macro-query-or "filters")))
             (map (lambda (condition)
                    (let ((parts (python-list->list condition)))
                      (list (car parts) (third parts))))
                  (python-list->list (dict-ref macro-query-or "filters")))))

;; The query DSL is hygienically scoped: normal Scheme primitives still work
;; outside the where predicate.
(define quoted-symbol-query
  (compile-query
   (query 'Asset (where (= code 'Tree)) (select 'code))))
(check "where macro evaluates quoted Scheme values normally"
       '("code" "is" Tree)
       (python-list->list (car (filters-of quoted-symbol-query))))
(check "Scheme numeric equality remains normal outside where" #t (= 21 21))
(check "Scheme less-than remains normal outside where" #t (< 2 3))
(check "Scheme greater-than remains normal outside where" #t (> 3 2))
(check "Scheme and/or remain normal outside where" #t
       (and (= 2 2) (or #f #t)))

(check "legacy where is/is constructor remains supported"
       '("code" "is" "Tree")
       (python-list->list (car (filters-of simple-query))))

;; Each shorthand compiles to the corresponding ShotGrid relation. Values are
;; evaluated normally; in/not-in collections become native Python lists.
(define neq-query
  (compile-query (query 'Asset (where (!= code "archived")) (select 'id))))
(check "where != maps to is_not" '("code" "is_not" "archived")
       (python-list->list (car (filters-of neq-query))))
(define contains-query
  (compile-query (query 'Asset (where (contains name 'Tree)) (select 'id))))
(check "where contains maps to contains" '("name" "contains" Tree)
       (python-list->list (car (filters-of contains-query))))
(define not-contains-query
  (compile-query (query 'Asset (where (not-contains name "Tree")) (select 'id))))
(check "where not-contains maps to not_contains"
       '("name" "not_contains" "Tree")
       (python-list->list (car (filters-of not-contains-query))))
(define shorthand-in-query
  (compile-query
   (query 'Version (where (in sg_status_list '("rev" "pnd"))) (select 'id))))
(check "where in compiles quoted collection values natively"
       '("sg_status_list" "in" ("rev" "pnd"))
       (let ((condition (python-list->list (car (filters-of shorthand-in-query)))))
         (list (car condition) (cadr condition)
               (python-list->list (third condition)))))
(define not-in-query
  (compile-query
   (query 'Version (where (not-in sg_status_list '("rev" "pnd"))) (select 'id))))
(check "where not-in maps to not_in and keeps collection values native"
       '("sg_status_list" "not_in" ("rev" "pnd"))
       (let ((condition (python-list->list (car (filters-of not-in-query)))))
         (list (car condition) (cadr condition)
               (python-list->list (third condition)))))
(define less-than-query
  (compile-query (query 'Version (where (< frame 100)) (select 'id))))
(check "where < maps to less_than" '("frame" "less_than" 100)
       (python-list->list (car (filters-of less-than-query))))
(define greater-than-query
  (compile-query (query 'Version (where (> frame 10)) (select 'id))))
(check "where > maps to greater_than" '("frame" "greater_than" 10)
       (python-list->list (car (filters-of greater-than-query))))
(define value-expression-query
  (compile-query
   (query 'Asset (where (= code (string-append "Tr" "ee"))) (select 'id))))
(check "where = evaluates RHS Scheme expressions normally"
       '("code" "is" "Tree")
       (python-list->list (car (filters-of value-expression-query))))

;; Named filters are ordinary Scheme procedures returning constructor ASTs.
(define (approved-status)
  (in 'sg_status_list '("rev" "pnd")))
(define (project-filter)
  (is 'project (entity 'Project 327)))
(define named-filter-query
  (compile-query
   (query 'Version
          (where (and (approved-status)
                      (or (project-filter) (> frame 12))))
          (select 'id))))
(define named-filter-group (car (filters-of named-filter-query)))
(define named-filter-children
  (python-list->list (dict-ref named-filter-group "filters")))
(check "named filters compose with scoped nested groups"
       '("all" "in" "any" 2)
       (list (dict-ref named-filter-group "filter_operator")
             (cadr (python-list->list (car named-filter-children)))
             (dict-ref (cadr named-filter-children) "filter_operator")
             (length (python-list->list
                      (dict-ref (cadr named-filter-children) "filters")))))
(check "named filter list values compile to native Python list"
       '("sg_status_list" "in" ("rev" "pnd"))
       (let ((condition (python-list->list (car named-filter-children))))
         (list (car condition) (cadr condition)
               (python-list->list (third condition)))))


(check "entity compiles to native dict" "Asset"
       (dict-ref simple-query "entity"))
(check "simple condition compiles to native list"
       '("code" "is" "Tree")
       (python-list->list (car (filters-of simple-query))))
(check "fields compile to native list" '("code") (fields-of simple-query))

(define unfiltered-query
  (compile-query
   (query 'Project (select 'id 'name))))
(check "unfiltered query entity compiles to native dict" "Project"
       (dict-ref unfiltered-query "entity"))
(check "query without where compiles to native empty filters list" '()
       (filters-of unfiltered-query))
(check "unfiltered query fields compile to native list" '("id" "name")
       (fields-of unfiltered-query))

(define in-query
  (compile-query
   (query 'Version
          (where (in 'user '("alice" "bob")))
          (select "code" 'entity))))
(check "in values compile to native nested Python list"
       '("user" "in" ("alice" "bob"))
       (let ((condition (python-list->list (car (filters-of in-query)))))
         (list (car condition) (cadr condition)
               (python-list->list (car (cddr condition))))))
(check "selected fields compile to native Python list"
       '("code" "entity") (fields-of in-query))

(define shot-record (make-dict "type" "Shot" "id" 120 "code" "sh010"))
(define shot-reference (entity-reference shot-record))
(check "references are Scheme records with a symbolic type and exact ID"
       '(#t #f Shot 120 #f)
       (list (entity? shot-reference) (entity? shot-record)
             (entity-type shot-reference) (entity-id shot-reference)
             (entity-site shot-reference)))
(check "reference identity includes both type and ID"
       '(#t #f #f)
       (list (entity=? shot-reference (entity "Shot" 120))
             (entity=? shot-reference (entity 'Asset 120))
             (entity=? shot-reference (entity 'Shot 121))))
(check "references provide identity fields and omit other data"
       '(Shot 120 missing)
       (list (shot-reference "type") (shot-reference 'id)
             (shot-reference 'code 'missing)))

(define task-data
  (make-dict "type" "Task" "id" 7 "content" "Animation"
             "project" (make-dict "type" "Project" "id" 42 "name" "Desert Bloom")
             "entity.Shot.sg_sequence.Sequence.code" "sq010"
             "due_date" None "active" #f "tags" (vector)))
(define task (dict->entity task-data))
(check "entities and references are callable"
       '(#t #t #t) (list (entity? task) (procedure? task) (procedure? shot-reference)))
(check "display names use loaded name, code and Task content"
       '("Desert Bloom" "sh010" "Animation")
       (map entity-display-name (list (task 'project) (dict->entity shot-record) task)))
(define (named-task name code)
  (dict->entity (make-dict "type" "Task" "id" 1 "name" name "code" code "content" "Prep")))
(check "display names prefer name over code over Task content"
       '("Name" "Code" "Prep")
       (map entity-display-name
            (list (named-task "Name" "Code") (named-task "" "Code") (named-task None #f))))
(check "display names ignore non-string values and non-Task content"
       "Unnamed"
       (entity-display-name
         (dict->entity (make-dict "type" "Note" "id" 1 "name" 42 "content" "Body"))
         "Unnamed"))
(check "missing links and ID-only references use the optional default"
       '(#f #f #f "—" unknown)
       (list (entity-display-name None) (entity-display-name #f)
             (entity-display-name shot-reference)
             (entity-display-name None "—") (entity-display-name shot-reference 'unknown)))
(check "resolving a display name leaves literal field access unchanged"
       '(missing "Animation")
       (list (task 'name 'missing) (entity-display-name task "—")))
(check "map projects keys in the requested order"
       '(7 "Animation" "sq010")
       (map task '(id content entity.Shot.sg_sequence.Sequence.code)))
(check "literal dotted paths and local traversal stay separate"
       '("Desert Bloom" missing missing)
       (list ((task 'project) 'name) (task 'project.Project.name 'missing)
             (task 'entity 'missing)))
(check "only absent fields use the default"
       '(#t #f () #t)
       (list (none? (task 'due_date "default")) (task 'active #t)
             (task 'tags "default") (none? (task "missing" None))))
(check "Python export round trips links, dotted names and None"
       #t (eq task-data (entity->dict task)))
(define shot-reference-query
  (compile-query
   (query 'Version
          (where (= entity shot-reference))
          (select 'id 'entity))))
(define shot-reference-condition
  (python-list->list (car (filters-of shot-reference-query))))
(check "entity-reference converts a Python ShotGrid record for DSL filters"
       '("entity" "is" "Shot" 120)
       (list (car shot-reference-condition)
             (cadr shot-reference-condition)
             (dict-ref (third shot-reference-condition) "type")
             (dict-ref (third shot-reference-condition) "id")))

(define linked-is-query
  (compile-query
   (query 'Version
          (where (is 'project (entity 'Project 42)))
          (select 'code))))
(define linked-is-condition
  (python-list->list (car (filters-of linked-is-query))))
(define linked-is-reference (third linked-is-condition))
(check "direct entity reference compiles to exact native Python dict"
       #t (eq (make-dict "type" "Project" "id" 42)
              linked-is-reference))

(define linked-in-query
  (compile-query
   (query 'Version
          (where (all (in 'project (list (entity "Project" 42)
                                         (entity 'Project 43)))
                      (is 'code "v1")))
          (select 'code))))
(define linked-in-group (car (filters-of linked-in-query)))
(define linked-in-condition
  (python-list->list (car (python-list->list
                           (dict-ref linked-in-group "filters")))))
(define linked-in-references
  (python-list->list (third linked-in-condition)))
(check "entity references inside in compile to native Python dicts"
       '(("Project" 42) ("Project" 43))
       (map (lambda (reference)
              (list (dict-ref reference "type") (dict-ref reference "id")))
            linked-in-references))

(define relation-query
  (compile-query
   (query 'Asset
          (where (filter 'name "contains" "Scooby"))
          (select 'id 'name))))
(check "general relation compiles to ShotGrid simple filter"
       '("name" "contains" "Scooby")
       (python-list->list (car (filters-of relation-query))))

(define ordered-query
  (compile-query
   (query 'Version
          (select 'code)
          (order (desc 'created_at) (asc "code"))
          (limit 25))))
(check "order compiles to native list of ShotGrid dictionaries"
       '(("created_at" "desc") ("code" "asc"))
       (map (lambda (spec)
              (python-dict->alist spec '("field_name" "direction")))
            (order-of ordered-query)))
(check "limit compiles to the requested integer" 25
       (dict-ref ordered-query "limit"))
(check "order and limit are absent by default"
       '(() 0 #f #f)
       (list (order-of unfiltered-query)
             (dict-ref unfiltered-query "limit")
             (dict-ref unfiltered-query "order-specified?")
             (dict-ref unfiltered-query "limit-specified?")))

(define paged-query
  (compile-query
    (query 'Version
      (page 2)
      (preset "CUT_SHOT_VERSIONS" '((cut_id . 42)))
      (retired-only #f)
      (select 'code)
      (include-archived-projects #f)
      (preset "LATEST" '(("latest_by" . "ENTITIES_CREATED_AT")))
      (limit 20))))
(check "read options preserve explicit false values and clause order is flexible"
       '(2 20 #f #f)
       (python-dict->alist paged-query
         '("page" "limit" "retired_only" "include_archived_projects")))
(check "presets preserve order and use native parameter dictionaries"
       #t (eq (list->python-list
                (list (make-dict "preset_name" "CUT_SHOT_VERSIONS" "cut_id" 42)
                      (make-dict "preset_name" "LATEST" "latest_by" "ENTITIES_CREATED_AT")))
              (dict-ref paged-query "additional_filter_presets")))
(check "omitted read options add no compiled keys"
       '(#f #f #f #f)
       (map (lambda (key) (dict-exists? unfiltered-query key))
            '("page" "retired_only" "include_archived_projects" "additional_filter_presets")))

(define nested-query
  (compile-query
   (query "Version"
          (where (all (is 'project '(42))
                      (any (is 'sg_status_list "rev")
                           (is 'sg_status_list "pnd"))))
          (select "code"))))
(define outer-group (car (filters-of nested-query)))
(check "all group compiles to native dict" "all"
       (dict-ref outer-group "filter_operator"))
(check "nested group filters remain native Python lists" 2
       (length (python-list->list (dict-ref outer-group "filters"))))

(define report-query
  (compile-query
    (query 'Task
      (select (count 'id 'task-count) (latest 'due_date))
      (group-by 'project (group 'created_at 'month 'desc) (asc 'sg_status_list))
      (include-archived-projects #f))))
(check "summary fields keep aliases local"
       #t (eq (list->python-list
                (list (make-dict "field" "id" "type" "count")
                      (make-dict "field" "due_date" "type" "latest")))
              (dict-ref report-query "summary_fields")))
(check "grouping preserves nesting order, intervals and direction"
       '(("project" "exact" "asc") ("created_at" "month" "desc")
         ("sg_status_list" "exact" "asc"))
       (map (lambda (spec) (python-dict->alist spec '("field" "type" "direction")))
            (python-list->list (dict-ref report-query "grouping"))))
(check "summary query shares archive visibility and omits row options"
       '(#f #f #f #f)
       (list (dict-ref report-query "include_archived_projects")
             (dict-exists? report-query "fields")
             (dict-exists? report-query "order")
             (dict-exists? report-query "limit")))

(define (operation-name operation)
  (let* ((request (compile-query (query 'Task (select (operation 'example)))))
         (field (car (python-list->list (dict-ref request "summary_fields")))))
    (dict-ref field "type")))
(check "all aggregation names match the ShotGrid SDK"
       '("record_count" "count" "sum" "maximum" "minimum" "average"
         "earliest" "latest" "percentage" "status_percentage" "status_list"
         "checked" "unchecked")
       (map operation-name
            (list record-count count sum maximum minimum average earliest latest
                  percentage status-percentage status-list checked unchecked)))

(display "all tests passed")
(newline)
