"""Detect when a template that we override has changed in the parent theme."""

from hashlib import sha256
from pathlib import Path

import pydata_sphinx_theme

import sphinx_wagtail_theme

PARENT = Path(pydata_sphinx_theme.__file__).parent / "theme/pydata_sphinx_theme"

# The parent theme's templates that we replace, and the hash of the version that ours
# is based on. When one changes, compare the two versions, apply any relevant changes
# to our template, and update the hash.
OVERRIDES = {
    "components/search-button-field.html": "db2b6c1dc506514d615374a4ccd6f76a354de5150da928190c04fede3cc11e92",
    # Intentionally empty in this theme, as search is in the header.
    "components/searchbox.html": "a6e27b8cba9940585a908ad63ea6948a735d1ae1c3095359feeb0fda574e2a02",
    # Ours extend these, to remove the script with Sphinx's index if Pagefind is on.
    "layout.html": "83e60dd09ad88ede51e53365b454a96ddd5fefd9ca5b43710ac0c470e25e18ac",
    "search.html": "098d19aa34f7874cf084d8285df89fb61c15e88b67ea98a43c989c88146ba65b",
}


def get_templates(folder):
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*.html")}


def test_overrides_are_listed():
    # `components` is separate from the theme, see setup() in the package.
    ours = get_templates(sphinx_wagtail_theme.THEME_DIR) | {
        f"components/{name}"
        for name in get_templates(sphinx_wagtail_theme.PACKAGE_DIR / "components")
    }
    assert ours & get_templates(PARENT) == set(OVERRIDES)


def test_overridden_templates_are_unchanged():
    current = {
        name: sha256((PARENT / name).read_bytes()).hexdigest() for name in OVERRIDES
    }
    assert current == OVERRIDES
