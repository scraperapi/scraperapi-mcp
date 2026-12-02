"""AI results structured-data endpoint (SDE) tools.

Each tool wraps a ``GET {API_URL}/structured/...`` endpoint that returns the
answer of an AI search product as JSON (or CSV).
"""

import inspect
import re
from typing import Annotated, Callable, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import Field, field_validator, model_validator

from scraperapi_mcp_server.execution import run_sde
from scraperapi_mcp_server.sdes.base import (
    SDE_TOOL_ANNOTATIONS,
    BaseSdeOutputParams,
    BaseSdeParams,
)

BETA_TITLE_SUFFIX = " (Beta)"
BETA_NOTICE = "Beta: success rate and response time can vary; retry failed requests."

_TIMEOUT_SECONDS = 190
_PERPLEXITY_TIMEOUT_SECONDS = 130

_AI_MODE_URL_RE = re.compile(
    r"^https?://(?:www\.)?google\.[^?#]+\?(?:[^#]*&)?udm=50(?:&|#|$)"
)


def _beta_tool(mcp: FastMCP, name: str, title: str) -> Callable:
    """Register a Beta tool: ``mcp.tool`` plus the Beta title and notice."""

    def decorator(func: Callable) -> Callable:
        return mcp.tool(
            name=name,
            title=f"{title}{BETA_TITLE_SUFFIX}",
            description=f"{BETA_NOTICE}\n\n{inspect.cleandoc(func.__doc__ or '')}",
            annotations=SDE_TOOL_ANNOTATIONS,
        )(func)

    return decorator


