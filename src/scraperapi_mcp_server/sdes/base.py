"""Shared foundation for ScraperAPI Structured Data Endpoint (SDE) tools."""

from enum import Enum
from typing import Annotated, Any, Optional

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from scraperapi_mcp_server.config import settings
from scraperapi_mcp_server.utils import http

# Structured-data endpoints are read-only external lookups: safe to repeat, no
# side effects, and they reach the open web. Shared by every SDE tool.
SDE_TOOL_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)


class SdeOutputFormat(str, Enum):
    """Output format for structured-data endpoints. Only JSON and CSV apply."""

    JSON = "json"
    CSV = "csv"


class BaseSdeOutputParams(BaseModel):
    """The one optional parameter every structured-data endpoint accepts.

    Subclass this directly for endpoints that take no ``tld`` /
    ``country_code``. Unknown arguments are rejected (``extra="forbid"``).
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
        populate_by_name=True,
    )

    output_format: Annotated[
        SdeOutputFormat,
        Field(
            default=SdeOutputFormat.JSON,
            description="Response format for the structured data. 'json' (default) returns a parsed JSON object; 'csv' returns comma-separated rows. No other formats are supported by structured-data endpoints.",
        ),
    ]

    def query_params(self) -> dict[str, Any]:
        """Serialize the set fields to a query dict for the ScraperAPI request.

        Unset (``None``) fields are omitted, enum values are unwrapped to their
        underlying string, booleans are rendered as the lowercase ``"true"`` /
        ``"false"`` the API expects, and fields are emitted under their
        serialization alias when one is defined.
        """
        data = self.model_dump(by_alias=True, exclude_none=True)
        return {key: _serialize_value(value) for key, value in data.items()}


class BaseSdeParams(BaseSdeOutputParams):
    """Optional parameters common to most structured-data endpoints.

    Adds ``tld`` and ``country_code`` on top of :class:`BaseSdeOutputParams`.
    Family models subclass this and add their required input (e.g. ``asin``,
    ``query``, ``url``) plus any family-specific optional params.
    """

    tld: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Top-level domain of the target marketplace/site to query (e.g. 'com', 'co.uk', 'de'). Use this to target a specific regional storefront. If omitted, the endpoint's default TLD is used.",
        ),
    ]
    country_code: Annotated[
        Optional[str],
        Field(
            default=None,
            description="ISO 3166-1 alpha-2 country code used to geo-target the request (e.g. 'us', 'gb', 'de'). Affects localized results such as pricing and availability.",
        ),
    ]


def _serialize_value(value: Any) -> Any:
    """Coerce a single value into its ScraperAPI query-string representation."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Enum):
        return value.value
    return value


async def fetch_sde(
    path: str,
    params: BaseSdeOutputParams,
    timeout: float | None = None,
) -> str:
    """Call a structured-data endpoint and return the raw response body.

    Args:
        path: The endpoint path including the ``/structured`` prefix, e.g.
            ``"/structured/amazon/product"``.
        params: A populated :class:`BaseSdeOutputParams` subclass instance.
        timeout: Request timeout in seconds. ``None`` (default) uses
            ``settings.API_TIMEOUT_SECONDS``.

    Returns:
        The response body as text — a JSON string by default, or CSV when
        ``output_format='csv'``.

    Raises:
        ScraperAPIError: If the request fails (propagated from the HTTP layer).
    """
    query = params.query_params()
    query["api_key"] = settings.API_KEY
    query["scraper_sdk"] = settings.SCRAPER_SDK
    url = f"{settings.API_URL}{path}"
    response = await http.get(url, params=query, timeout=timeout)
    return response.text
