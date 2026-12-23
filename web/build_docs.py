"""Generate the source-annotated API reference before publishing with MkDocs.

Scribble renderer adapted from Ocotillo (MIT; see docs/assets/ocotillo-LICENSE.txt).
"""
import argparse
import html
from pathlib import Path
import re
from shutil import copytree
import subprocess
import tempfile

from ocotillo import libraries
from ocotillo.lang.syntax import list_items, source
from ocotillo.runtime.ports import open_input_string
from ocotillo.runtime.pairs import Pair
from ocotillo.runtime.symbols import Symbol
from ocotillo.runtime.text import string_q

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/ocotillo_shotgun_provider/scheme/ocotillo/shotgun.sld"

def code(text):
    # HTML inline code preserves punctuation in Scheme identifier spellings.
    return "<code>" + html.escape(str(text)) + "</code>"


def prose(text):
    return re.sub(r"([\\*_{}\[\]()#!|~" + chr(96) + r"])", r"\\\1", html.escape(text, quote=False))


def block(text):
    fence = "~" * max(3, max((len(x) + 1 for x in re.findall(r"~+", text)), default=3))
    return f"\n\n{fence}scheme\n{text.strip()}\n{fence}\n\n"


def scribble_parser():
    return libraries.load(("chibi", "scribble")).__scheme_exports__["scribble-parse"]


def render_scribble(markup, parse):
    """Render a small Chibi command vocabulary using its upstream parser.

    Unlike chibi-doc, this renderer does not evaluate documentation code.
    """
    def render(value):
        if string_q(value):
            return prose(str(value))
        if isinstance(value, Pair):
            tag, *args = list_items(value)
            if not isinstance(tag, Symbol):
                raise ValueError("Expected a Scribble command")
            name = tag.name
            if name in {"var", "code"}:
                return code("".join(str(arg) if string_q(arg) else source(arg) for arg in args))
            if name in {"bold", "italic", "emph"}:
                element = "strong" if name == "bold" else "em"
                return f"<{element}>" + "".join(map(render, args)) + f"</{element}>"
            if name == "hyperlink" and len(args) >= 2 and string_q(args[0]):
                url = str(args[0])
                if not url.startswith(("https://", "http://")):
                    raise ValueError("Scribble hyperlink must use HTTP(S)")
                return f'<a href="{html.escape(url, quote=True)}">' + "".join(map(render, args[1:])) + "</a>"
            if name in {"example", "codeblock"}:
                return block("".join(str(arg) if string_q(arg) else source(arg) + "\n" for arg in args))
            raise ValueError(f"Unsupported Scribble command: {name}")
        raise ValueError(f"Unsupported Scribble node: {value!r}")

    return "".join(render(node) for node in list_items(parse(open_input_string(markup))))



def reference(parse):
    text = SOURCE.read_text(encoding="utf-8")
    # The public export declaration is a flat list of identifiers.
    exports = set(re.search(r"\(export\s+([^()]*)\)", text).group(1).split())
    entries = {}
    pattern = r"(?m)^    ;;> (.*(?:\n    ;;> .*)*)\n    \(define(?:-syntax)?\s+(?:\()?([^\s()]+)"
    for match in re.finditer(pattern, text):
        markup, name = match.groups()
        if name not in exports:
            raise ValueError(f"Documentation annotation for non-export: {name}")
        if name in entries:
            raise ValueError(f"Duplicate documentation annotation: {name}")
        entries[name] = render_scribble(markup.replace("\n    ;;> ", "\n"), parse)
    if not entries:
        raise ValueError("No Scribble annotations found")
    lines = ["# API reference", "", "Generated from Scribble annotations in the Scheme library.",
             "", "~~~scheme", "(import (ocotillo shotgun))", "~~~", "",
             "The topical guides cover the remaining bindings.", ""]
    for name, description in sorted(entries.items()):
        lines.extend([f"## {code(name)} {{#binding-{name.encode().hex()}}}", "", description, ""])
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--serve", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix="shotgun-docs-") as tmp:
        root = Path(tmp)
        libraries.configure(library_path=[ROOT / "web" / "doc_sources"], package_path=[],
                            build_dir=root / "cache", prebuilt=None)
        parse = scribble_parser()
        docs = root / "docs"
        copytree(ROOT / "docs", docs)
        (docs / "api-reference.md").write_text(reference(parse), encoding="utf-8")
        config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
        config = config.replace("site_dir: web/dist", f"site_dir: {ROOT / 'web/dist'}")
        config = config.replace("custom_dir: web/doc_theme", f"custom_dir: {ROOT / 'web/doc_theme'}")
        config_path = root / "mkdocs.yml"
        config_path.write_text(config, encoding="utf-8")
        command = ["uvx", "--from", "mkdocs==1.6.1", "mkdocs",
                   "serve" if args.serve else "build", "--config-file", str(config_path), "--strict"]
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
