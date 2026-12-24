"""Accessibility and interaction tests, on the theme's own docs."""

import os
import re
import threading
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode

import pytest
from axe_playwright_python.sync_playwright import Axe
from conftest import DOCS_DIR
from playwright.sync_api import expect, sync_playwright

pytestmark = pytest.mark.browser

PAGES = ["index", "customizing", "search"] + sorted(
    path.relative_to(DOCS_DIR).with_suffix("").as_posix()
    for path in (DOCS_DIR / "examples").rglob("*.*")
    if path.suffix in (".md", ".rst")
)
VIEWPORTS = {
    "desktop": {"width": 1400, "height": 900},
    "mobile": {"width": 320, "height": 640},
}
NESTED_PAGE = "examples/nesting/child/grandchild/great-grandchild"


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser, docs_html):
    contexts = []

    def open_page(name="index", viewport="desktop", mode="light"):
        context = browser.new_context(
            viewport=VIEWPORTS[viewport], color_scheme=mode, reduced_motion="reduce"
        )
        contexts.append(context)
        page = context.new_page()
        # The badges in the docs are not relevant, and may be slow to load.
        page.route("http*://**", lambda route: route.abort())
        page.goto((docs_html / f"{name}.html").as_uri())
        return page

    yield open_page
    for context in contexts:
        context.close()


def assert_accessible(page):
    results = Axe().run(page)
    assert not results.violations_count, results.generate_report()


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("name", PAGES)
def test_page(open_page, name, viewport, mode):
    page = open_page(name, viewport, mode)
    if folder := os.environ.get("SCREENSHOTS_DIR"):
        file_name = f"{name.replace('/', '-')}-{viewport}-{mode}.png"
        page.screenshot(path=Path(folder) / file_name, full_page=True)
    assert_accessible(page)
    # WCAG 1.4.10 Reflow: no horizontal scrolling at a width of 320px.
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("name", ["Site navigation", "On this page", "Search"])
def test_mobile_header_icons_are_visible(open_page, name, mode):
    """Axe does not check the contrast of icons."""
    page = open_page("examples/headings", "mobile", mode)
    icon = (
        page.locator(".bd-header").get_by_role("button", name=name).locator(".fa-solid")
    )
    channel = r"\d{1,2}" if mode == "light" else r"2[2-5]\d"
    expect(icon).to_have_css("color", re.compile(rf"^rgb\(({channel}(, )?){{3}}\)$"))


def test_skip_link(open_page):
    page = open_page()
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to main content")).to_be_focused()
    page.keyboard.press("Enter")
    assert page.url.endswith("#main-content")


def test_main_menu_with_keyboard(open_page):
    page = open_page()
    menu = page.get_by_role("navigation", name="Main menu")
    link = menu.get_by_role("link", name="Great-grandchild")
    expect(link).to_be_hidden()
    for title in ["Examples", "Nesting", "Child", "Grandchild"]:
        menu.get_by_label(f"Subpages of {title}", exact=True).focus()
        page.keyboard.press("Enter")
    expect(link).to_be_visible()
    assert_accessible(page)
    link.focus()
    page.keyboard.press("Enter")
    page.wait_for_url(f"**/{NESTED_PAGE}.html")


def test_sidebar_state_persists(open_page):
    page = open_page()
    menu = page.get_by_role("navigation", name="Main menu")
    menu.get_by_label("Subpages of Examples", exact=True).focus()
    page.keyboard.press("Enter")
    menu.get_by_role("link", name="Usage", exact=True).click()
    page.wait_for_url("**/usage.html")
    expect(menu.get_by_role("link", name="Quotes")).to_be_visible()

    button = page.locator("#pst-collapse-sidebar-button")
    icon = button.locator("svg")
    position = icon.bounding_box()
    button.click()
    expect(button).to_have_attribute("aria-expanded", "false")
    assert icon.bounding_box() == position
    # The state is saved shortly after the button changes.
    page.wait_for_function(
        "localStorage.getItem('sphinx-wagtail:sidebar-collapsed') === 'true'"
    )
    page.reload()
    expect(button).to_have_attribute("aria-expanded", "false")
    expect(menu).to_be_hidden()
    assert_accessible(page)
    button.click()
    expect(menu).to_be_visible()
    page.wait_for_function(
        "localStorage.getItem('sphinx-wagtail:sidebar-collapsed') === 'false'"
    )
    page.reload()
    expect(menu).to_be_visible()


