"""The Sphinx theme used for Wagtail's documentation.

This is a child theme of pydata-sphinx-theme. Sphinx loads the parent through its
``sphinx.html_themes`` entry point, and only for builders that use this theme. Do not
load it with ``app.setup_extension()``: projects list this package in ``extensions``,
so ``setup()`` also runs for EPUB and LaTeX builds, where the parent cannot work.
"""

from importlib.metadata import version
from pathlib import Path

from . import copy_page, navigation, options

__version__ = version("sphinx-wagtail-theme")

PACKAGE_DIR = Path(__file__).parent.resolve()
THEME_NAME = "sphinx_wagtail_theme"
THEME_DIR = PACKAGE_DIR / "theme" / THEME_NAME

# Read the Docs only sends the event that wagtail.js listens to if this tag is present.
READTHEDOCS_META_TAG = '<meta name="readthedocs-addons-api-version" content="1" />'


def get_html_theme_path():
    """Return a path for ``html_theme_path``, for backwards compatibility.

    Setting ``html_theme_path`` is no longer necessary. This intentionally returns a
    directory that does not directly contain the theme. If Sphinx found the theme by
    path, it would skip the entry point, and ``setup()`` would never run for projects
    that do not list this package in ``extensions``.
    """
    return str(PACKAGE_DIR)


def uses_this_theme(app):
    """Whether the current builder renders pages with this theme."""
    theme = getattr(app.builder, "theme", None)
    return theme is not None and THEME_NAME in {path.name for path in theme._dirs}


def builder_inited(app):
    if not uses_this_theme(app):
        return
    options.translate_options(app)
    app.add_js_file("scripts/wagtail.js", loading_method="defer")


def add_page_context(app, pagename, templatename, context, doctree):
    if uses_this_theme(app):
        context["wagtail_theme_version"] = __version__
        options.add_links(context, pagename)


def update_page_context(app, pagename, templatename, context, doctree):
    if uses_this_theme(app):
        # Not in a template block, as projects may override those without `super()`.
        context["metatags"] = context.get("metatags", "") + READTHEDOCS_META_TAG
        options.update_page_context(context)
        copy_page.update_page_context(context)
        navigation.update_page_context(context)


def setup(app):
    app.require_sphinx("8.2")
    app.setup_extension("sphinx_copybutton")
    app.add_html_theme(THEME_NAME, str(THEME_DIR))

    # The parent theme appends its own components to this list when it loads, which
    # happens later. The first match wins, so ours take priority over the parent's, and
    # a project's own templates take priority over both.
    app.config.templates_path.append(str(PACKAGE_DIR / "components"))

    # The parent theme uses the default priority, 500. Run before it validates the
    # options, and before it removes components that render as empty. Then, run after it
    # has populated the page context, to make changes to that.
    app.connect("builder-inited", builder_inited, priority=400)
    app.connect("html-page-context", add_page_context, priority=400)
    app.connect("html-page-context", update_page_context, priority=600)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
