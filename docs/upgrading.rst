======================
Upgrading to version 7
======================

Version 7 is a rewrite, based on the `PyData Sphinx Theme`_. Existing options in ``conf.py``
continue to work, but custom CSS and templates probably need changes.

.. _PyData Sphinx Theme: https://pydata-sphinx-theme.readthedocs.io/

Requirements
============

Version 7 requires Python 3.11 and Sphinx 8.2, or later.

Options
=======

- ``logo_height`` and ``logo_width`` no longer have an effect.
- ``html_theme_path`` and ``get_html_theme_path()`` are no longer necessary. You can remove
  them.
- The header is now light in light mode. If you use a custom logo, including the bundled
  ``img/wagtail-logo.svg``, check that it is visible in both modes.
- Search is now in the header. You can remove ``searchbox.html`` from ``html_sidebars``.
- On Read the Docs, the search button no longer opens the search of Read the Docs. To
  improve the results of the built-in search, see :ref:`search-engine`.
- The link to the source of a page is no longer shown by default. To show it, add
  ``sourcelink`` to ``secondary_sidebar_items``.
- The ``template`` field in the metadata of a page is no longer supported.

Custom templates
================

If you override ``layout.html``, call ``super()`` in each block that you extend. In
particular, ``extrahead`` now contains tags that the theme needs to work on small screens:

.. code-block:: html+jinja

   {% extends "!layout.html" %}

   {% block extrahead %}
     {{ super() }}
     <!-- Your additions -->
   {% endblock %}

The ``footer2`` and ``scripts2`` blocks no longer exist. Use ``footer`` and ``scripts``.

Custom CSS
==========

The structure and class names of the pages are different, and are now based on Bootstrap 5
instead of Bootstrap 4. Review all custom CSS and remove what is no longer necessary. To
change colors and fonts, set the `CSS variables`_ of the PyData Sphinx Theme.

.. _CSS variables: https://pydata-sphinx-theme.readthedocs.io/en/stable/user_guide/styling.html
