.. highlight:: shell
.. index:: Development
.. _Development:

===========
Development
===========

You need Git and Python 3.11 or later. We strongly recommend a `virtual environment`_.
There is no build step for the CSS and JavaScript, so you do not need Node.js.

.. _virtual environment: https://docs.python.org/3/library/venv.html

.. code-block:: shell

   make install   # Install the theme and everything needed to work on it
   make serve     # Serve these docs at http://localhost:8000, and rebuild on changes
   make test      # Run all tests
   make lint      # Check the code style

On systems without ``make``, such as Windows, run the commands from the ``Makefile`` directly.

If you worked on a version before 7.0 in the same folder, remove the leftover
``sphinx_wagtail_theme`` and ``sphinx_wagtail_theme.egg-info`` folders from the root of
the repository. Otherwise, the installation fails, or Python finds the outdated files.

How the theme works
===================

This is a child theme of the `PyData Sphinx Theme`_. We only keep what is different, so
that we benefit from the maintenance of the parent theme. To make a change, use the first
of these that works:

1. An option in ``theme.toml``, or CSS in ``wagtail.css``. Prefer setting the parent's
   `CSS variables`_ over overriding its rules.
2. A template in ``components``, placed with one of the parent's options, such as
   ``footer_start``.
3. A replacement of one of the parent's templates. Add it to ``tests/test_overrides.py``,
   which fails when the original changes.
4. Python code that changes the page context, or JavaScript in ``wagtail.js``.
5. A contribution to the parent theme. Please report accessibility issues there, even if we
   also fix them here.

.. _PyData Sphinx Theme: https://pydata-sphinx-theme.readthedocs.io/
.. _CSS variables: https://pydata-sphinx-theme.readthedocs.io/en/stable/user_guide/styling.html

Upgrading the parent theme
==========================

Releases of the parent theme can change what we build on, so ``pyproject.toml`` limits it
to one minor version. A scheduled workflow runs our tests with its pre-releases. To upgrade,
raise the limit, run the tests, and compare the screenshots from the ``browser`` job in CI
with those of the main branch.

Example pages
=============

The :doc:`examples section <examples/index>` shows how the theme renders different elements.
When you style an element that is not part of the examples, please add it. The tests check
the accessibility of all example pages.