def test_sidebar_scroll_is_restored_before_scripts_load(open_page):
    page = open_page()
    page.set_viewport_size({"width": 1400, "height": 400})
    menu = page.get_by_role("navigation", name="Main menu")
    menu.get_by_label("Subpages of Examples", exact=True).focus()
    page.keyboard.press("Enter")
    sidebar = page.locator("#pst-primary-sidebar")
    sidebar.evaluate("(sidebar) => { sidebar.scrollTop = 100; }")
    # The parent theme also restores the position, but only after its script is loaded.
    page.route("**/pydata-sphinx-theme.js*", lambda route: route.abort())
    page.reload()
    assert sidebar.evaluate("(sidebar) => sidebar.scrollTop") == 100


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_main_menu_filter(open_page, mode):
    page = open_page(mode=mode)
    menu = page.get_by_role("navigation", name="Main menu")
    examples = menu.locator("details:has(> summary[aria-label='Subpages of Examples'])")
    field = menu.get_by_role("searchbox", name="Filter pages")
    position = field.bounding_box()["x"]
    page.keyboard.press("ControlOrMeta+/")
    expect(field).to_be_focused()
    assert field.bounding_box()["x"] == position

    page.keyboard.type("GRANDCHILD")
    expect(menu.get_by_role("link")).to_have_text(
        ["Examples", "Nesting", "Child", "Grandchild", "Great-grandchild"]
    )
    expect(menu.get_by_role("status")).to_have_text("Filter pages: 2")
    assert_accessible(page)

    page.keyboard.type("?")
    expect(menu.get_by_role("link")).to_have_count(0)
    expect(menu.get_by_role("status")).to_have_text("No matching pages")
    assert_accessible(page)

    page.keyboard.press("Escape")
    expect(field).to_have_value("")
    expect(menu.get_by_role("link", name="Usage", exact=True)).to_be_visible()
    assert not examples.evaluate("(details) => details.open")


def test_main_menu_filter_does_not_change_saved_state(open_page):
    page = open_page()
    menu = page.get_by_role("navigation", name="Main menu")
    field = menu.get_by_role("searchbox", name="Filter pages")
    field.fill("quotes")
    expect(menu.get_by_role("link", name="Quotes")).to_be_visible()
    page.reload()
    expect(field).to_have_value("")
    expect(menu.get_by_role("link", name="Examples", exact=True)).to_be_visible()
    expect(menu.get_by_role("link", name="Quotes")).to_be_hidden()


def test_main_menu_filter_on_mobile(open_page):
    page = open_page(viewport="mobile")
    page.get_by_role("button", name="Site navigation").click()
    dialog = page.get_by_role("dialog")
    field = dialog.get_by_role("searchbox", name="Filter pages")
    field.fill("quotes")
    expect(dialog.get_by_role("link", name="Quotes")).to_be_visible()
    page.keyboard.press("Escape")
    expect(field).to_be_visible()
    expect(field).to_have_value("")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()


def test_main_menu_hover_distinguishes_link_and_toggle(open_page):
    page = open_page()
    menu = page.get_by_role("navigation", name="Main menu")
    link = menu.get_by_role("link", name="Examples", exact=True)
    toggle = menu.get_by_label("Subpages of Examples", exact=True).locator(
        ".toctree-toggle"
    )
    transparent = "rgba(0, 0, 0, 0)"
    link.hover()
    expect(link).not_to_have_css("background-color", transparent)
    expect(toggle).to_have_css("background-color", transparent)
    toggle.hover()
    expect(link).to_have_css("background-color", transparent)
    expect(toggle).not_to_have_css("background-color", transparent)


