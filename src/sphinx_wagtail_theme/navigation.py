"""Rendering of the main menu."""

import re
from html import escape, unescape

from sphinx.locale import _

# A page's link in the menu, followed by the control that toggles its child pages.
LINK_AND_TOGGLE = re.compile(
    r"(?P<link><a [^>]*>(?P<title>(?:(?!</a>).)*)</a>\s*<details[^>]*>\s*)<summary>",
    re.DOTALL,
)
TAG = re.compile(r"<[^>]+>")


def label_toggles(html):
    """Give each toggle in the menu an accessible name.

    The toggles only contain an icon, so they are otherwise announced without a name.
    See https://github.com/pydata/pydata-sphinx-theme/issues/2589.
    """

    def add_label(match):
        title = unescape(TAG.sub("", match["title"])).strip()
        label = escape(_("Subpages of %s") % title)
        return f'{match["link"]}<summary aria-label="{label}">'

    return LINK_AND_TOGGLE.sub(add_label, html)


def update_page_context(context):
    generate_toctree_html = context["generate_toctree_html"]

    def generate_main_menu(**kwargs):
        """Return the page tree of the whole site.

        The parent theme's sidebar only has the pages of the current top-level section.
        """
        return label_toggles(
            str(generate_toctree_html("sidebar", startdepth=0, **kwargs))
        )

    context["generate_main_menu"] = generate_main_menu

    # The parent hides the collapse button on pages outside of a top-level section.
    if "globaltoc.html" in (context.get("sidebars") or []):
        context["suppress_sidebar_toctree"] = lambda **kwargs: False
