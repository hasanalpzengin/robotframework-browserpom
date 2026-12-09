"""Search page object shared with other repositories."""

from BrowserPOM.pageobject import PageObject
from BrowserPOM.uiobject import UIObject
from robot.api.deco import keyword


class SearchPage(PageObject):
    """Page object for the search page."""

    PAGE_TITLE = "Search"
    PAGE_URL = "/search"

    search_bar = UIObject("input#search")
    results = UIObject("ul.results >> li")

    @keyword
    def search_for(self, text: str) -> None:
        """Type ``text`` into the search bar."""
        self.browser.type_text(str(self.search_bar), text)