@pytest.mark.parametrize("usage", ["mouse", "keyboard"])
def test_tabs_do_not_move_when_switching(open_page, usage):
    page = open_page("examples/tabs-and-cards")
    tabs = page.locator(".sd-tab-set")
    labels = tabs.locator("> label")
    contents = tabs.locator("> .sd-tab-content")

    def positions():
        return [
            label.bounding_box()["y"] for label in labels.all()
        ], tabs.bounding_box()

    before = positions()
    assert len(set(before[0])) == 1
    if usage == "mouse":
        labels.nth(1).click()
    else:
        tabs.locator("> input").first.focus()
        page.keyboard.press("ArrowRight")
    expect(contents.nth(1)).to_be_visible()
    expect(contents.first).to_be_hidden()
    assert positions() == before


def test_source_links_stay_within_signatures(open_page):
    page = open_page("examples/autodoc", "mobile")
    signatures = page.locator("dt:has(> a > .viewcode-link)")
    assert signatures.count()
    for signature in signatures.all():
        box = signature.bounding_box()
        link = signature.locator(".viewcode-link").bounding_box()
        assert link["y"] + link["height"] <= box["y"] + box["height"] + 1


def test_items_in_the_sidebar_are_aligned(open_page):
    page = open_page()
    menu = page.get_by_role("navigation", name="Main menu")
    items = [
        page.locator("#pst-collapse-sidebar-button"),
        menu.locator(".wagtail-menu-filter .bd-search"),
        menu.get_by_role("link", name="Usage", exact=True),
    ]
    boxes = [item.bounding_box() for item in items]
    assert len({box["x"] for box in boxes}) == 1
    assert len({box["x"] + box["width"] for box in boxes}) == 1


def test_main_menu_shows_current_page(open_page):
    page = open_page(NESTED_PAGE)
    current = page.get_by_role("navigation", name="Main menu").locator(
        "[aria-current=page]"
    )
    expect(current).to_be_visible()
    expect(current).to_have_text("Great-grandchild")


@pytest.mark.parametrize("width", [1200, 1920, 2560])
def test_sidebars_are_at_the_edges_of_the_screen(open_page, width):
    page = open_page("customizing")
    page.set_viewport_size({"width": width, "height": 900})
    left = page.locator("#pst-primary-sidebar").bounding_box()
    article = page.locator(".bd-article-container").bounding_box()
    right = page.locator("#pst-secondary-sidebar").bounding_box()
    # The width without the scrollbar of the page.
    page_width = page.evaluate("document.body.getBoundingClientRect().width")
    assert left["x"] == 0
    assert right["x"] + right["width"] == pytest.approx(page_width, abs=1)
    space_before = article["x"] - (left["x"] + left["width"])
    space_after = right["x"] - (article["x"] + article["width"])
    assert space_before == pytest.approx(space_after, abs=1)


@pytest.fixture
def long_page(open_page, make_site):
    """A page with contents that do not fit the sidebar, and a section that collapses."""

    def section(title, underline):
        return f"{title}\n{underline * len(title)}\n\n" + "Text.\n\n" * 10

    index = section("Home", "=") + section("Long", "-") + section("Methods", "~")
    index += "".join(section(f"Method {i}", "^") for i in range(40))
    index += "".join(section(f"Section {i}", "-") for i in range(40))
    conf = """
html_theme = "sphinx_wagtail_theme"
html_theme_options = {"report_issue_url": "https://example.com/issues"}
"""
    output = make_site(conf, index)
    page = open_page(output / "index")
    page.mouse.move(700, 450)
    return page


def scroll_to(page, name):
    heading = page.get_by_role("heading", name=name)
    heading.evaluate("(heading) => heading.scrollIntoView({ behavior: 'instant' })")


