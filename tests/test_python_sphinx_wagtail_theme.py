import pathlib

from sphinx.application import Sphinx

import sphinx_wagtail_theme


def test_theme_info():
    assert isinstance(sphinx_wagtail_theme.__version__, str)
    assert len(sphinx_wagtail_theme.__version__) >= 5


def test_module_methods():
    assert isinstance(sphinx_wagtail_theme.get_html_theme_path(), str)


def test_image_lightbox_markup(tmp_path):
    srcdir = tmp_path / "src"
    outdir = tmp_path / "out"
    doctreedir = tmp_path / "doctrees"
    srcdir.mkdir()

    (srcdir / "conf.py").write_text(
        'extensions = ["sphinx_wagtail_theme"]\nhtml_theme = "sphinx_wagtail_theme"\n',
        encoding="utf-8",
    )
    (srcdir / "index.rst").write_text("Test\n====\n\nHello.\n", encoding="utf-8")

    app = Sphinx(
        srcdir=str(srcdir),
        confdir=str(srcdir),
        outdir=str(outdir),
        doctreedir=str(doctreedir),
        buildername="html",
    )
    app.build()

    html = pathlib.Path(outdir / "index.html").read_text(encoding="utf-8")
    assert 'id="image-lightbox"' in html
    assert "data-lightbox-trigger-template" in html
