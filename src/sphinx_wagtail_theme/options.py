"""Translate this theme's options to those of pydata-sphinx-theme."""

import re
from html import unescape
from urllib.parse import quote

GITHUB_DOCS_URL = re.compile(
    r"^(?P<repository>https://github\.com/[^/]+/[^/]+)/(?:blob|edit|tree)/.+"
)
TAG = re.compile(r"<[^>]+>")


def parse_links(value):
    """Parse a string of links in the format ``Text|URL, Text|URL``."""
    links = []
    for item in (value or "").split(","):
        text, separator, url = item.partition("|")
        if separator:
            links.append({"text": text.strip(), "url": url.strip()})
    return links


def parse_link_groups(value):
    """Parse a dictionary of titles to ``(text, URL)`` pairs, or a string of links."""
    if not isinstance(value, dict):
        links = parse_links(value)
        return [{"title": "", "links": links}] if links else []
    return [
        {"title": title, "links": [{"text": text, "url": url} for text, url in links]}
        for title, links in value.items()
    ]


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
    docs_url = github_url = get("github_url")
    if match := GITHUB_DOCS_URL.match(github_url or ""):
        github_url = match["repository"]
        options["report_issue_url"] = (
            get("report_issue_url") or f"{github_url}/issues/new"
        )
        app.config.html_context.setdefault(
            "edit_page_url_template", docs_url.rstrip("/") + "/{{ file_name }}"
        )
        app.config.html_context.setdefault("edit_page_provider_name", "GitHub")
        options.setdefault("use_edit_page_button", True)

    # The parent theme's icon for `github_url` is a square, unlike the others.
    if github_url:
        options["github_url"] = ""
        options["icon_links"] = [
            {"name": "GitHub", "url": github_url, "icon": "fa-brands fa-github"},
            *(options.get("icon_links") or []),
        ]


def get_report_issue_url(context, pagename):
    """Return the URL to report an issue with a page, if it has a source file."""
    if not context.get("page_source_suffix"):
        return ""
    title = unescape(TAG.sub("", context.get("title") or ""))
    return (
        (context.get("theme_report_issue_url") or "")
        .replace("{pagename}", quote(pagename))
        .replace("{title}", quote(title, safe=""))
    )


def add_links(context, pagename):
    context["wagtail_header_links"] = parse_links(context.get("theme_header_links"))
    context["wagtail_footer_links"] = parse_link_groups(
        context.get("theme_footer_links")
    )
    context["wagtail_report_issue_url"] = get_report_issue_url(context, pagename)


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
