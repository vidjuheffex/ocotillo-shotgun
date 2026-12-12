;; Focused checks for native Python query arguments. The API call itself is
;; covered from Python with a client-shaped test double.
(import (scheme base) (scheme write) (scheme python) (ocotillo shotgun))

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

(define linked-is-query
  (compile-query
   (query 'Version
          (where (is 'project (entity 'Project 42)))
          (select 'code))))
(define linked-is-condition
  (python-list->list (car (filters-of linked-is-query))))
(define linked-is-reference (third linked-is-condition))
(check "direct entity reference compiles to exact native Python dict"
       (make-dict "type" "Project" "id" 42)
       linked-is-reference)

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

(display "all tests passed")
(newline)
