"""Home Depot structured-data endpoint (SDE) tools.

Each tool wraps a ``GET {API_URL}/structured/homedepot/<type>`` endpoint that
returns pre-parsed Home Depot (homedepot.com) data as JSON (or CSV).
"""

import re
from enum import Enum
from typing import Annotated, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import Field, field_validator, model_validator

from scraperapi_mcp_server.execution import run_sde
from scraperapi_mcp_server.sdes.base import SDE_TOOL_ANNOTATIONS, BaseSdeOutputParams

# Checked in a validator, not as a schema ``pattern``, because the match is
# case-insensitive and JSON Schema patterns have no portable flag for that.
_SEARCH_URL_RE = re.compile(
    r"^https?://(?:www\.)?homedepot\.com/(?:s|b)/", re.IGNORECASE
)
_PRODUCT_URL_RE = re.compile(r"^https?://(?:www\.)?homedepot\.com/p/", re.IGNORECASE)


class HomedepotSortBy(str, Enum):
    """Sort orders for Home Depot search results."""

    BEST_SELLER = "best_seller"
    MOST_POPULAR = "most_popular"
    PRICE_LOW_TO_HIGH = "price_low_to_high"
    PRICE_HIGH_TO_LOW = "price_high_to_low"
    HIGHEST_RATING = "highest_rating"


