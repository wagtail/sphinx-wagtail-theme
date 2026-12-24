Customizing
===========

The following code snippets can be set in ``conf.py`` to customize the
appearance of your docs. You can also use the options of the
`PyData Sphinx Theme <https://pydata-sphinx-theme.readthedocs.io/en/stable/user_guide/>`_,
which this theme is based on. For example, its
`announcement banner <https://pydata-sphinx-theme.readthedocs.io/en/stable/user_guide/announcements.html>`_.

Project Name & Logo
-------------------

Project name should be set both in Sphinx and in the theme. Logo options are set
for the theme.

.. code-block:: python

   # This is used by Sphinx in many places, such as page title tags.
   project = "My Project"

   # These are options specifically for the Wagtail Theme.
   html_theme_options = dict(
       project_name = "My Project",
       logo = "img/wagtail-logo-circle.svg",
       logo_url = "/",
   )

The path of the logo is relative to the ``_static`` folder. Its size follows from the height
of the header. If you set ``project_name``, the logo is decorative, so it does not need
alternative text. Otherwise, use ``logo_alt``.

The header is light in light mode, and dark in dark mode. If your logo is not visible on both,
use a separate image for each mode, with the `logo option of the PyData Sphinx Theme
<https://pydata-sphinx-theme.readthedocs.io/en/stable/user_guide/branding.html>`_.

GitHub Link
-----------

The GitHub link is used for generating an "Edit on GitHub" link on each page, and a link
to the repository in the header. It should point to your docs folder in your default branch.

.. code-block:: python

   html_theme_options = dict(
       github_url = "https://github.com/wagtail/sphinx_wagtail_theme/blob/main/docs/"
   )

Report an Issue Link
--------------------

Each page also has a "Report an issue" link. By default, it opens a new issue in the
repository of ``github_url``. To use another URL, for example to prefill the fields of an
issue template, set ``report_issue_url``. The URL can contain ``{title}`` and
``{pagename}``, which are replaced with the title and path of the page.

.. code-block:: python

   html_theme_options = dict(
       report_issue_url = "https://github.com/wagtail/sphinx_wagtail_theme/issues/new?title={title}"
   )

To choose which links to show, use the ``secondary_sidebar_items`` option. For example,
this also adds a link to the source of the page:

.. code-block:: python

   html_theme_options = dict(
       secondary_sidebar_items = [
           "page-toc", "edit-this-page", "report-issue", "sourcelink"
       ]
   )

Source Code Links
-----------------

If you document Python code, for example with autodoc, you can link each object to its
source code on GitHub. The theme provides a function that finds the right file and line, for
use with Sphinx's own `linkcode extension
<https://www.sphinx-doc.org/en/master/usage/extensions/linkcode.html>`_:

.. code-block:: python

   from sphinx_wagtail_theme.linkcode import github_linkcode_resolve

   extensions = ["sphinx_wagtail_theme", "sphinx.ext.autodoc", "sphinx.ext.linkcode"]

   linkcode_resolve = github_linkcode_resolve(
       "https://github.com/wagtail/wagtail",
       # Only link to objects that are defined in these top-level packages.
       packages=["wagtail"],
       # The folder that contains the packages, if it is not the root of the repository.
       # source_dir="src",
   )

On Read the Docs, the links point to the commit that the docs are built from, so that the line
numbers stay correct. Elsewhere, they point to the ``main`` branch. To use another branch, tag
or commit, set ``ref``.

This imports your code, like autodoc does. Objects also get a link if you document them by hand,
with directives such as ``py:class``, as long as their full name can be determined. Use
``py:currentmodule`` if the name does not include the module.

Do not combine this with ``sphinx.ext.viewcode``, as that adds its own links to a copy of the
source code in your docs.

Copy Page Menu
--------------

Pages that have a Markdown version, for example to use with AI tools, show a menu to copy
the page as Markdown, copy its link, or view it. This theme does not generate the Markdown.
To do that, install `sphinx-llm <https://pypi.org/project/sphinx-llm/>`_ and add it to your
extensions:

.. code-block:: python

   extensions = ["sphinx_wagtail_theme", "sphinx_llm.txt"]

You can configure it with any of its own settings. Other extensions also work, if they add
a ``<link rel="alternate" type="text/markdown">`` tag to the ``metatags`` of each page.

To add more items to the menu, use these options:

.. code-block:: python

   html_theme_options = dict(
       # A text file with a prompt to copy. The path is relative to the root of
       # the built docs, for example for a file in a folder of html_extra_path.
       copy_page_prompt_url = "prompt.txt",
       copy_page_links = "Agent skills|https://example.com/skills",
   )

To hide the menu, set ``article_header_end`` to an empty list.

.. _search-engine:

Search
------