@pytest.mark.parametrize("height", [900, 400])
def test_page_contents_follow_the_current_section(long_page, height):
    long_page.set_viewport_size({"width": 1400, "height": height})
    contents = long_page.get_by_role("navigation", name="On this page")
    current = contents.locator("a[aria-current]")
    # Going from Method 39 to Section 0 collapses the methods.
    for name in ["Method 20", "Method 39", "Section 0", "Section 30", "Method 5"]:
        scroll_to(long_page, name)
        expect(current).to_have_text(name)
        expect(current).to_be_in_viewport(ratio=1)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_links_below_long_page_contents_are_visible(long_page, viewport):
    long_page.set_viewport_size(VIEWPORTS[viewport])
    if viewport == "mobile":
        long_page.get_by_role("button", name="On this page").click()
    contents = long_page.get_by_role("navigation", name="On this page")
    link = long_page.get_by_role("link", name="Report an issue")
    expect(link).to_be_in_viewport(ratio=1)
    contents.get_by_role("link", name="Section 39").scroll_into_view_if_needed()
    expect(contents.get_by_role("link", name="Section 39")).to_be_in_viewport(ratio=1)
    expect(link).to_be_in_viewport(ratio=1)
    assert_accessible(long_page)


@pytest.mark.parametrize("usage", ["hover", "keyboard"])
def test_page_contents_do_not_move_while_in_use(long_page, usage):
    contents = long_page.get_by_role("navigation", name="On this page")
    current = contents.locator("a[aria-current]")
    first = contents.get_by_role("link", name="Long")
    if usage == "hover":
        first.hover()
    else:
        long_page.keyboard.press("Tab")
        first.focus()
    scroll_to(long_page, "Section 30")
    expect(current).to_have_text("Section 30")
    expect(current).not_to_be_in_viewport()
    expect(first).to_be_in_viewport()


def test_page_contents_follow_clicked_links(long_page):
    contents = long_page.get_by_role("navigation", name="On this page")
    current = contents.locator("a[aria-current]")
    scroll_to(long_page, "Method 39")
    expect(current).to_have_text("Method 39")
    contents.get_by_role("link", name="Section 5", exact=True).click()
    expect(current).to_have_text("Section 5")
    expect(current).to_be_in_viewport(ratio=1)
    # Focus stays on a clicked link, but that should not stop the contents from moving.
    long_page.mouse.move(700, 450)
    long_page.mouse.wheel(0, 1)
    scroll_to(long_page, "Section 35")
    expect(current).to_have_text("Section 35")
    expect(current).to_be_in_viewport(ratio=1)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_mobile_menu_with_keyboard(open_page, mode):
    page = open_page(NESTED_PAGE, "mobile", mode)
    button = page.get_by_role("button", name="Site navigation")
    button.focus()
    page.keyboard.press("Enter")
    menu = page.get_by_role("dialog").get_by_role("navigation", name="Main menu")
    expect(menu.get_by_role("link", name="Great-grandchild")).to_be_visible()
    assert_accessible(page)
    page.keyboard.press("Escape")
    expect(menu).to_be_hidden()
    expect(button).to_be_focused()


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_search_with_keyboard(open_page, mode):
    page = open_page(mode=mode)
    page.keyboard.press("ControlOrMeta+k")
    field = page.get_by_role("dialog").get_by_role("searchbox")
    expect(field).to_be_focused()
    assert_accessible(page)
    page.keyboard.type("admonitions")
    page.keyboard.press("Enter")
    page.wait_for_url("**/search.html?q=admonitions")
    expect(page.locator("#search-results a").first).to_be_visible()


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_search_as_you_type(open_page, viewport, mode):
    page = open_page(NESTED_PAGE, viewport, mode)
    page.get_by_role("button", name="Search").click()
    page.keyboard.type("admonitions")
    link = page.get_by_role("dialog").get_by_role("link", name="Admonitions").first
    expect(link).to_be_visible()
    assert_accessible(page)
    page.keyboard.press("Tab")
    expect(link).to_be_focused()
    page.keyboard.press("Enter")
    page.wait_for_url("**/examples/admonitions.html*")


def test_search_as_you_type_drops_previous_results(open_page):
    """Sphinx still adds results of the first search when the second one starts."""
    page = open_page()
    page.keyboard.press("ControlOrMeta+k")
    page.evaluate(
        """() => {
            Search.performSearch('theme');
            document.querySelector('#search-results').replaceChildren();
            Search.performSearch('admonitions');
        }"""
    )
    page.wait_for_function(
        """() => {
            const summary = document.querySelector('#search-results .search-summary');
            const count = document.querySelectorAll('#search-results .search > li').length;
            return summary.textContent.includes(`found ${count} pages`);
        }""",
        timeout=5000,
    )


