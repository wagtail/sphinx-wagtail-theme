import pytest
from bs4 import BeautifulSoup
from conftest import DOCS_DIR, build

THEME = 'project = "Test"\nhtml_theme = "sphinx_wagtail_theme"\n'
EXTENSION = 'extensions = ["sphinx_wagtail_theme"]\n'
THEME_PATH = (
    "import sphinx_wagtail_theme\n"
    "html_theme_path = [sphinx_wagtail_theme.get_html_theme_path()]\n"
)
GITHUB_URL = "https://github.com/wagtail/example/blob/main/docs/"


def parse(output, page="index.html"):
    return BeautifulSoup((output / page).read_text(), "html.parser")


@pytest.mark.parametrize("builder", ["epub", "latex"])
def test_other_builders(tmp_path, builder):
    build(DOCS_DIR, tmp_path / builder, builder)


@pytest.mark.parametrize(
    "setup",
    ["", EXTENSION, THEME_PATH, EXTENSION + THEME_PATH],
    ids=["theme-only", "extension", "theme-path", "extension-and-theme-path"],
)
def test_ways_to_load_the_theme(make_site, setup):
    options = f'html_theme_options = {{"github_url": "{GITHUB_URL}"}}\n'
    soup = parse(make_site(setup + THEME + options))
    # These depend on setup() having been called.
    assert soup.select_one(".editthispage a")["href"] == GITHUB_URL + "index.rst"
    assert soup.select_one('link[href*="styles/wagtail.css"]')
    assert soup.select_one('script[src*="scripts/wagtail.js"]')
    assert soup.select_one('head meta[name="readthedocs-addons-api-version"]')


def test_defaults(make_site):
    soup = parse(make_site(THEME))
    brand = soup.select_one(".navbar-brand")
    assert brand.get_text(strip=True) == "Test"
    assert brand.img["src"] == "_static/img/wagtail-logo-circle.svg"
    assert not soup.select(".editthispage")
    assert not soup.select('nav[aria-label="Header"]')
    links = soup.select('nav[aria-label="Footer"] a')
    assert links[0].get_text() == "Features"
    assert links[0]["href"] == "https://wagtail.org/features/"


def test_options(make_site):
    options = {
        "project_name": "Custom name",
        "logo": "img/wagtail-logo.svg",
        "logo_alt": "Custom alt",
        "logo_height": 59,
        "logo_width": 45,
        "logo_url": "https://example.com/",
        "github_url": GITHUB_URL,
        "header_links": "Top 1|https://example.com/one, Top 2|https://example.com/two",
        "footer_links": "",
    }
    soup = parse(make_site(f"{THEME}html_theme_options = {options}"))
    brand = soup.select_one(".navbar-brand")
    assert brand["href"] == "https://example.com/"
    assert brand.get_text(strip=True) == "Custom name"
    assert brand.img["src"] == "_static/img/wagtail-logo.svg"
    assert brand.img["alt"] == "Custom alt"
    header_links = soup.select('.bd-header nav[aria-label="Header"] a')
    assert [(link.get_text(), link["href"]) for link in header_links] == [
        ("Top 1", "https://example.com/one"),
        ("Top 2", "https://example.com/two"),
    ]
    assert not soup.select('nav[aria-label="Footer"]')
    icon = soup.select_one(".navbar-icon-links a")
    assert icon["href"] == "https://github.com/wagtail/example"
    issue = soup.select_one(".reportissue a")
    assert issue["href"] == "https://github.com/wagtail/example/issues/new"
    assert not soup.select(".sourcelink")


def test_report_issue_url(make_site):
    url = "https://example.com/new?title={title}&page={pagename}"
    conf = f'{THEME}html_theme_options = {{"report_issue_url": "{url}"}}'
    index = "Home\n====\n\n.. toctree::\n\n   a/child\n"
    files = {"a/child.rst": "``Q&A`` <b>\n===========\n"}
    output = make_site(conf, index=index, files=files)
    link = parse(output, "a/child.html").select_one(".reportissue a")
    assert link["href"] == (
        "https://example.com/new?title=Q%26A%20%3Cb%3E&page=a/child"
    )
    assert not parse(output, "genindex.html").select(".reportissue")


def test_footer_link_groups(make_site):
    groups = {"One & two": [("A, b", "https://example.com/?a=1&b=2")], "Three": []}
    soup = parse(make_site(f'{THEME}html_theme_options = {{"footer_links": {groups}}}'))
    footer = soup.select_one('nav[aria-label="Footer"]')
    assert [title.get_text() for title in footer.select("h2")] == list(groups)
    link = footer.select_one("a")
    assert link.get_text() == "A, b"
    assert link["href"] == "https://example.com/?a=1&b=2"


