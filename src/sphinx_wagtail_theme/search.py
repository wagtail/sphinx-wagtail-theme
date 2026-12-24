"""Index the docs with Pagefind, as an alternative to Sphinx's built-in search.

Pagefind normally indexes the pages of a site as they are. Instead, this gives it a
simplified copy of each page, plus a separate entry for each documented object and
setting. Pagefind on its own ranks pages about an object above its reference.

scripts/search.js shows the results.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from fnmatch import fnmatchcase
from html import escape
from importlib.util import find_spec
from pathlib import Path

from bs4 import BeautifulSoup
from sphinx.errors import ExtensionError
from sphinx.util import logging

logger = logging.getLogger(__name__)

OUTPUT_DIR = "_pagefind"
BUILDERS = {"html", "dirhtml"}
ENGINES = {"sphinx", "pagefind"}
# These are in the inventory, but are not objects.
IGNORED_TYPES = {"doc", "label"}
IGNORED_ELEMENTS = ".headerlink, .viewcode-link, .toctree-wrapper, script, style"
# Headings such as `WAGTAIL_SITE_NAME` and `construct_main_menu`, as settings and hooks
# are often documented as sections instead of objects.
IDENTIFIER = re.compile(r"(?=\w*(?:_|[a-z][A-Z]))[\w.]+")
# The same words as those that search.js corrects.
WORD = re.compile(r"\w{4,}", re.ASCII)
DESCRIPTION_LENGTH = 200
ARTICLE = re.compile(r'<article class="bd-article\b.*</article>', re.DOTALL)
SEARCH_INDEX_SCRIPT = re.compile(r'<script src="[^"]*searchindex\.js"></script>')


def get_option(app, name):
    options = app.builder.theme_options
    return options.get(name, app.builder.theme.get_options().get(name))


def uses_pagefind(app):
    return (
        app.builder.name in BUILDERS and get_option(app, "search_engine") == "pagefind"
    )


def builder_inited(app):
    engine = get_option(app, "search_engine")
    if engine not in ENGINES:
        raise ExtensionError(f"Unknown search_engine {engine!r}, use one of {ENGINES}")
    if not uses_pagefind(app):
        return
    if not find_spec("pagefind"):
        raise ExtensionError(
            "Pagefind is not installed. Install sphinx-wagtail-theme[pagefind]"
        )
    app.add_js_file("scripts/search.js", loading_method="defer")


def add_page_context(app, context):
    """Add a function for the templates to remove the script with Sphinx's index.

    It can be large, and search.js loads it if Pagefind is not available.
    """
    remove = uses_pagefind(app)
    context["wagtail_remove_search_index"] = lambda html: (
        SEARCH_INDEX_SCRIPT.sub("", html) if remove else html
    )


def get_weight(docname, weights):
    """Return the weight of the last pattern that matches."""
    weight = 1
    for pattern, value in (weights or {}).items():
        if fnmatchcase(docname, pattern):
            weight = value
    return weight


def get_objects(env):
    """Return the names and types of objects by anchor, for each document."""
    objects = defaultdict(dict)
    for domain in env.domains.sorted():
        for name, _, object_type, docname, anchor, priority in domain.get_objects():
            if priority >= 0 and object_type not in IGNORED_TYPES and anchor:
                objects[docname].setdefault(anchor, (name, object_type))
    return objects


def get_text(element):
    return " ".join(element.get_text().split()) if element else ""


def render(kind, title, url, weight, content, names=(), words=(), **metadata):
    # Titles are searched as metadata, so that excerpts do not repeat them. Those of objects
    # have their own key, so that search.js can rank them differently. Entries need some
    # content to be indexed.
    key = "title" if kind == "page" else "name"
    metadata = {key: title, "kind": kind, "url": url, **metadata}
    content = content or escape(title)
    spans = "".join(
        f'<span data-pagefind-meta="{escape(f"{key}:{value}")}"></span>'
        for key, value in metadata.items()
    )
    # Filters match exactly, regardless of the ranking.
    spans += "".join(
        f'<span data-pagefind-filter="{escape(f"name:{name.lower()}")}"></span>'
        for name in sorted({title, metadata.get("object", title), *names})
    )
    # Not used to filter, but to correct misspelled words. Pagefind has no list of words.
    spans += "".join(
        f'<span data-pagefind-filter="{escape(f"word:{word}")}"></span>'
        for word in sorted(words)
    )
    return (
        f'<body data-pagefind-body data-pagefind-weight="{weight}">'
        f"{spans}{content}</body>"
    )


def render_object(
    kind, name, url, weight, description, location, object_type="section"
):
    # Leave names that are not Python-like alone, such as the URLs of an HTTP API.
    is_identifier = re.fullmatch(r"[\w.]+", name)
    title = name.rpartition(".")[2] if is_identifier else name
    # Pagefind only matches the start of words, so `main_menu` would not find
    # `construct_main_menu`. Metadata is searched, but not shown in excerpts.
    parts = title.split("_")
    aliases = " ".join("_".join(parts[i:]) for i in range(1, len(parts)))
    content = escape(description[:DESCRIPTION_LENGTH])
    metadata = {
        "object": name,
        "aliases": aliases,
        "location": location,
        "type": object_type,
    }
    return render(kind, title, url, weight, content, **metadata)


def get_location(env, relations, docname):
    """Return the titles of the pages above a page in the table of contents."""
    titles = []
    seen = {docname, env.config.root_doc}
    while (docname := relations.get(docname, [None])[0]) and docname not in seen:
        seen.add(docname)
        titles.insert(0, env.titles[docname].astext())
    return titles


def get_entries(article, uri, objects, weight, location):
    """Return the entries to index for a page: the page itself, and its objects."""
    for element in article.select(IGNORED_ELEMENTS):
        element.decompose()

    title = get_text(article.h1.extract()) if article.h1 else ""
    page_location = " / ".join(location)
    object_location = " / ".join([*location, title])
    entries = []
    for anchor, (name, object_type) in objects.items():
        # Other elements are index targets, such as those of `setting` directives.
        if signature := article.find("dt", id=anchor):
            description = get_text(signature.find_next_sibling("dd"))
            url = f"{uri}#{anchor}"
            entries.append(
                render_object(
                    "object",
                    name,
                    url,
                    weight,
                    description,
                    object_location,
                    object_type,
                )
            )

    words = set()
    for heading in article.select("section[id] > :is(h2, h3, h4, h5, h6)"):
        words.update(WORD.findall(get_text(heading).lower()))
        anchor = heading.parent["id"]
        # Pagefind links to the sections of a page by the ID of their headings.
        heading["id"] = anchor
        name = get_text(heading).removesuffix("()")
        if IDENTIFIER.fullmatch(name):
            description = get_text(heading.find_next_sibling("p"))
            url = f"{uri}#{anchor}"
            entries.append(
                render_object(
                    "section", name, url, weight, description, object_location
                )
            )

    content = article.decode_contents() if get_text(article) else ""
    # Find the page that documents `wagtail.admin.panels` by the name of the module.
    modules = [
        name for name, object_type in objects.values() if object_type == "module"
    ]
    entries.append(
        render(
            "page",
            title,
            uri,
            weight,
            content,
            names=modules,
            words=words,
            location=page_location,
        )
    )
    return entries


def write_entries(app, folder):
    language = (app.config.language or "en").replace("_", "-")
    weights = get_option(app, "search_page_weights")
    objects = get_objects(app.env)
    relations = app.env.collect_relations()
    count = 0
    for docname in sorted(app.env.found_docs):
        if "nosearch" in app.env.metadata[docname]:
            continue
        path = Path(app.builder.get_outfilename(docname))
        # Parsing the rest of the page as well takes several times as long.
        match = ARTICLE.search(path.read_text("utf-8"))
        if not match:
            continue
        article = BeautifulSoup(match[0], "html.parser").article
        # The home page has an empty URI with the dirhtml builder.
        uri = app.builder.get_target_uri(docname) or "./"
        weight = get_weight(docname, weights)
        location = get_location(app.env, relations, docname)
        for entry in get_entries(article, uri, objects[docname], weight, location):
            html = f'<!DOCTYPE html><html lang="{escape(language)}">{entry}</html>'
            (folder / f"{count:06}.html").write_text(html, "utf-8")
            count += 1


def build_finished(app, exception):
    if exception or not uses_pagefind(app):
        return
    logger.info("indexing with Pagefind...")
    output = Path(app.outdir) / OUTPUT_DIR
    # The names of the files depend on their content, so remove those of old builds.
    shutil.rmtree(output, ignore_errors=True)
    with tempfile.TemporaryDirectory() as folder:
        write_entries(app, Path(folder))
        result = subprocess.run(
            [
                *(sys.executable, "-m", "pagefind"),
                *("--site", folder, "--output-path", output),
            ],
            # `-m` adds the current folder to the import path.
            cwd=folder,
            check=False,
            capture_output=True,
            text=True,
        )
    if result.returncode or not (output / "pagefind.js").exists():
        raise ExtensionError(f"Pagefind failed:\n{result.stdout}{result.stderr}")
