import pytest
from pydantic import ValidationError

from scraperapi_mcp_server.sdes.ai import (
    BETA_NOTICE,
    ChatgptSearchParams,
    GoogleAiModeParams,
    GoogleGeminiParams,
    PerplexitySearchParams,
)

AI_MODE_URL = "https://www.google.com/search?q=best+cordless+drill&udm=50"


class TestGoogleAiModeParams:
    def test_query_defaults(self):
        params = GoogleAiModeParams(query="best cordless drill")
        assert params.query_params() == {
            "query": "best cordless drill",
            "output_format": "json",
        }

    def test_url_alone_is_enough(self):
        params = GoogleAiModeParams(url=AI_MODE_URL)
        assert params.query_params() == {"url": AI_MODE_URL, "output_format": "json"}

    def test_all_fields_use_snake_case_wire_names(self):
        params = GoogleAiModeParams(
            query="best cordless drill",
            tld="co.uk",
            country_code="gb",
            uule="w+CAIQICIGTG9uZG9u",
            hl="en",
            gl="gb",
            include_html=True,
            output_format="csv",
        )
        assert params.query_params() == {
            "query": "best cordless drill",
            "tld": "co.uk",
            "country_code": "gb",
            "uule": "w+CAIQICIGTG9uZG9u",
            "hl": "en",
            "gl": "gb",
            "include_html": "true",
            "output_format": "csv",
        }

    def test_include_html_false_serialized_lowercase(self):
        params = GoogleAiModeParams(query="x", include_html=False)
        assert params.query_params()["include_html"] == "false"

    def test_requires_query_or_url(self):
        with pytest.raises(ValidationError, match="Provide either query or url."):
            GoogleAiModeParams()

    def test_blank_query_does_not_count(self):
        with pytest.raises(ValidationError, match="Provide either query or url."):
            GoogleAiModeParams(query="   ")

    @pytest.mark.parametrize(
        "url",
        [
            AI_MODE_URL,
            "https://www.google.com/search?udm=50&q=best+cordless+drill",
            "https://www.google.com/search?udm=50",
            "https://www.google.com/search?q=drill&udm=50&hl=en",
            "https://www.google.com/search?q=drill&udm=50#top",
            "https://google.com/search?q=drill&udm=50",
            "http://www.google.co.uk/search?q=drill&udm=50",
        ],
    )
    def test_url_accepts_ai_mode_urls(self, url):
        assert GoogleAiModeParams(url=url).query_params()["url"] == url

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.google.com/search?q=drill",
            "https://www.google.com/search?q=drill&udm=500",
            "https://www.google.com/search?q=drill&udm=5",
            "https://www.google.com/search?q=drill&xudm=50",
            "https://www.google.com/search?q=drill#udm=50",
            "https://www.google.com/search/udm=50",
            "https://www.bing.com/search?q=drill&udm=50",
            "https://example.com/?next=https://www.google.com/search?udm=50",
            "www.google.com/search?q=drill&udm=50",
        ],
    )
    def test_url_rejects_other_urls(self, url):
        with pytest.raises(ValidationError, match="udm=50"):
            GoogleAiModeParams(url=url)

    @pytest.mark.parametrize("field", ["num", "start", "tbs", "time_period"])
    def test_unsupported_fields_are_absent_and_rejected(self, field):
        assert field not in GoogleAiModeParams.model_fields
        with pytest.raises(ValidationError):
            GoogleAiModeParams(query="x", **{field: "1"})


class TestGoogleGeminiParams:
    def test_defaults(self):
        params = GoogleGeminiParams(query="best cordless drill")
        assert params.query_params() == {
            "query": "best cordless drill",
            "output_format": "json",
        }

    def test_all_fields(self):
        params = GoogleGeminiParams(
            query="best cordless drill", include_html=True, output_format="csv"
        )
        assert params.query_params() == {
            "query": "best cordless drill",
            "include_html": "true",
            "output_format": "csv",
        }

    def test_query_is_required(self):
        with pytest.raises(ValidationError):
            GoogleGeminiParams()

    @pytest.mark.parametrize("query", ["", "   "])
    def test_empty_query_fails(self, query):
        with pytest.raises(ValidationError):
            GoogleGeminiParams(query=query)

    @pytest.mark.parametrize("field", ["tld", "country_code", "url", "hl", "gl"])
    def test_unsupported_fields_are_absent_and_rejected(self, field):
        assert field not in GoogleGeminiParams.model_fields
        with pytest.raises(ValidationError):
            GoogleGeminiParams(query="x", **{field: "us"})


class TestChatgptSearchParams:
    def test_defaults(self):
        params = ChatgptSearchParams(query="best cordless drill")
        assert params.query_params() == {
            "query": "best cordless drill",
            "output_format": "json",
        }

    @pytest.mark.parametrize("sources,wire", [(True, "true"), (False, "false")])
    def test_sources_serialized_lowercase(self, sources, wire):
        params = ChatgptSearchParams(query="x", sources=sources, output_format="csv")
        assert params.query_params() == {
            "query": "x",
            "sources": wire,
            "output_format": "csv",
        }

    def test_query_is_required(self):
        with pytest.raises(ValidationError):
            ChatgptSearchParams()

    @pytest.mark.parametrize("query", ["", "   "])
    def test_empty_query_fails(self, query):
        with pytest.raises(ValidationError):
            ChatgptSearchParams(query=query)

    @pytest.mark.parametrize("field", ["tld", "country_code", "url", "include_html"])
    def test_unsupported_fields_are_absent_and_rejected(self, field):
        assert field not in ChatgptSearchParams.model_fields
        with pytest.raises(ValidationError):
            ChatgptSearchParams(query="x", **{field: "us"})