def test_color_mode_with_keyboard(open_page):
    page = open_page()
    page.get_by_role("button", name="Color mode").focus()
    page.keyboard.press("Enter")
    auto = page.get_by_role("button", name="System Settings")
    dark = page.get_by_role("button", name="Dark")
    expect(auto).to_have_attribute("aria-pressed", "true")
    expect(dark).to_have_attribute("aria-pressed", "false")
    assert_accessible(page)
    dark.focus()
    page.keyboard.press("Enter")
    page.get_by_role("button", name="Color mode").click()
    expect(auto).to_have_attribute("aria-pressed", "false")
    expect(dark).to_have_attribute("aria-pressed", "true")
    assert_accessible(page)
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")


class Server(ThreadingHTTPServer):
    # The default is too low for all files that a page loads at once.
    request_queue_size = 128


@contextmanager
def serve(folder):
    """Start a server, as browsers do not allow fetching from file URLs."""
    # Use a subfolder, like Read the Docs.
    handler = partial(SimpleHTTPRequestHandler, directory=folder.parent)
    with Server(("localhost", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield f"http://localhost:{server.server_port}/{folder.name}/"
        server.shutdown()


@pytest.fixture
def server_url(docs_html):
    with serve(docs_html) as url:
        yield url


@pytest.fixture
def copy_page(browser, server_url):
    context = browser.new_context(
        viewport=VIEWPORTS["desktop"],
        base_url=server_url,
        permissions=["clipboard-read", "clipboard-write"],
    )
    page = context.new_page()
    page.goto("examples/headings.html")
    yield page
    context.close()


@pytest.fixture
def pagefind_page(browser, server_url):
    context = browser.new_context(base_url=server_url)
    yield context.new_page()
    context.close()


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_pagefind_dialog(pagefind_page, viewport, mode):
    page = pagefind_page
    page.emulate_media(color_scheme=mode, reduced_motion="reduce")
    page.set_viewport_size(VIEWPORTS[viewport])
    page.goto(f"{NESTED_PAGE}.html")
    page.get_by_role("button", name="Search").click()
    dialog = page.get_by_role("dialog")
    # Sphinx does not find misspelled words.
    page.keyboard.type("admonitons")
    link = dialog.get_by_role("link", name="Admonitions", exact=True).first
    expect(link).to_be_visible()
    assert_accessible(page)
    link.click()
    page.wait_for_url("**/examples/admonitions.html")


def test_pagefind_queries(browser, make_site):
    conf = (
        'html_theme = "sphinx_wagtail_theme"\n'
        'html_theme_options = {"search_engine": "pagefind"}\n'
    )
    api = """
API
===

.. py:module:: example.admin

.. py:class:: Panel

   .. py:method:: serve()

.. py:function:: construct_main_menu()

.. py:function:: in_menu()
"""
    files = {
        "api.rst": api,
        "customizing.rst": "Customizing pages\n=================\n\nChange the editor.\n",
        "old.rst": "Old notes\n=========\n\nYou can customise things.\n",
    }
    index = "Home\n====\n\n.. toctree::\n\n   api\n   customizing\n   old\n"
    expected = {
        "how do I customise the editor": "Customizing pages",
        "main_menu": "example.admin.construct_main_menu",
        "serve()": "example.admin.Panel.serve",
        "example.admin": "API",
    }
    with serve(make_site(conf, index, files=files)) as url:
        page = browser.new_page()
        for query, result in expected.items():
            page.goto(f"{url}search.html?{urlencode({'q': query})}")
            results = page.locator("#search-results .search > li > a")
            expect(results.first).to_have_text(result)
        page.close()


def test_pagefind_shows_topic_before_objects(browser, make_site):
    conf = (
        'html_theme = "sphinx_wagtail_theme"\n'
        'html_theme_options = {"search_engine": "pagefind"}\n'
    )
    names = [f"{verb}_snippet_{i}" for verb in ("before", "after") for i in range(10)]
    hooks = "".join(f"{name}\n{'-' * 20}\n\nA snippet hook.\n\n" for name in names)
    files = {
        "hooks.rst": f"Hooks\n=====\n\n{hooks}",
        "snippets.rst": f"Snippets\n========\n\n{'Reusable content for a site. ' * 20}",
    }
    index = "Home\n====\n\n.. toctree::\n\n   hooks\n   snippets\n"
    with serve(make_site(conf, index, files=files)) as url:
        page = browser.new_page()
        page.goto(url)
        page.keyboard.press("ControlOrMeta+k")
        page.keyboard.type("snippets")
        results = page.locator("#search-results .search > li > a")
        expect(results.first).to_have_text("Snippets")
        page.close()


@pytest.fixture
def search(pagefind_page):
    """Search on the search page, and return the links of the results."""

    def search(query):
        pagefind_page.goto(f"search.html?{urlencode({'q': query})}")
        return pagefind_page.locator("#search-results .search > li > a")

    return search


@pytest.mark.parametrize(
    "query", ["Page.get_children", "Page.get_children()", "page_demo.Page.get_children"]
)
def test_pagefind_finds_dotted_names(search, query):
    expect(search(query).first).to_have_text("page_demo.Page.get_children")


@pytest.mark.parametrize(
    ("query", "corrected", "result"),
    [
        ("admonishons", "admonitions", "Admonitions"),
        ("get_childern", "get_children", "page_demo.Page.get_children"),
        # Incomplete words, as the stem of these is not the start of the complete word.
        ("admoniti", "admonitions", "Admonitions"),
    ],
)
def test_pagefind_corrects_misspelled_words(
    pagefind_page, search, query, corrected, result
):
    expect(search(query).first).to_have_text(result)
    summary = pagefind_page.locator("#search-results").get_by_role("status")
    expect(summary).to_contain_text(f"Showing results for “{corrected}”")


def test_pagefind_corrects_words_in_headings_and_ranks_phrases(browser, make_site):
    conf = (
        'html_theme = "sphinx_wagtail_theme"\n'
        'html_theme_options = {"search_engine": "pagefind", '
        '"search_page_weights": {"a_old": 0.1}}\n'
    )
    files = {
        "a_old.rst": "Old\n===\n\nNotes on rich text, and as such. Multi-site.\n",
        "backends.rst": (
            "Backends\n========\n\nElasticsearch\n-------------\n\nFast.\n\n"
            f"Right\n-----\n\nMySQL {'and more ' * 50} light.\n"
        ),
        "editor.rst": "Rich text\n=========\n\nWrite rich text here.\n",
    }
    index = "Home\n====\n\n.. toctree::\n\n   a_old\n   backends\n   editor\n"
    expected = {
        "elasticsaerch": ("Backends", "Showing results for “elasticsearch”"),
        '"rich text"': ("Rich text", "Search finished"),
        "multisite": ("Old", "Search finished"),
        # The excerpt does not have all words, but these are not misspelled.
        "mysql light": ("Backends", "Search finished"),
        "asdfghjkl backends": ("Backends", "Showing results for “backends”"),
    }
    with serve(make_site(conf, index, files=files)) as url:
        page = browser.new_page()
        results = page.locator("#search-results .search > li > a")
        summary = page.locator("#search-results").get_by_role("status")
        for query, (result, text) in expected.items():
            page.goto(f"{url}search.html?{urlencode({'q': query})}")
            expect(results.first).to_have_text(result)
            expect(summary).to_contain_text(text)
            is_changed = text.startswith("Showing")
            assert ("Showing results for" in summary.inner_text()) == is_changed
        # Pagefind on its own finds `as`.
        page.goto(f"{url}search.html?q=asdfghjkl")
        expect(summary).to_contain_text("did not match any documents")
        expect(results).to_have_count(0)
        page.close()


def test_pagefind_does_not_correct_other_words(pagefind_page, search):
    expect(search("admonition").first).to_be_visible()
    summary = pagefind_page.locator("#search-results").get_by_role("status")
    expect(summary).to_contain_text("Search finished")
    expect(summary).not_to_contain_text("Showing results for")


def fail_first_request(page, pattern):
    """Abort the first request that matches, and return a list of all of them."""
    requests = []

    def handle(route):
        requests.append(route.request.url)
        if len(requests) == 1:
            route.abort()
        else:
            route.continue_()

    page.route(pattern, handle)
    return requests


def test_pagefind_skips_results_that_fail_to_load(pagefind_page, search):
    warnings = []
    pagefind_page.on("console", lambda message: warnings.append(message.text))
    requests = fail_first_request(pagefind_page, "**/_pagefind/fragment/*")
    expect(search("page").first).to_be_visible()
    assert len(requests) > 1
    assert not [text for text in warnings if "Pagefind is not available" in text]


@pytest.mark.parametrize("is_available", [True, False])
@pytest.mark.parametrize("path", [f"{NESTED_PAGE}.html", "search.html"])
def test_pagefind_loads_sphinx_index_only_if_needed(pagefind_page, path, is_available):
    page = pagefind_page
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    if not is_available:
        page.route("**/_pagefind/**", lambda route: route.abort())
    if path == "search.html":
        page.goto(f"{path}?q=admonitions")
    else:
        page.goto(path)
        page.keyboard.press("ControlOrMeta+k")
        page.keyboard.type("admonitions")
    link = page.locator("#search-results .search > li > a").first
    expect(link).to_be_visible()
    count = len([url for url in requests if url.endswith("searchindex.js")])
    assert count == (0 if is_available else 1)
    link.click()
    page.wait_for_url("**/examples/admonitions.html*")


def test_pagefind_loads_again_after_failing(pagefind_page):
    page = pagefind_page
    requests = fail_first_request(page, "**/_pagefind/pagefind-entry.json*")
    page.goto(f"{NESTED_PAGE}.html")
    page.keyboard.press("ControlOrMeta+k")
    with page.expect_console_message(
        lambda message: "Pagefind is not available" in message.text
    ):
        page.keyboard.type("admonitions")
    page.get_by_role("dialog").get_by_role("searchbox").fill("")
    page.keyboard.type("get_childern")
    # Sphinx does not correct words.
    summary = page.locator("#search-results").get_by_role("status")
    expect(summary).to_contain_text("Showing results for “get_children”")
    assert len(requests) > 1


def test_pagefind_search_page(pagefind_page):
    page = pagefind_page
    page.goto("search.html?q=get_children")
    results = page.locator("#search-results .search > li > a")
    expect(results.first).to_have_text("page_demo.Page.get_children")
    summary = page.locator("#search-results").get_by_role("status")
    expect(summary).to_contain_text("Search finished")
    assert_accessible(page)
    results.first.click()
    page.wait_for_url("**/examples/autodoc.html#page_demo.Page.get_children")


def test_copy_page(copy_page, docs_html):
    menu = copy_page.get_by_role("group", name="Copy page")
    menu.get_by_role("button", name="Copy page").click()
    expect(menu.get_by_role("status")).to_have_text("Copied")
    markdown = (docs_html / "examples/headings.html.md").read_text()
    assert copy_page.evaluate("navigator.clipboard.readText()") == markdown


def test_copy_markdown_link(copy_page):
    menu = copy_page.get_by_role("group", name="Copy page")
    menu.get_by_role("button", name="More options").click()
    menu.get_by_role("button", name="Copy Markdown link").click()
    expect(menu.get_by_role("status")).to_have_text("Copied")
    url = copy_page.evaluate("navigator.clipboard.readText()")
    assert url == f"{copy_page.url}.md"


def test_copy_page_failure(copy_page):
    copy_page.route("**/*.md", lambda route: route.fulfill(status=404))
    menu = copy_page.get_by_role("group", name="Copy page")
    menu.get_by_role("button", name="Copy page").click()
    expect(menu.get_by_role("status")).to_have_text("Copy failed")


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_copy_page_menu_with_keyboard(open_page, viewport, mode):
    page = open_page("examples/headings", viewport, mode)
    toggle = page.get_by_role("button", name="More options")
    toggle.focus()
    page.keyboard.press("Enter")
    link = page.get_by_role("link", name="View page Markdown")
    expect(link).to_be_in_viewport(ratio=1)
    assert_accessible(page)
    page.keyboard.press("Escape")
    expect(link).to_be_hidden()
    expect(toggle).to_be_focused()
