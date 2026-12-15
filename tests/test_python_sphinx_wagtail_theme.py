import pathlib
import re

import sphinx_wagtail_theme


def _relative_luminance(hex_color):
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    channels = [int(hex_color[i:][:2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(fg, bg):
    l1, l2 = _relative_luminance(fg), _relative_luminance(bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def _extract_color(css, selector_pattern, prop="color"):
    match = re.search(
        rf"(?:^|[}};\s]){selector_pattern}\s*\{{[^}}]*?(?<![-\w]){prop}:\s*(#[0-9a-fA-F]{{3,6}})",
        css,
    )
    assert match, f"Missing {prop} for {selector_pattern}"
    return match.group(1)


def test_theme_info():
    assert isinstance(sphinx_wagtail_theme.__version__, str)
    assert len(sphinx_wagtail_theme.__version__) >= 5


def test_module_methods():
    assert isinstance(sphinx_wagtail_theme.get_html_theme_path(), str)


def test_callout_contrast_wcag_aa():
    css_path = (
        pathlib.Path(sphinx_wagtail_theme.__file__).parent / "static/dist/theme.css"
    )
    assert css_path.exists(), "Compiled theme.css not found; run make frontend first"
    css = " ".join(css_path.read_text().split())

    code_fg = _extract_color(css, r"code")
    dark_code_fg = _extract_color(css, r"body\.theme-dark\s+code")

    light_callouts = [
        r"\.versionadded",
        r"\.versionchanged",
        r"\.deprecated",
        r"\.admonition",
        r"\.admonition\.hint,\s*\.admonition\.note",
        r"\.admonition\.caution,\s*\.admonition\.warning,\s*\.admonition\.attention",
        r"\.admonition\.danger,\s*\.admonition\.error",
        r"\.admonition\.important,\s*\.admonition\.seealso,\s*\.admonition\.tip",
    ]
    for selector in light_callouts:
        bg = _extract_color(css, selector, "background-color")
        assert _contrast_ratio(code_fg, bg) >= 4.5

    dark_callouts = [
        r"body\.theme-dark\s+\.versionadded",
        r"body\.theme-dark\s+\.versionchanged",
        r"body\.theme-dark\s+\.deprecated",
        r"body\.theme-dark\s+\.admonition",
        r"body\.theme-dark\s+\.admonition\.hint,\s*body\.theme-dark\s+\.admonition\.note",
        (
            r"body\.theme-dark\s+\.admonition\.caution,\s*"
            r"body\.theme-dark\s+\.admonition\.warning,\s*"
            r"body\.theme-dark\s+\.admonition\.attention"
        ),
        r"body\.theme-dark\s+\.admonition\.danger,\s*body\.theme-dark\s+\.admonition\.error",
        (
            r"body\.theme-dark\s+\.admonition\.important,\s*"
            r"body\.theme-dark\s+\.admonition\.seealso,\s*"
            r"body\.theme-dark\s+\.admonition\.tip"
        ),
    ]
    for selector in dark_callouts:
        bg = _extract_color(css, selector, "background-color")
        assert _contrast_ratio(dark_code_fg, bg) >= 4.5

    for title_selector in [
        r"\.versionadded\s+\.versionmodified",
        (
            r"\.admonition\.important\s+\.admonition-title,\s*"
            r"\.admonition\.seealso\s+\.admonition-title,\s*"
            r"\.admonition\.tip\s+\.admonition-title"
        ),
    ]:
        title_fg = _extract_color(css, title_selector, "color")
        title_bg = _extract_color(css, title_selector, "background-color")
        assert _contrast_ratio(title_fg, title_bg) >= 4.5
