.PHONY: test test-demo docs dist check-wheel release-initial release-patch release-minor release-major

test:
	uv run --locked ocotillo tests.scm
	uv run --locked python test_connection.py
	uv run --locked ocotillo example.scm

test-demo: export QT_QPA_PLATFORM = offscreen
test-demo:
	cd demo && uv run --locked --no-env-file ocotillo test_demo.scm
	cd demo && uv run --locked --no-env-file python test_examples.py
	cd demo && uv run --locked --no-env-file ocotillo main.scm --check
	cd demo && uv run --locked --no-env-file ocotillo main.scm --smoke
	cd demo && uv run --locked --no-env-file ocotillo main.scm --dev --smoke

# Pin the documentation tool independently of the runtime until its release.
DOCS_OCOTILLO ?= uvx --from "ocotillo-scheme @ git+https://github.com/vidjuheffex/ocotillo@6f2050bffc4f2523afd649976e374cbb22ddb2de" ocotillo

.PHONY: reference docs-serve
reference:
	$(DOCS_OCOTILLO) docs --source src/ocotillo_shotgun_provider/scheme --output docs/api-reference.md

docs: reference
	uvx --from mkdocs==1.6.1 mkdocs build --strict

docs-serve: reference
	uvx --from mkdocs==1.6.1 mkdocs serve --strict

dist:
	uv build

check-wheel: dist
	uv run --locked python tools/check_wheel.py

release-initial release-patch release-minor release-major:
	uv run --locked python tools/release_shotgun.py --$(@:release-%=%) $(ARGS)