class HomedepotSearchParams(BaseSdeOutputParams):
    search_term: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Keyword to search for (e.g. 'milwaukee cordless drill'). Required unless url is given.",
        ),
    ]
    url: Annotated[
        Optional[str],
        Field(
            default=None,
            description="A Home Depot search (https://www.homedepot.com/s/...) or category browse (https://www.homedepot.com/b/...) page URL, used instead of search_term.",
        ),
    ]
    page: Annotated[
        Optional[int],
        Field(
            default=None,
            gt=0,
            description="1-based results page number (up to 24 results per page). Only applies with search_term. If omitted, the first page is returned.",
        ),
    ]
    sort_by: Annotated[
        Optional[HomedepotSortBy],
        Field(
            default=None,
            description="Sort order for the results. Only applies with search_term.",
        ),
    ]
    min_price: Annotated[
        Optional[float],
        Field(
            default=None,
            ge=0,
            description="Minimum price in USD. Only applies with search_term.",
        ),
    ]
    max_price: Annotated[
        Optional[float],
        Field(
            default=None,
            gt=0,
            description="Maximum price in USD. Only applies with search_term.",
        ),
    ]

    @field_validator("url")
    @classmethod
    def _check_search_url(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not _SEARCH_URL_RE.match(value):
            raise ValueError(
                "Must be a homedepot.com search (/s/) or browse (/b/) page URL."
            )
        return value

    @model_validator(mode="after")
    def _require_search_term_or_url(self) -> "HomedepotSearchParams":
        if not self.search_term and not self.url:
            raise ValueError("Provide either search_term or url.")
        return self


class HomedepotProductParams(BaseSdeOutputParams):
    item_id: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Home Depot item ID (the number at the end of a product URL, e.g. '320326855').",
        ),
    ]
    gtin: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Product barcode (UPC, EAN or GTIN), e.g. '045242637720'. Must match exactly one product.",
        ),
    ]
    url: Annotated[
        Optional[str],
        Field(
            default=None,
            description="A Home Depot product page URL (e.g. https://www.homedepot.com/p/320326855).",
        ),
    ]

    @field_validator("url")
    @classmethod
    def _check_product_url(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not _PRODUCT_URL_RE.match(value):
            raise ValueError("Must be a homedepot.com product page (/p/) URL.")
        return value

    @model_validator(mode="after")
    def _require_identifier(self) -> "HomedepotProductParams":
        if not (self.item_id or self.gtin or self.url):
            raise ValueError("Provide one of item_id, gtin or url.")
        return self


class HomedepotReviewsParams(BaseSdeOutputParams):
    item_id: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Home Depot item ID (the number at the end of a product URL, e.g. '320326855').",
        ),
    ]
    gtin: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Product barcode (UPC, EAN or GTIN), e.g. '045242637720'. Returns the first 10 reviews only.",
        ),
    ]
    url: Annotated[
        Optional[str],
        Field(
            default=None,
            description="A Home Depot product page URL (https://www.homedepot.com/p/320326855, returns the first 10 reviews) or reviews page URL (https://www.homedepot.com/p/reviews/x/320326855/3, returns that page).",
        ),
    ]
    page: Annotated[
        Optional[int],
        Field(
            default=None,
            gt=0,
            description="1-based reviews page number (up to 30 reviews per page). Only applies with item_id. If omitted, the first page is returned.",
        ),
    ]

    @field_validator("url")
    @classmethod
    def _check_product_url(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not _PRODUCT_URL_RE.match(value):
            raise ValueError(
                "Must be a homedepot.com product page (/p/) or reviews page (/p/reviews/) URL."
            )
        return value

    @model_validator(mode="after")
    def _require_identifier(self) -> "HomedepotReviewsParams":
        if not (self.item_id or self.gtin or self.url):
            raise ValueError("Provide one of item_id, gtin or url.")
        return self


def register_homedepot_tools(mcp: FastMCP) -> None:
    """Register all Home Depot structured-data tools on the given MCP server."""

    @mcp.tool(
        name="homedepot_search",
        title="Home Depot Search",
        annotations=SDE_TOOL_ANNOTATIONS,
    )
    async def homedepot_search(params: HomedepotSearchParams) -> str:
        """Retrieve parsed Home Depot (homedepot.com) product search results.

        Returns structured search results, including each product's item ID,
        for a keyword search or for a Home Depot search or category browse page
        URL. Results are localized to a default Home Depot store; selecting a
        specific store or ZIP code is not supported. Ranking can change between
        requests, so use item IDs to deduplicate when paginating.

        When to use:
        - Discovering Home Depot products and their item IDs for a search term
        - Price/market research across a Home Depot search or category page

        When NOT to use:
        - You already have an item ID, GTIN or product URL (use
          'homedepot_product' / 'homedepot_reviews')

        Args:
            params (HomedepotSearchParams): either search_term or url (one is
                required), plus optional page, sort_by, min_price, max_price,
                and output_format. With url, page, sort_by and the price
                filters are ignored.

        Returns:
            str: JSON (default) or CSV containing the structured search results.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde("/structured/homedepot/search", params)

    @mcp.tool(
        name="homedepot_product",
        title="Home Depot Product",
        annotations=SDE_TOOL_ANNOTATIONS,
    )
    async def homedepot_product(params: HomedepotProductParams) -> str:
        """Retrieve parsed details for a single Home Depot (homedepot.com) product.

        Returns structured product data for one Home Depot listing, identified
        by item ID, GTIN or product page URL. If several identifiers are given,
        url takes priority, then gtin. A gtin must match exactly one Home Depot
        product, otherwise the response is "Product not found."

        When to use:
        - You have a Home Depot item ID, GTIN or product URL and want the
          product's full structured details
        - Product monitoring, catalog enrichment, price/spec extraction

        When NOT to use:
        - You only have a search term (use 'homedepot_search' first)
        - You want the product's customer reviews (use 'homedepot_reviews')

        Args:
            params (HomedepotProductParams): one of item_id, gtin or url (at
                least one is required), plus optional output_format.

        Returns:
            str: JSON (default) or CSV containing the structured product data.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde("/structured/homedepot/product", params)

    @mcp.tool(
        name="homedepot_reviews",
        title="Home Depot Reviews",
        annotations=SDE_TOOL_ANNOTATIONS,
    )
    async def homedepot_reviews(params: HomedepotReviewsParams) -> str:
        """Retrieve parsed customer reviews for a Home Depot (homedepot.com) product.

        Returns structured customer reviews for one Home Depot product,
        identified by item ID, GTIN or URL. If several identifiers are given,
        url takes priority, then gtin. To page through all reviews, use item_id
        with page (up to 30 reviews per page). A gtin or a product page url
        returns the first 10 reviews only; a reviews page url returns that
        page. Reviews of related products can appear; each review's item_id
        shows the product it belongs to.

        When to use:
        - Sentiment analysis or review mining for a known Home Depot product
        - Paging through a product's reviews by item ID

        When NOT to use:
        - You want the product's own details (use 'homedepot_product')
        - You only have a search term (use 'homedepot_search' to get the item
          ID first)

        Args:
            params (HomedepotReviewsParams): one of item_id, gtin or url (at
                least one is required), plus optional page and output_format.

        Returns:
            str: JSON (default) or CSV containing the structured reviews.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde("/structured/homedepot/reviews", params)
