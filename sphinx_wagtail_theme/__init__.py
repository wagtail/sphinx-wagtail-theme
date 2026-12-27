"""Sphinx Wagtail theme"""

import os
import re
from importlib.metadata import version


__version__ = version("sphinx-wagtail-theme")
__version_full__ = __version__

_IMG_TAG_RE = re.compile(
    r"<!--.*?-->"
    r"|<script\b[^>]*>.*?</script>"
    r"|<style\b[^>]*>.*?</style>"
    r"|<textarea\b[^>]*>.*?</textarea>"
    r"|<title\b[^>]*>.*?</title>"
    r"|<xmp\b[^>]*>.*?</xmp>"
    r"|<img\b(?:\"[^\"]*\"|'[^']*'|[^\"'>])*>",
    re.DOTALL | re.IGNORECASE,
)
_QUOTED_ATTR_RE = re.compile(r"\"[^\"]*\"|'[^']*'")
_LOADING_ATTR_RE = re.compile(r"(?<=\s)loading\s*=", re.IGNORECASE)
_DECODING_ATTR_RE = re.compile(r"(?<=\s)decoding\s*=", re.IGNORECASE)


def _add_image_loading_attrs(html, loading="lazy", decoding="async"):
    """Add default loading and decoding attributes to HTML img tags."""

    def _replace(match):
        tag = match.group(0)
        if not tag.lower().startswith("<img"):
            return tag
        unquoted = _QUOTED_ATTR_RE.sub("", tag)
        attrs = []
        if loading and not _LOADING_ATTR_RE.search(unquoted):
            attrs.append(f'loading="{loading}"')
        if decoding and not _DECODING_ATTR_RE.search(unquoted):
            attrs.append(f'decoding="{decoding}"')
        if not attrs:
            return tag
        attr_str = " " + " ".join(attrs)
        if tag.endswith("/>"):
            return tag[:-2].rstrip() + attr_str + " />"
        return tag[:-1].rstrip() + attr_str + ">"

    return _IMG_TAG_RE.sub(_replace, html)


def _configure_image_translator(app):
    """Preserve explicit Docutils :loading: link and embed opt-outs on HTML images."""
    if app.builder.format != "html":
        return
    base_cls = app.builder.get_translator_class()
    if getattr(base_cls, "_wagtail_image_loading", False):
        return

    class _WagtailHTMLTranslator(base_cls):
        _wagtail_image_loading = True

        def visit_image(self, node):
            start = len(self.body)
            super().visit_image(node)
            if node.get("loading") in ("link", "embed"):
                for i in range(start, len(self.body)):
                    self.body[i] = _add_image_loading_attrs(
                        self.body[i], loading="eager", decoding=None
                    )

    app.set_translator(app.builder.name, _WagtailHTMLTranslator, override=True)


def get_html_theme_path():
    """Return absolute path to parent folder of installed theme."""

    return os.path.abspath(os.path.dirname(os.path.dirname(__file__)))


def update_context(app, pagename, templatename, context, doctree):
    """Update the rendering context for a page.

    This function makes the theme version available in the Jinja2 html
    templates as `{{ theme_version }}`.

    Additionally we tweak the rendering context in an unconventional way. We
    are inspecting the context to see whether the page meta data has an entry
    `template`. If so, we expect the value of that entry to be the name of a
    template file that should be used for rendering instead of the default
    template `page.html`.

    A field field list near the top of a reST source file is passed on by
    Sphinx as file metadata. For example, a line `:template: sitemap.html'
    right at the beginning of a reST file will tell Sphinx to use the template
    file `sitemap.html` for this page instead of the default template file
    `page.html`.

    """
    context["theme_version"] = __version__
    if context.get("body"):
        context["body"] = _add_image_loading_attrs(context["body"])
    return app.builder.env.metadata.get(pagename, {}).get("template")


def setup(app):
    """Setup functionality called by Sphinx"""
    app.connect("builder-inited", _configure_image_translator)
    app.connect("html-page-context", update_context)
    app.setup_extension("sphinx_copybutton")
    if hasattr(app, "add_html_theme"):
        theme_path = os.path.abspath(os.path.dirname(__file__))
        app.add_html_theme("sphinx_wagtail_theme", theme_path)
    # unconfirmed: just assuming that parallel_write_safe is ok
    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