class GoogleAiModeParams(BaseSdeParams):
    query: Annotated[
        Optional[str],
        Field(
            default=None,
            description="The question or search query to ask Google AI Mode. Required unless url is given.",
        ),
    ]
    url: Annotated[
        Optional[str],
        Field(
            default=None,
            description="A Google AI Mode URL (e.g. https://www.google.com/search?q=...&udm=50), used as-is instead of query.",
        ),
    ]
    uule: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Google 'uule' geolocation string encoding a precise location to search from. Advanced use; prefer country_code for simple geo-targeting.",
        ),
    ]
    hl: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Interface/host language code for results (e.g. 'en', 'es', 'de').",
        ),
    ]
    gl: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Two-letter country code for the Google country edition to search (e.g. 'us', 'gb').",
        ),
    ]
    include_html: Annotated[
        Optional[bool],
        Field(
            default=None,
            description="When true, include the raw HTML of the page alongside the parsed data. Increases response size. Default: false.",
        ),
    ]

    @field_validator("url")
    @classmethod
    def _check_ai_mode_url(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not _AI_MODE_URL_RE.match(value):
            raise ValueError("Must be a Google search URL containing udm=50 (AI Mode).")
        return value

    @model_validator(mode="after")
    def _require_query_or_url(self) -> "GoogleAiModeParams":
        if not self.query and not self.url:
            raise ValueError("Provide either query or url.")
        return self


class GoogleGeminiParams(BaseSdeOutputParams):
    query: Annotated[
        str,
        Field(
            min_length=1,
            description="The prompt to send to Gemini. Required.",
        ),
    ]
    include_html: Annotated[
        Optional[bool],
        Field(
            default=None,
            description="When true, include the raw HTML of the page alongside the parsed data. Increases response size. Default: false.",
        ),
    ]


class ChatgptSearchParams(BaseSdeOutputParams):
    query: Annotated[
        str,
        Field(
            min_length=1,
            description="The prompt to send to ChatGPT. Required.",
        ),
    ]
    sources: Annotated[
        Optional[bool],
        Field(
            default=None,
            description="When true, require cited sources for a successful response. Uses premium proxies and additional techniques, so it costs more credits. Default: false.",
        ),
    ]


class PerplexitySearchParams(BaseSdeOutputParams):
    query: Annotated[
        str,
        Field(
            min_length=1,
            description="The prompt to send to Perplexity. Required.",
        ),
    ]


def register_ai_tools(mcp: FastMCP) -> None:
    """Register all AI results structured-data tools on the given MCP server."""

    @_beta_tool(mcp, name="google_ai_mode", title="Google AI Mode")
    async def google_ai_mode(params: GoogleAiModeParams) -> str:
        """Ask Google AI Mode a question and retrieve its parsed AI-generated answer.

        Returns the AI-generated answer as structured data, with the sources
        (links) it cites, for a query or for a Google AI Mode URL (a Google
        search URL that contains udm=50).

        When to use:
        - Seeing what Google's AI answers for a query, and which sources it cites
        - Brand visibility or AI search monitoring on Google, with geo-targeting
          and language options

        When NOT to use:
        - Classic organic Google results (use 'google_search')
        - Answers from the Gemini chat app (use 'google_gemini')
        - Answers from ChatGPT (use 'chatgpt_search')
        - Answers from Perplexity (use 'perplexity_search')

        Args:
            params (GoogleAiModeParams): either query or url (one is required),
                plus optional localization (tld, country_code, uule, hl, gl),
                include_html, and output_format.

        Returns:
            str: JSON (default) or CSV containing the structured AI answer.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde(
            "/structured/google/aimode", params, timeout=_TIMEOUT_SECONDS
        )

    @_beta_tool(mcp, name="google_gemini", title="Google Gemini")
    async def google_gemini(params: GoogleGeminiParams) -> str:
        """Ask Google Gemini (gemini.google.com) a question and retrieve its parsed answer.

        Returns Gemini's answer as structured data, with the sources it cites,
        for a prompt.

        When to use:
        - Seeing what Gemini answers for a prompt, and which sources it cites
        - Brand visibility or AI search monitoring on Gemini

        When NOT to use:
        - Google AI Mode answers in Google Search (use 'google_ai_mode')
        - Answers from ChatGPT (use 'chatgpt_search')
        - Answers from Perplexity (use 'perplexity_search')

        Args:
            params (GoogleGeminiParams): query (required) plus optional
                include_html and output_format.

        Returns:
            str: JSON (default) or CSV containing the structured AI answer.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde(
            "/structured/google/gemini", params, timeout=_TIMEOUT_SECONDS
        )

    @_beta_tool(mcp, name="chatgpt_search", title="ChatGPT Search")
    async def chatgpt_search(params: ChatgptSearchParams) -> str:
        """Ask ChatGPT (chatgpt.com) a question and retrieve its parsed answer.

        Returns ChatGPT's answer as structured data for a prompt. Sources are
        collected on a best-effort basis; set sources=true to require them for
        a successful response, which costs more credits.

        When to use:
        - Seeing what ChatGPT answers for a prompt
        - Brand visibility or AI search monitoring on ChatGPT

        When NOT to use:
        - Answers from Perplexity (use 'perplexity_search')
        - Answers from the Gemini chat app (use 'google_gemini')
        - Google AI Mode answers in Google Search (use 'google_ai_mode')

        Args:
            params (ChatgptSearchParams): query (required) plus optional sources
                and output_format.

        Returns:
            str: JSON (default) or CSV containing the structured AI answer.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde(
            "/structured/chatgpt/search", params, timeout=_TIMEOUT_SECONDS
        )

    @_beta_tool(mcp, name="perplexity_search", title="Perplexity Search")
    async def perplexity_search(params: PerplexitySearchParams) -> str:
        """Ask Perplexity (perplexity.ai) a question and retrieve its parsed answer.

        Returns Perplexity's answer as structured data, with the web sources it
        cites, for a prompt.

        When to use:
        - Seeing what Perplexity answers for a prompt, and which sources it cites
        - Brand visibility or AI search monitoring on Perplexity

        When NOT to use:
        - Answers from ChatGPT (use 'chatgpt_search')
        - Answers from the Gemini chat app (use 'google_gemini')
        - Google AI Mode answers in Google Search (use 'google_ai_mode')

        Args:
            params (PerplexitySearchParams): query (required) plus optional
                output_format.

        Returns:
            str: JSON (default) or CSV containing the structured AI answer.

        Raises:
            ToolError: If the API key is missing, the rate limit is exceeded, or
                the request fails.
        """
        return await run_sde(
            "/structured/perplexity/search",
            params,
            timeout=_PERPLEXITY_TIMEOUT_SECONDS,
        )