By default, the theme uses the built-in search of Sphinx. You can use `Pagefind
<https://pagefind.app/>`_ instead. It handles misspelled words, and is usually better at
finding pages by topic. Like the built-in search, it does not need a server. To use it,
install the theme with the ``pagefind`` extra:

.. code-block:: console

   $ pip install "sphinx-wagtail-theme[pagefind]"

Then, enable it in ``conf.py``:

.. code-block:: python

   html_theme_options = dict(
       search_engine = "pagefind",
       # Optional. Show some pages higher or lower in the results. The default is 1.
       # If multiple patterns match the name of a page, the last one applies.
       search_page_weights = {
           "releases/*": 0.3,
           "releases/upgrading": 1,
       },
   )

The results include the documented Python objects, and sections with the name of a setting or
function as their title. To leave out a page, add ``:nosearch:`` to its `metadata
<https://www.sphinx-doc.org/en/master/usage/restructuredtext/field-lists.html#file-wide-metadata>`_.

Pagefind only works when the docs are on a web server. If you open the files directly, the
theme uses the built-in search. It only loads the index of the built-in search in that case.

Header & Footer Links
---------------------

These will be shown in the bars at the top and bottom of the page.

Note that each setting is one long string, with entries separated by commas
within the string. Each comma-separated entry uses a pipe ``|`` character to
separate page title (left of pipe) from URL (right of pipe).

.. code-block:: python

   html_theme_options = dict(
       header_links = "Top 1|http://example.com/one, Top 2|http://example.com/two",
       footer_links = ",".join([
           "About Us|http://example.com/",
           "Contact|http://example.com/contact",
           "Legal|http://example.com/dev/null",
       ]),
    )

To show the footer links in columns, use a dictionary of titles and links instead:

.. code-block:: python

   html_theme_options = dict(
       footer_links = {
           "Community": [
               ("Blog", "http://example.com/blog"),
               ("Events", "http://example.com/events"),
           ],
           "Contributing": [("Roadmap", "http://example.com/roadmap")],
       },
   )

Show Copyright in Footer
------------------------

This is a built-in Sphinx feature which will show the copyright notice in the
footer of your docs.

.. code-block:: python

   copyright = "2021, My Company Inc."
   html_show_copyright = True

Show Date Last Updated
----------------------

This is a built-in Sphinx feature which will show the date the docs were last
rendered in the footer of your docs. Format strings for Python's
`strftime() <https://docs.python.org/3/library/time.html#time.strftime>`_
are valid here. To disable, set to ``None``

.. code-block:: python

   html_last_updated_fmt = "%b %d, %Y"

Show Sphinx Theme in Footer
---------------------------

This built-in Sphinx feature will toggle on or off the "Created using Sphinx Wagtail Theme" in footer. By default it is on. To disable, set to ``False``. Useful if you want to see what version your docs are built with, or want to promote the project.

.. code-block:: python

   html_show_sphinx = False

Custom Fonts & CSS
------------------

The theme uses the fonts of the visitor's system. You can change these, or any other style
of the docs, with a custom CSS file.

Enable custom static files in ``conf.py``:

.. code-block:: python

   # These folders are copied to the documentation's HTML output.
   html_static_path = ["_static"]

   # These paths are either relative to html_static_path
   # or fully qualified paths (eg. https://...).
   html_css_files = ["custom.css"]

Then in your ``_static/custom.css`` file, import a font and override the
relevant rules:

.. code-block:: css

   /* Import from Google Fonts, a CDN, or files in your _static folder.
      This Google Fonts import provides its own `@font-face` CSS;
      if providing your own font files, you'll also need to
      provide your own `@font-face` code. */
   @import url("https://fonts.googleapis.com/css2?family=Roboto");

   html {
     /* Main font used throughout the docs. */
     --pst-font-family-base: "Roboto", sans-serif;

     /* Code snippets. */
     --pst-font-family-monospace: "Courier New", monospace;
   }

Customize the Sidebar
---------------------

To change the contents of the sidebar, create a custom HTML template and specify
it in ``conf.py``. For example, let's add a link to sponsor your project below
the table of contents tree:

.. code-block:: python

   # Add any relative paths that contain templates.
   templates_path = ["_templates"]

   # Custom sidebar templates, must be a dictionary that maps document names
   # to template names. "**" will apply the templates to all pages.
   # The theme default is just sidebar-collapse and globaltoc.
   html_sidebars = {"**": [
       "sidebar-collapse.html",
       "globaltoc.html",
       "custom.html",    # Your template here
   ]}

Then in ``_templates/custom.html``:

.. code-block:: html

   <p>
     Sponsor my project!
     <a href="http://example.com">Here's the link</a>
   </p>

Read more about `customizing the sidebar in Sphinx <https://www.sphinx-doc.org/en/master/usage/configuration.html#confval-html_sidebars>`_
