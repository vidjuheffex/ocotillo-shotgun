"""Prepare an Ocotillo Shotgun release or extract notes for a tagged build."""

# Adapted from Ocotillo Reactive for one distribution and a separate demo.
import argparse
import re
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/vidjuheffex/ocotillo-shotgun"
CHANGELOG = ROOT / "CHANGELOG.md"
PROJECT = ROOT / "pyproject.toml"
LOCKS = (ROOT / "uv.lock", ROOT / "demo/uv.lock")
RELEASE = re.compile(r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}$", re.MULTILINE)


def git(*args):
    """Run Git in the repository containing this script."""
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def section(text, title):
    """Read a nonempty changelog entry without the next heading or link definitions."""
    match = re.search(
        rf"^## \[{re.escape(title)}\](?: - \d{{4}}-\d{{2}}-\d{{2}})?\n"
        r"(.*?)(?=^## \[|^\[Unreleased\]:)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    if not match or not match[1].strip():
        raise SystemExit(f"Missing or empty changelog entry for {title}")
    return match[1].strip()


def next_version(current, latest, part):
    """Use the declared version once, then increment the requested component."""
    if part == "initial":
        if latest:
            raise SystemExit("A release already exists")
        return current
    if latest != current:
        raise SystemExit("Expected the latest changelog entry to match pyproject.toml")
    major, minor, patch = map(int, current.split("."))
    return {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1}.0",
        "patch": f"{major}.{minor}.{patch + 1}",
    }[part]


def promote(text, latest, version):
    """Date the Unreleased notes and refresh the changelog comparison links."""
    url = f"compare/v{latest}...v{version}" if latest else f"releases/tag/v{version}"
    text = text.replace(
        "## [Unreleased]\n",
        f"## [Unreleased]\n\n## [{version}] - {date.today().isoformat()}\n",
        1,
    )
    return re.sub(
        r"^\[Unreleased\]: .*",
        f"[Unreleased]: {REPO}/compare/v{version}...HEAD\n[{version}]: {REPO}/{url}",
        text,
        count=1,
        flags=re.MULTILINE,
    )


def project_version(manifest):
    """Read the library version independently of the unpublished demo."""
    version = tomllib.loads(manifest)["project"]["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit("Expected a three-part project version")
    return version


def update_versions(current, version, dry_run):
    """Refresh the project and its editable entry in both lockfiles."""
    original = PROJECT.read_text()
    updated = original.replace(f'version = "{current}"', f'version = "{version}"', 1)
    if project_version(updated) != version:
        raise SystemExit("Could not update the project version")
    if dry_run:
        return
    backups = {path: path.read_bytes() for path in LOCKS}
    try:
        PROJECT.write_text(updated)
        for path in LOCKS:
            subprocess.run(["uv", "lock"], cwd=path.parent, check=True)
    except (OSError, subprocess.CalledProcessError, KeyboardInterrupt):
        PROJECT.write_text(original)
        for path, content in backups.items():
            path.write_bytes(content)
        raise


def main():
    """Check the version and changelog before making any release changes."""
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    for part in ("initial", "patch", "minor", "major"):
        action.add_argument(f"--{part}", dest="part", action="store_const", const=part)
    action.add_argument(
        "--notes", metavar="TAG", help="Print notes for the current tag"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview without writing"
    )
    parser.add_argument(
        "--no-push", action="store_true", help="Keep commit and tag local"
    )
    args = parser.parse_args()

    current = project_version(PROJECT.read_text())
    text = CHANGELOG.read_text(encoding="utf-8")
    match = RELEASE.search(text)
    latest = match[1] if match else None
    if args.notes is not None:
        if args.notes != f"v{current}" or latest != current:
            parser.error("Tag, pyproject.toml and latest changelog version must agree")
        print(section(text, current))
        return

    if git("branch", "--show-current") != "main":
        parser.error("Run releases from main")
    if git("status", "--porcelain"):
        if not args.dry_run:
            parser.error("Commit outstanding changes before releasing")
        print(
            "Preview only. Commit outstanding changes before releasing.",
            file=sys.stderr,
        )
    if not args.no_push and not args.dry_run and "origin" not in git("remote").splitlines():
        parser.error("Configure origin or use --no-push to keep the release local")
    version = next_version(current, latest, args.part)
    tag = f"v{version}"
    if git("tag", "--list", tag):
        parser.error(f"Tag {tag} already exists")
    notes = section(text, "Unreleased")
    updated = promote(text, latest, version)
    if section(updated, version) != notes or f"[{version}]: " not in updated:
        parser.error("Check the changelog format")
    print(f"{tag}\n\n{notes}")
    if current != version:
        update_versions(current, version, args.dry_run)
    if args.dry_run:
        return

    CHANGELOG.write_text(updated, encoding="utf-8")
    git("add", "CHANGELOG.md", "pyproject.toml", "uv.lock", "demo/uv.lock")
    git("commit", "-m", version)
    git("tag", tag)
    if not args.no_push:
        git("push", "--atomic", "origin", "main", f"refs/tags/{tag}")


if __name__ == "__main__":
    main()