class TestPerplexitySearchParams:
    def test_defaults(self):
        params = PerplexitySearchParams(query="best cordless drill")
        assert params.query_params() == {
            "query": "best cordless drill",
            "output_format": "json",
        }

    def test_csv_output(self):
        params = PerplexitySearchParams(query="x", output_format="csv")
        assert params.query_params() == {"query": "x", "output_format": "csv"}

    def test_only_has_query_and_output_format(self):
        assert set(PerplexitySearchParams.model_fields) == {"query", "output_format"}

    def test_query_is_required(self):
        with pytest.raises(ValidationError):
            PerplexitySearchParams()

    @pytest.mark.parametrize("query", ["", "   "])
    def test_empty_query_fails(self, query):
        with pytest.raises(ValidationError):
            PerplexitySearchParams(query=query)

    @pytest.mark.parametrize(
        "field", ["tld", "country_code", "url", "sources", "include_html"]
    )
    def test_unsupported_fields_are_rejected(self, field):
        with pytest.raises(ValidationError):
            PerplexitySearchParams(query="x", **{field: "us"})


class TestAiToolDispatch:
    @pytest.mark.parametrize(
        "tool_name,arguments,expected_path,expected_timeout",
        [
            (
                "google_ai_mode",
                {"query": "best cordless drill"},
                "/structured/google/aimode",
                190,
            ),
            (
                "google_gemini",
                {"query": "best cordless drill"},
                "/structured/google/gemini",
                190,
            ),
            (
                "chatgpt_search",
                {"query": "best cordless drill"},
                "/structured/chatgpt/search",
                190,
            ),
            (
                "perplexity_search",
                {"query": "best cordless drill"},
                "/structured/perplexity/search",
                130,
            ),
        ],
    )
    @pytest.mark.asyncio
    async def test_tool_routes_to_endpoint_with_timeout(
        self, mocker, tool_name, arguments, expected_path, expected_timeout
    ):
        mock_run = mocker.patch(
            "scraperapi_mcp_server.sdes.ai.run_sde",
            new_callable=mocker.AsyncMock,
            return_value='{"ok": true}',
        )
        from scraperapi_mcp_server.server import mcp

        await mcp.call_tool(tool_name, {"params": arguments})

        mock_run.assert_awaited_once()
        path_arg, params_arg = mock_run.call_args.args
        assert path_arg == expected_path
        assert params_arg.query_params() == {**arguments, "output_format": "json"}
        assert mock_run.call_args.kwargs == {"timeout": expected_timeout}

    @pytest.mark.asyncio
    async def test_timeout_reaches_http_get(self, mocker):
        mock_get = mocker.patch(
            "scraperapi_mcp_server.sdes.base.http.get",
            new_callable=mocker.AsyncMock,
            return_value=mocker.Mock(text='{"ok": true}'),
        )
        from scraperapi_mcp_server.server import mcp

        await mcp.call_tool("google_ai_mode", {"params": {"query": "x"}})

        assert mock_get.call_args.args[0].endswith("/structured/google/aimode")
        assert mock_get.call_args.kwargs["timeout"] == 190

    @pytest.mark.asyncio
    async def test_ai_mode_without_input_is_a_tool_error(self, mocker):
        mock_run = mocker.patch(
            "scraperapi_mcp_server.sdes.ai.run_sde",
            new_callable=mocker.AsyncMock,
        )
        from mcp.server.fastmcp.exceptions import ToolError
        from scraperapi_mcp_server.server import mcp

        with pytest.raises(ToolError, match="Provide either query or url."):
            await mcp.call_tool("google_ai_mode", {"params": {}})

        mock_run.assert_not_awaited()


class TestAiToolListing:
    def test_beta_notice_wording(self):
        assert BETA_NOTICE == (
            "Beta: success rate and response time can vary; retry failed requests."
        )

    @pytest.mark.parametrize(
        "tool_name,title",
        [
            ("google_ai_mode", "Google AI Mode (Beta)"),
            ("google_gemini", "Google Gemini (Beta)"),
            ("chatgpt_search", "ChatGPT Search (Beta)"),
            ("perplexity_search", "Perplexity Search (Beta)"),
        ],
    )
    @pytest.mark.asyncio
    async def test_tool_is_listed_as_beta(self, tool_name, title):
        from scraperapi_mcp_server.server import mcp

        tools = {tool.name: tool for tool in await mcp.list_tools()}
        tool = tools[tool_name]
        assert tool.title == title
        assert tool.description.startswith(BETA_NOTICE)
        assert tool.annotations.readOnlyHint is True
        assert "\nWhen to use:\n" in tool.description
        assert "\nWhen NOT to use:\n" in tool.description

    @pytest.mark.parametrize(
        "tool_name,other_tools",
        [
            (
                "google_ai_mode",
                [
                    "google_search",
                    "google_gemini",
                    "chatgpt_search",
                    "perplexity_search",
                ],
            ),
            (
                "google_gemini",
                ["google_ai_mode", "chatgpt_search", "perplexity_search"],
            ),
            (
                "chatgpt_search",
                ["perplexity_search", "google_gemini", "google_ai_mode"],
            ),
            (
                "perplexity_search",
                ["chatgpt_search", "google_gemini", "google_ai_mode"],
            ),
        ],
    )
    @pytest.mark.asyncio
    async def test_description_points_to_related_tools(self, tool_name, other_tools):
        from scraperapi_mcp_server.server import mcp

        tools = {tool.name: tool for tool in await mcp.list_tools()}
        for other in other_tools:
            assert other in tools
            assert f"'{other}'" in tools[tool_name].description

    @pytest.mark.asyncio
    async def test_server_lists_all_tools(self):
        from scraperapi_mcp_server.server import mcp

        assert len(await mcp.list_tools()) == 35
