"""Example module to demonstrate how the theme renders autodoc output."""

from __future__ import annotations

#: The number of items on each page of results.
DEFAULT_PAGE_SIZE = 20


class PageNotFound(LookupError):
    """Raised when there is no page at the requested path."""


class Page:
    """A page in the page tree.

    :param title: The title, as shown to visitors.
    :param slug: The part of the URL that identifies this page.
    """

    #: Whether the page is visible to visitors.
    live: bool = True

    def __init__(self, title: str, slug: str) -> None:
        self.title = title
        self.slug = slug

    @property
    def url(self) -> str:
        """The URL of this page."""
        return f"/{self.slug}/"

    @classmethod
    def from_title(cls, title: str) -> Page:
        """Create a page, with a slug based on its title."""
        return cls(title, title.lower().replace(" ", "-"))

    def get_children(
        self, *, live: bool | None = None, limit: int = DEFAULT_PAGE_SIZE
    ) -> list[Page]:
        """Return the pages directly below this page.

        :param live: Only include pages with this status. By default, include all pages.
        :param limit: The maximum number of pages to return.
        :returns: The pages, in the order of the page tree.
        :raises PageNotFound: If this page has been deleted.

        .. versionadded:: 7.0
           The ``limit`` parameter was added.

        .. code-block:: python

           for child in page.get_children(live=True):
               print(child.title)
        """
        return []


def get_page(path: str) -> Page:
    """Find a page by its path.

    .. deprecated:: 7.0
       Use :meth:`Page.from_title` instead.
    """
    raise PageNotFound(path)
