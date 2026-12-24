import sys

import pytest
from bs4 import BeautifulSoup

from sphinx_wagtail_theme.linkcode import github_linkcode_resolve

REPOSITORY_URL = "https://github.com/wagtail/example"
FILES = {
    "__init__.py": """\
from json import JSONDecoder

from . import missing_from_source
from .base import LIMIT, Base as Renamed, Moved, helper
""",
    "missing_from_source.py": "",
    "base.py": """\
import functools
from json import JSONDecoder

LIMIT = 1


class Base(JSONDecoder):
    option: bool = True

    def __init__(self):
        self.option = False
        self.instance_attribute = 1

    @property
    def prop(self):
        pass

    @prop.setter
    def prop(self, value):
        pass

    class Nested:
        async def method(self):
            pass


class Moved:
    moved_option = 1


Moved.__module__ = "linkcode_example"

try:
    import does_not_exist
except ImportError:

    @functools.cache
    def helper():
        pass
""",
    "child.py": """\
from .base import Base


class Child(Base):
    pass
""",
    "broken.py": "raise RuntimeError\n",
}


@pytest.fixture
def example(tmp_path, monkeypatch):
    package = tmp_path / "linkcode_example"
    package.mkdir()
    for name, content in FILES.items():
        (package / name).write_text(content)
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delenv("READTHEDOCS_GIT_COMMIT_HASH", raising=False)
    yield
    for name in [name for name in sys.modules if name.startswith("linkcode_example")]:
        del sys.modules[name]


def resolve(module, fullname, domain="py", **kwargs):
    kwargs = {"packages": ["linkcode_example"], **kwargs}
    linkcode_resolve = github_linkcode_resolve(REPOSITORY_URL, **kwargs)
    return linkcode_resolve(domain, {"module": module, "fullname": fullname})


@pytest.mark.parametrize(
    ("module", "fullname", "source"),
    [
        (".base", "LIMIT", "LIMIT = 1"),
        (".base", "Base", "class Base"),
        (".base", "Base.option", "option: bool"),
        (".base", "Base.instance_attribute", "self.instance_attribute"),
        (".base", "Base.prop", "def prop(self):"),
        (".base", "Base.Nested.method", "async def method"),
        (".base", "helper", "def helper"),
        # Imported from another module
        ("", "LIMIT", "LIMIT = 1"),
        ("", "Renamed.option", "option: bool"),
        ("", "Moved", "class Moved"),
        ("", "Moved.moved_option", "moved_option = 1"),
        # Inherited
        (".child", "Child.prop", "def prop(self):"),
        (".child", "Child.instance_attribute", "self.instance_attribute"),
        # The module includes a class, or the name includes the module
        (".base.Base", "Nested", "class Nested"),
        (None, "linkcode_example.base.Base.option", "option: bool"),
        (".child", "linkcode_example.base.Base", "class Base"),
    ],
)
def test_resolve(example, module, fullname, source):
    lines = FILES["base.py"].splitlines()
    line = next(i for i, text in enumerate(lines, 1) if source in text)
    module = "" if module is None else f"linkcode_example{module}"
    assert resolve(module, fullname) == (
        f"{REPOSITORY_URL}/blob/main/linkcode_example/base.py#L{line}"
    )


@pytest.mark.parametrize(
    ("module", "fullname"),
    [
        ("", "Base"),
        ("json", "JSONDecoder"),
        ("linkcode_example", "JSONDecoder"),
        ("linkcode_example", "missing_from_source.nothing"),
        ("linkcode_example", "missing_from_source"),
        ("linkcode_example.base", "Base.decode"),
        ("linkcode_example.base", "Base.nothing"),
        ("linkcode_example.broken", "Thing"),
        ("linkcode_example.nothing", "Thing"),
    ],
)
def test_no_link(example, module, fullname):
    assert resolve(module, fullname) is None


def test_other_domains(example):
    info = {"object": "linkcode_example", "fullname": "LIMIT"}
    linkcode_resolve = github_linkcode_resolve(REPOSITORY_URL, ["linkcode_example"])
    assert linkcode_resolve("js", info) is None


def test_ref_and_source_dir(example, monkeypatch):
    path = "linkcode_example/base.py#L4"
    monkeypatch.setenv("READTHEDOCS_GIT_COMMIT_HASH", "abc123")
    assert resolve("linkcode_example", "LIMIT", source_dir="src/") == (
        f"{REPOSITORY_URL}/blob/abc123/src/{path}"
    )
    assert resolve("linkcode_example", "LIMIT", ref="v1.0") == (
        f"{REPOSITORY_URL}/blob/v1.0/{path}"
    )


def test_theme_docs(docs_html):
    html = (docs_html / "examples" / "autodoc.html").read_text()
    signature = BeautifulSoup(html, "html.parser").find(id="page_demo.Page.url")
    link = signature.select_one("a:has(.viewcode-link)")
    assert "/docs/_ext/page_demo.py#L" in link["href"]