def test_project_can_hide_logo(make_site):
    soup = parse(make_site(THEME + 'html_theme_options = {"logo": "None"}'))
    assert not soup.select(".navbar-brand img")


def test_parent_theme_options(make_site):
    """Projects can also use the options of the parent theme as documented there."""
    options = {
        "logo": {"text": "Parent"},
        "github_url": "https://github.com/wagtail/example",
        "announcement": "Hello",
    }
    soup = parse(make_site(f"{THEME}html_theme_options = {options}"))
    assert soup.select_one(".navbar-brand").get_text(strip=True) == "Parent"
    assert soup.select_one(".bd-header-announcement").get_text(strip=True) == "Hello"
    assert not soup.select(".editthispage")


def test_custom_sidebar(make_site):
    """The names that were documented for html_sidebars in version 6."""
    conf = (
        THEME
        + 'templates_path = ["_templates"]\n'
        + 'html_sidebars = {"**": ["searchbox.html", "globaltoc.html", "custom.html"]}'
    )
    index = "Home\n====\n\n.. toctree::\n\n   child\n"
    files = {
        "child.rst": "Child\n=====\n",
        "_templates/custom.html": '<p id="custom">Custom</p>',
    }
    soup = parse(make_site(conf, index=index, files=files))
    sidebar = soup.select_one("#pst-primary-sidebar")
    assert sidebar.select_one("#custom")
    assert sidebar.select_one('nav[aria-label="Main menu"] a').get_text() == "Child"


def test_hidetoc(make_site):
    content = "Home\n====\n\nSection\n-------\n\nText\n"
    index = f":hidetoc: 1\n\n{content}\n.. toctree::\n   :hidden:\n\n   other\n"
    output = make_site(THEME, index=index, files={"other.rst": content})
    assert not parse(output).select("#pst-page-toc-nav")
    assert parse(output, "other.html").select("#pst-page-toc-nav")


def test_main_menu_has_five_levels_with_labelled_toggles(docs_html):
    soup = parse(docs_html)
    menu = soup.select_one('nav[aria-label="Main menu"]')
    assert menu.select_one(".toctree-l5").get_text(strip=True) == "Great-grandchild"
    labels = [summary.get("aria-label") for summary in menu.select("summary")]
    assert labels == [
        "Subpages of Examples",
        "Subpages of Nesting",
        "Subpages of Child",
        "Subpages of Grandchild",
    ]


MARKDOWN_LINKS = """
def add_links(app, pagename, templatename, context, doctree):
    if pagename != "other":
        context["metatags"] = (
            '<link rel="alternate" type="text/markdown" href="page.html.md">'
            '<link rel="describedby" href="llms.txt">'
        )

def setup(app):
    app.connect("html-page-context", add_links)
"""


def get_copy_page_items(soup):
    items = soup.select(".wagtail-copy-page .dropdown-item")
    return {item.get_text(): item.get("href") for item in items}


def test_copy_page_menu(make_site):
    options = {
        "copy_page_prompt_url": "prompt.txt",
        "copy_page_links": "Skills|https://example.com/skills",
    }
    output = make_site(
        THEME + f"html_theme_options = {options}\n" + MARKDOWN_LINKS,
        files={
            "folder/page.rst": ":orphan:\n\nPage\n====\n",
            "other.rst": ":orphan:\n\nOther\n=====\n",
        },
    )
    soup = parse(output, "folder/page.html")
    assert get_copy_page_items(soup) == {
        "Copy Markdown link": None,
        "View page Markdown": "page.html.md",
        "View llms.txt": "llms.txt",
        "Copy prompt": None,
        "Skills": "https://example.com/skills",
    }
    urls = [
        button["data-copy-text"]
        for button in soup.select(".wagtail-copy-page [data-copy-text]")
    ]
    assert urls == ["page.html.md", "../prompt.txt"]
    # Pages without a Markdown version.
    soup = parse(output, "other.html")
    assert not soup.select(".wagtail-copy-page, .header-article-items__end")


def test_copy_page_menu_with_sphinx_llm(make_site):
    extensions = 'extensions = ["sphinx_wagtail_theme", "sphinx_llm.txt"]\n'
    output = make_site(THEME + extensions)
    items = get_copy_page_items(parse(output))
    assert items == {
        "Copy Markdown link": None,
        "View page Markdown": "index.html.md",
        "View llms.txt": "llms.txt",
    }
    assert (output / "index.html.md").exists()
    assert (output / "llms.txt").exists()


def test_copy_page_menu_is_hidden_by_default(make_site):
    soup = parse(make_site(THEME))
    assert not soup.select(".wagtail-copy-page, .header-article-items__end")
