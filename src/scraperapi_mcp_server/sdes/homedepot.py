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
_SEARCH_URL_RE = re.compile(r"^https?://(?:www\.)?homedepot\.com/(?:s|b)/", re.IGNORECASE)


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
