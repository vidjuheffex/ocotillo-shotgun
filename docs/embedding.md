# Python embedding

Pass your existing Python client to an Ocotillo session as `sg`. Scheme
can query it directly. Use `entity->dict` and `list->python-list` to bring
the results back into Python.

```python
import ocotillo

# `sg` is an existing, caller-configured shotgun_api3.Shotgun instance.
env = {"__name__": "__main__", "sg": sg}
session = ocotillo.Session(env)
session.bootstrap()
session.run("""
(import (scheme base) (ocotillo python) (ocotillo shotgun))
(define projects
  (find sg
        (query 'Project
               (where (is 'name "Example"))
               (select 'id 'name))))
(define result (list->python-list (map entity->dict projects)))
""")
result = env["result"]  # Python list of exported project dictionaries
```

## Project queries in Python and Scheme

```python
import os
import shotgun_api3

# Set the script credentials in the process environment.
sg = shotgun_api3.Shotgun(
    os.environ["SHOTGUN_URL"],
    script_name=os.environ["SHOTGUN_SCRIPT_NAME"],
    api_key=os.environ["SHOTGUN_SCRIPT_API_KEY"],
)

# All Projects (empty filters), then a filtered query.
projects = sg.find("Project", [], ["id", "name"])
example_projects = sg.find(
    "Project", [["name", "is", "Example"]], ["id", "name"]
)
```

The Python constructor reads the values supplied by the caller.
The Scheme constructor also loads `.env` from the working directory.

```scheme
(import (scheme base) (ocotillo shotgun))

(define sg (Shotgun))
(define projects
  (find sg
        (query 'Project
               (select 'id 'name)))) ; all Projects

;; Add a where clause to narrow the results.
(define example-projects
  (find sg
        (query 'Project
               (where (= name "Example"))
               (select 'id 'name))))
```

Both versions pass a client to the query. You can supply a test double
when exercising the Scheme code offline.
