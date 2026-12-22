"""Translate this theme's options to those of pydata-sphinx-theme."""

import re

GITHUB_DOCS_URL = re.compile(
    r"^(?P<repository>https://github\.com/[^/]+/[^/]+)/(?:blob|edit|tree)/.+"
)


def parse_links(value):
    """Parse a string of links in the format ``Text|URL, Text|URL``."""
    links = []
    for item in (value or "").split(","):
        text, separator, url = item.partition("|")
        if separator:
            links.append({"text": text.strip(), "url": url.strip()})
    return links


def translate_options(app):
    """Update the options of the project before the parent theme reads them."""
    options = app.builder.theme_options
    defaults = app.builder.theme.get_options()

    def get(name):
        return options.get(name, defaults.get(name))

    # In the parent theme, `logo` is a dictionary. Leave it alone if the project
    # already uses that format.
    if not isinstance(get("logo"), dict):
        path = get("logo")
        # Previously, the string "None" was the way to hide the logo.
        options["logo"] = {
            "text": get("project_name") or app.config.project,
            "link": get("logo_url"),
            "wagtail_path": "" if path in (None, "None") else path,
        }
        if get("logo_alt"):
            options["logo"]["alt_text"] = get("logo_alt")

    # In this theme, `github_url` is the location of the docs source files, used for
    # edit links. In the parent theme, it is the repository, used for an icon link.
    github_url = get("github_url")
    if match := GITHUB_DOCS_URL.match(github_url or ""):
        options["github_url"] = match["repository"]
        app.config.html_context.setdefault(
            "edit_page_url_template", github_url.rstrip("/") + "/{{ file_name }}"
        )
        app.config.html_context.setdefault("edit_page_provider_name", "GitHub")
        options.setdefault("use_edit_page_button", True)


def add_links(context):
    context["wagtail_header_links"] = parse_links(context.get("theme_header_links"))
    context["wagtail_footer_links"] = parse_links(context.get("theme_footer_links"))


def update_page_context(context):
    logo = context.get("theme_logo") or {}
    if path := logo.get("wagtail_path"):
        # The parent theme only supports logos at the top level of `_static`.
        url = context["pathto"](f"_static/{path}", resource=True)
        logo["image_relative"] = {"light": url, "dark": url}

    # Support `hidetoc` in the metadata of a page.
    if (context.get("meta") or {}).get("hidetoc"):
        context["secondary_sidebar_items"] = [
            item
            for item in context.get("secondary_sidebar_items", [])
            if item != "page-toc.html"
        ]
