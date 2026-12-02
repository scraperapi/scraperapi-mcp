import pytest
from pydantic import ValidationError

from scraperapi_mcp_server.sdes.homedepot import (
    HomedepotSearchParams,
    HomedepotSortBy,
)


class TestHomedepotSearchParams:
    def test_defaults(self):
        params = HomedepotSearchParams(search_term="cordless drill")
        assert params.query_params() == {
            "search_term": "cordless drill",
            "output_format": "json",
        }

    def test_all_fields_use_snake_case_wire_names(self):
        params = HomedepotSearchParams(
            search_term="cordless drill",
            page=2,
            sort_by=HomedepotSortBy.PRICE_LOW_TO_HIGH,
            min_price=50,
            max_price=200.5,
            output_format="csv",
        )
        assert params.query_params() == {
            "search_term": "cordless drill",
            "page": 2,
            "sort_by": "price_low_to_high",
            "min_price": 50,
            "max_price": 200.5,
            "output_format": "csv",
        }

    @pytest.mark.parametrize(
        "sort_by",
        [
            "best_seller",
            "most_popular",
            "price_low_to_high",
            "price_high_to_low",
            "highest_rating",
        ],
    )
    def test_sort_by_accepts_each_value(self, sort_by):
        params = HomedepotSearchParams(search_term="x", sort_by=sort_by)
        assert params.query_params()["sort_by"] == sort_by

    def test_sort_by_rejects_unknown_value(self):
        with pytest.raises(ValidationError):
            HomedepotSearchParams(search_term="x", sort_by="newest")

    def test_requires_search_term_or_url(self):
        with pytest.raises(ValidationError, match="Provide either search_term or url."):
            HomedepotSearchParams()

    def test_blank_search_term_does_not_count(self):
        with pytest.raises(ValidationError, match="Provide either search_term or url."):
            HomedepotSearchParams(search_term="   ")

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.homedepot.com/s/cordless%20drill",
            "https://homedepot.com/s/cordless%20drill",
            "http://www.homedepot.com/b/Tools-Power-Tools/N-5yc1vZc298",
            "HTTPS://WWW.HOMEDEPOT.COM/b/Tools/N-5yc1vZc1xy",
        ],
    )
    def test_url_accepts_search_and_browse_pages(self, url):
        params = HomedepotSearchParams(url=url)
        assert params.query_params() == {"url": url, "output_format": "json"}

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.homedepot.com/p/320326855",
            "https://www.homedepot.com/",
            "https://www.homedepot.ca/s/drill",
            "https://example.com/s/drill",
            "https://example.com/?next=https://www.homedepot.com/s/drill",
            "homedepot.com/s/drill",
        ],
    )
    def test_url_rejects_other_pages(self, url):
        with pytest.raises(ValidationError):
            HomedepotSearchParams(url=url)

    @pytest.mark.parametrize(
        "field,value",
        [
            ("page", 0),
            ("page", -1),
            ("min_price", -0.01),
            ("max_price", 0),
            ("max_price", -5),
        ],
    )
    def test_numeric_bounds(self, field, value):
        with pytest.raises(ValidationError):
            HomedepotSearchParams(search_term="x", **{field: value})

    def test_min_price_zero_is_allowed(self):
        params = HomedepotSearchParams(search_term="x", min_price=0)
        assert params.query_params()["min_price"] == 0

    @pytest.mark.parametrize(
        "field", ["tld", "country_code", "store_id", "customer_zipcode"]
    )
    def test_unsupported_fields_are_absent_and_rejected(self, field):
        assert field not in HomedepotSearchParams.model_fields
        with pytest.raises(ValidationError):
            HomedepotSearchParams(search_term="x", **{field: "1"})


class TestHomedepotToolDispatch:
    @pytest.mark.parametrize(
        "tool_name,arguments,expected_path",
        [
            (
                "homedepot_search",
                {"search_term": "cordless drill"},
                "/structured/homedepot/search",
            ),
        ],
    )
    @pytest.mark.asyncio
    async def test_tool_routes_to_endpoint(
        self, mocker, tool_name, arguments, expected_path
    ):
        mock_run = mocker.patch(
            "scraperapi_mcp_server.sdes.homedepot.run_sde",
            new_callable=mocker.AsyncMock,
            return_value='{"ok": true}',
        )
        from scraperapi_mcp_server.server import mcp

        await mcp.call_tool(tool_name, {"params": arguments})

        mock_run.assert_awaited_once()
        path_arg, params_arg = mock_run.call_args.args
        assert path_arg == expected_path
        assert params_arg.query_params() == {**arguments, "output_format": "json"}
        assert "timeout" not in mock_run.call_args.kwargs

    @pytest.mark.asyncio
    async def test_search_without_input_is_a_tool_error(self, mocker):
        mock_run = mocker.patch(
            "scraperapi_mcp_server.sdes.homedepot.run_sde",
            new_callable=mocker.AsyncMock,
        )
        from mcp.server.fastmcp.exceptions import ToolError
        from scraperapi_mcp_server.server import mcp

        with pytest.raises(ToolError, match="Provide either search_term or url."):
            await mcp.call_tool("homedepot_search", {"params": {}})

        mock_run.assert_not_awaited()


class TestHomedepotToolListing:
    @pytest.mark.asyncio
    async def test_search_is_listed_with_title_and_read_only_annotations(self):
        from scraperapi_mcp_server.server import mcp

        tools = {tool.name: tool for tool in await mcp.list_tools()}
        tool = tools["homedepot_search"]
        assert tool.title == "Home Depot Search"
        assert tool.annotations.readOnlyHint is True
        assert "When to use:" in tool.description
        assert "When NOT to use:" in tool.description
