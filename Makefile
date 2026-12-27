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

.PHONY: reference docs-serve
reference:
	uv run --locked ocotillo docs --source src/ocotillo_shotgun_provider/scheme --output docs/api-reference.md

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
