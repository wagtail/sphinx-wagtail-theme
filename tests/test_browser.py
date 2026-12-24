"""Accessibility and interaction tests, on the theme's own docs."""

import os
import re
from pathlib import Path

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


def test_main_menu_shows_current_page(open_page):
    page = open_page(NESTED_PAGE)
    current = page.get_by_role("navigation", name="Main menu").locator(
        "[aria-current=page]"
    )
    expect(current).to_be_visible()
    expect(current).to_have_text("Great-grandchild")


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


@pytest.mark.parametrize("trigger", ["click", "keyboard"])
@pytest.mark.parametrize("enabled", [True, False])
def test_read_the_docs_search(open_page, trigger, enabled):
    page = open_page()
    page.evaluate(
        """(enabled) => {
            window.searchCount = 0;
            document.addEventListener('readthedocs-search-show', () => {
                window.searchCount += 1;
            });
            const data = { addons: { search: { enabled } } };
            document.dispatchEvent(
                new CustomEvent('readthedocs-addons-data-ready', {
                    detail: { data: () => data },
                }),
            );
        }""",
        enabled,
    )
    if trigger == "click":
        page.get_by_role("button", name="Search").click()
    else:
        page.keyboard.press("ControlOrMeta+k")
    dialog = page.locator("#pst-search-dialog")
    if enabled:
        expect(dialog).to_be_hidden()
    else:
        expect(dialog).to_be_visible()
    assert page.evaluate("window.searchCount") == int(enabled)


def test_color_mode_with_keyboard(open_page):
    page = open_page()
    page.get_by_role("button", name="Color mode").focus()
    page.keyboard.press("Enter")
    page.get_by_role("button", name="Dark").focus()
    page.keyboard.press("Enter")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
