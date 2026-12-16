(import (scheme base)
        (scheme write)
        (ocotillo python)
        (ocotillo shotgun))

(define (show label value)
  (display label)
  (display ": ")
  (write value)
  (newline))

(define cinematic-query
  (compile-query
   (query 'Version
          (where (and (= project (entity 'Project 327))
                      (in sg_status_list '("rev" "pnd"))
                      (> frame 100)))
          (select 'code 'sg_status_list 'entity)
          (order (desc 'created_at) (asc 'code))
          (limit 5))))

(show "Entity" (dict-ref cinematic-query "entity"))
(show "Filters" (python-list->list (dict-ref cinematic-query "filters")))
(show "Fields" (python-list->list (dict-ref cinematic-query "fields")))
(show "Order" (python-list->list (dict-ref cinematic-query "order")))
(show "Limit" (dict-ref cinematic-query "limit"))
