import re

import sphinx_wagtail_theme


def test_theme_info():
    assert isinstance(sphinx_wagtail_theme.__version__, str)
    assert len(sphinx_wagtail_theme.__version__) >= 5


def test_module_methods():
    assert isinstance(sphinx_wagtail_theme.get_html_theme_path(), str)


def test_add_image_loading_attrs():
    add_attrs = sphinx_wagtail_theme._add_image_loading_attrs

    assert (
        add_attrs('<img alt="pic" src="a.png" />')
        == '<img alt="pic" src="a.png" loading="lazy" decoding="async" />'
    )
    assert (
        add_attrs('<img alt="pic" src="a.png">')
        == '<img alt="pic" src="a.png" loading="lazy" decoding="async">'
    )
    assert (
        add_attrs('<img alt="pic" src="a.png" loading="eager" />')
        == '<img alt="pic" src="a.png" loading="eager" decoding="async" />'
    )
    assert (
        add_attrs('<img alt="pic" src="a.png" decoding="sync" />')
        == '<img alt="pic" src="a.png" decoding="sync" loading="lazy" />'
    )
    assert (
        add_attrs('<img alt="pic" src="a.png" loading="eager" decoding="sync" />')
        == '<img alt="pic" src="a.png" loading="eager" decoding="sync" />'
    )
    assert (
        add_attrs('<img alt="loading=fast decoding=sync" src="a.png" />')
        == '<img alt="loading=fast decoding=sync" src="a.png" loading="lazy" decoding="async" />'
    )
    assert (
        add_attrs('<img data-loading="custom" data-decoding="custom" src="a.png" />')
        == '<img data-loading="custom" data-decoding="custom" src="a.png" loading="lazy" decoding="async" />'
    )
    assert add_attrs('<!-- <img src="a.png" /> -->') == '<!-- <img src="a.png" /> -->'
    assert add_attrs("<code>&lt;img src=&quot;a.png&quot;&gt;</code>") == (
        "<code>&lt;img src=&quot;a.png&quot;&gt;</code>"
    )
    assert (
        add_attrs('<img alt="a > b" src="a.png" />')
        == '<img alt="a > b" src="a.png" loading="lazy" decoding="async" />'
    )
    assert (
        add_attrs('<img\n  alt="pic"\n  src="a.png"\n/>')
        == '<img\n  alt="pic"\n  src="a.png" loading="lazy" decoding="async" />'
    )
    assert (
        add_attrs('<IMG SRC="a.png"/>')
        == '<IMG SRC="a.png" loading="lazy" decoding="async" />'
    )
    assert (
        add_attrs('<img src="a.png" loading=eager>')
        == '<img src="a.png" loading=eager decoding="async">'
    )
    for raw in (
        '<script>const s = "<img src=\\"x.png\\">";</script>',
        "<script>const s = '<img src=\"x.png\">';</script>",
        '<style>/* <img src="x.png"> */</style>',
        '<textarea><img src="x.png"></textarea>',
        '<title><img src="x.png"></title>',
        '<xmp><img src="x.png"></xmp>',
    ):
        assert add_attrs(raw) == raw


def test_update_context_handles_missing_and_empty_body():
    class _FakeEnv:
        metadata = {"index": {"template": "sitemap.html"}}

    class _FakeBuilder:
        env = _FakeEnv()

    class _FakeApp:
        builder = _FakeBuilder()

    ctx = {}
    assert (
        sphinx_wagtail_theme.update_context(_FakeApp(), "index", "page.html", ctx, None)
        == "sitemap.html"
    )
    assert "body" not in ctx

    ctx = {"body": ""}
    sphinx_wagtail_theme.update_context(_FakeApp(), "other", "page.html", ctx, None)
    assert ctx["body"] == ""


def test_sphinx_build_adds_lazy_loading_and_preserves_logo(tmp_path):
    from sphinx.application import Sphinx

    srcdir = tmp_path / "src"
    outdir = tmp_path / "out"
    doctreedir = tmp_path / "doctrees"
    srcdir.mkdir()
    (srcdir / "tiny.png").write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00"
        b"\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    (srcdir / "conf.py").write_text(
        'extensions = ["sphinx_wagtail_theme", "myst_parser"]\n'
        'html_theme = "sphinx_wagtail_theme"\n'
        'project = "Test"\n'
    )
    (srcdir / "index.rst").write_text(
        "Test\n"
        "====\n\n"
        ".. toctree::\n\n"
        "   myst_page\n\n"
        ".. image:: tiny.png\n"
        "   :alt: Default image\n\n"
        ".. image:: tiny.png\n"
        "   :alt: Opt-out image\n"
        "   :loading: link\n\n"
        ".. image:: tiny.png\n"
        "   :alt: Embed image\n"
        "   :loading: embed\n\n"
        ".. raw:: html\n\n"
        '   <img src="raw.png" alt="Raw image" />\n'
        '   <img src="eager.png" alt="Eager raw" loading="eager" decoding="sync" />\n'
    )
    (srcdir / "myst_page.md").write_text(
        "# MyST Page\n\n"
        "![MyST image](tiny.png)\n\n"
        "```{figure} tiny.png\n"
        ":alt: MyST figure\n\n"
        "Caption text\n"
        "```\n"
    )

    app = Sphinx(
        srcdir=str(srcdir),
        confdir=str(srcdir),
        outdir=str(outdir),
        doctreedir=str(doctreedir),
        buildername="html",
    )
    app.build()

    html = (outdir / "index.html").read_text()
    assert re.search(
        r'<img[^>]*alt="Default image"[^>]*loading="lazy"[^>]*decoding="async"', html
    )
    assert re.search(
        r'<img[^>]*alt="Opt-out image"[^>]*loading="eager"[^>]*decoding="async"', html
    )
    assert re.search(
        r'<img[^>]*alt="Embed image"[^>]*loading="eager"[^>]*decoding="async"', html
    )
    assert re.search(
        r'<img[^>]*alt="Raw image"[^>]*loading="lazy"[^>]*decoding="async"', html
    )
    assert (
        '<img src="eager.png" alt="Eager raw" loading="eager" decoding="sync" />'
        in html
    )
    logo_match = re.search(r'<img[^>]*class="logo-img"[^>]*>', html)
    assert logo_match
    assert "loading=" not in logo_match.group(0)
    assert "decoding=" not in logo_match.group(0)

    myst_html = (outdir / "myst_page.html").read_text()
    assert re.search(
        r'<img[^>]*alt="MyST image"[^>]*loading="lazy"[^>]*decoding="async"', myst_html
    )
    assert re.search(
        r'<img[^>]*alt="MyST figure"[^>]*loading="lazy"[^>]*decoding="async"', myst_html
    )


def test_sphinx_non_html_builder_unaffected(tmp_path):
    from sphinx.application import Sphinx

    srcdir = tmp_path / "src"
    outdir = tmp_path / "text"
    doctreedir = tmp_path / "doctrees"
    srcdir.mkdir()
    (srcdir / "conf.py").write_text(
        'extensions = ["sphinx_wagtail_theme"]\n'
        'html_theme = "sphinx_wagtail_theme"\n'
        'project = "Test"\n'
    )
    (srcdir / "index.rst").write_text("Hello\n=====\n\nWorld.\n")

    app = Sphinx(
        srcdir=str(srcdir),
        confdir=str(srcdir),
        outdir=str(outdir),
        doctreedir=str(doctreedir),
        buildername="text",
    )
    app.build()
    assert "World." in (outdir / "index.txt").read_text()
