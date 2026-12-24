import subprocess
import sys
from pathlib import Path

import pytest
from filelock import FileLock

DOCS_DIR = Path(__file__).parent.parent / "docs"


def build(source, output, builder="html"):
    """Build in a separate process, as Sphinx keeps global state."""
    result = subprocess.run(
        [
            sys.executable,
            *("-m", "sphinx", "-q", "--fail-on-warning", "--keep-going"),
            *("-b", builder, "-d", output.with_name(f"{output.name}-doctrees")),
            *(source, output),
        ],
        # `-m` adds the current folder to the import path. Avoid the root of the repository,
        # as it could contain outdated build metadata of this package.
        cwd=source,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return output


@pytest.fixture(scope="session")
def docs_html(tmp_path_factory, worker_id):
    """The theme's own docs, built once and shared by all pytest-xdist workers."""
    root = tmp_path_factory.getbasetemp()
    if worker_id != "master":
        root = root.parent
    output = root / "docs-html"
    with FileLock(root / "docs-html.lock"):
        if not (output / "index.html").exists():
            build(DOCS_DIR, output)
    return output


@pytest.fixture
def make_site(tmp_path):
    """Build a small site with the given ``conf.py`` and return its output folder."""

    def make_site(conf, index="Home\n====\n", builder="html", files=None):
        source = tmp_path / "source"
        source.mkdir()
        (source / "conf.py").write_text(conf)
        (source / "index.rst").write_text(index)
        for name, content in (files or {}).items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return build(source, tmp_path / "output", builder)

    return make_site
