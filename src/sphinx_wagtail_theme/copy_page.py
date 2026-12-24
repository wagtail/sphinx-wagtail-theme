"""Menu to copy or view the Markdown version of a page.

This theme does not generate Markdown. It relies on an extension such as ``sphinx_llm``,
which adds links to the Markdown version of each page to the ``<head>``.
"""

import re
from html.parser import HTMLParser

from .options import parse_links

TEMPLATE = "copy-page.html"
ABSOLUTE_URL = re.compile(r"^([a-z][a-z0-9+.-]*:|/)", re.IGNORECASE)


class LinkParser(HTMLParser):
    """Find the links to the Markdown version of a page and to llms.txt."""

    def __init__(self):
        super().__init__()
        self.urls = {}

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        attrs = {name: value or "" for name, value in attrs}
        rel = attrs.get("rel", "").split()
        href = attrs.get("href", "")
        content_type = attrs.get("type", "").partition(";")[0].strip()
        if "alternate" in rel and content_type == "text/markdown":
            self.urls.setdefault("markdown", href)
        elif "describedby" in rel and href.rpartition("/")[2] == "llms.txt":
            self.urls.setdefault("llms_txt", href)


def get_copy_page(context):
    """Return the URLs for the menu, or None if the page has no Markdown version."""
    parser = LinkParser()
    parser.feed(context.get("metatags") or "")
    if not parser.urls.get("markdown"):
        return None
    prompt = context.get("theme_copy_page_prompt_url") or ""
    if prompt and not ABSOLUTE_URL.match(prompt):
        prompt = context["pathto"](prompt, resource=True)
    return {
        **parser.urls,
        "prompt": prompt,
        "links": parse_links(context.get("theme_copy_page_links")),
    }


def update_page_context(context):
    context["wagtail_copy_page"] = copy_page = get_copy_page(context)
    if not copy_page:
        # Avoid an empty item, which would still take up space.
        context["theme_article_header_end"] = [
            item
            for item in context.get("theme_article_header_end") or []
            if item != TEMPLATE
        ]
