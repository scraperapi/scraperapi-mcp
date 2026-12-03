import pytest
from pydantic import ValidationError

from scraperapi_mcp_server.sdes.homedepot import (
    HomedepotProductParams,
    HomedepotReviewsParams,
    HomedepotSearchParams,
    HomedepotSortBy,
)


class TestHomedepotSearchParams:
    def test_defaults(self):
        params = HomedepotSearchParams(search_term="cordless drill")
        assert params.query_params() == {
            "search_term": "cordless drill",
        }

    def test_all_fields_use_snake_case_wire_names(self):
        params = HomedepotSearchParams(
            search_term="cordless drill",
            page=2,
            sort_by=HomedepotSortBy.PRICE_LOW_TO_HIGH,
            min_price=50,
            max_price=200.5,
        )
        assert params.query_params() == {
            "search_term": "cordless drill",
            "page": 2,
            "sort_by": "price_low_to_high",
            "min_price": 50,
            "max_price": 200.5,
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
        assert params.query_params() == {"url": url}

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


class TestHomedepotProductParams:
    @pytest.mark.parametrize(
        "arguments",
        [
            {"item_id": "320326855"},
            {"gtin": "045242637720"},
            {"url": "https://www.homedepot.com/p/320326855"},
        ],
    )
    def test_each_identifier_alone_is_enough(self, arguments):
        params = HomedepotProductParams(**arguments)
        assert params.query_params() == arguments

    def test_several_identifiers_are_all_sent(self):
        arguments = {
            "item_id": "320326855",
            "gtin": "045242637720",
            "url": "https://www.homedepot.com/p/320326855",
        }
        params = HomedepotProductParams(**arguments)
        assert params.query_params() == arguments

    def test_gtin_keeps_leading_zero(self):
        params = HomedepotProductParams(gtin="045242637720")
        assert params.query_params()["gtin"] == "045242637720"

    def test_requires_an_identifier(self):
        with pytest.raises(
            ValidationError, match="Provide one of item_id, gtin or url."
        ):
            HomedepotProductParams()

    def test_blank_identifiers_do_not_count(self):
        with pytest.raises(
            ValidationError, match="Provide one of item_id, gtin or url."
        ):
            HomedepotProductParams(item_id="  ", gtin="")

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.homedepot.com/p/320326855",
            "https://homedepot.com/p/320326855",
            "http://www.homedepot.com/p/Some-Product-Name/320326855",
            "HTTPS://WWW.HOMEDEPOT.COM/p/320326855",
        ],
    )
    def test_url_accepts_product_pages(self, url):
        assert HomedepotProductParams(url=url).query_params()["url"] == url

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.homedepot.com/s/cordless%20drill",
            "https://www.homedepot.com/b/Tools/N-5yc1vZc1xy",
            "https://www.homedepot.com/",
            "https://www.homedepot.ca/p/320326855",
            "https://example.com/p/320326855",
            "https://example.com/?next=https://www.homedepot.com/p/320326855",
            "homedepot.com/p/320326855",
        ],
    )
    def test_url_rejects_other_pages(self, url):
        with pytest.raises(ValidationError, match="product page"):
            HomedepotProductParams(url=url)

    @pytest.mark.parametrize(
        "field", ["tld", "country_code", "store_id", "customer_zipcode", "page"]
    )
    def test_unsupported_fields_are_absent_and_rejected(self, field):
        assert field not in HomedepotProductParams.model_fields
        with pytest.raises(ValidationError):
            HomedepotProductParams(item_id="320326855", **{field: "1"})


class TestHomedepotReviewsParams:
    @pytest.mark.parametrize(
        "arguments",
        [
            {"item_id": "320326855"},
            {"gtin": "045242637720"},
            {"url": "https://www.homedepot.com/p/320326855"},
        ],
    )
    def test_each_identifier_alone_is_enough(self, arguments):
        params = HomedepotReviewsParams(**arguments)
        assert params.query_params() == arguments

    def test_item_id_with_page(self):
        params = HomedepotReviewsParams(item_id="320326855", page=3)
        assert params.query_params() == {
            "item_id": "320326855",
            "page": 3,
        }

    def test_requires_an_identifier(self):
        with pytest.raises(
            ValidationError, match="Provide one of item_id, gtin or url."
        ):
            HomedepotReviewsParams()

    def test_page_alone_is_not_an_identifier(self):
        with pytest.raises(
            ValidationError, match="Provide one of item_id, gtin or url."
        ):
            HomedepotReviewsParams(page=2)

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.homedepot.com/p/320326855",
            "https://homedepot.com/p/320326855",
            "https://www.homedepot.com/p/reviews/x/320326855/3",
            "https://homedepot.com/p/reviews/Some-Product-Name/320326855/1",
            "HTTPS://WWW.HOMEDEPOT.COM/p/reviews/x/320326855/3",
        ],
    )
    def test_url_accepts_product_and_reviews_pages(self, url):
        assert HomedepotReviewsParams(url=url).query_params()["url"] == url

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.homedepot.com/s/cordless%20drill",
            "https://www.homedepot.com/reviews/x/320326855/3",
            "https://www.homedepot.ca/p/reviews/x/320326855/3",
            "https://example.com/p/reviews/x/320326855/3",
            "homedepot.com/p/320326855",
        ],
    )
    def test_url_rejects_other_pages(self, url):
        with pytest.raises(ValidationError, match="reviews page"):
            HomedepotReviewsParams(url=url)

    @pytest.mark.parametrize("page", [0, -1])
    def test_page_must_be_positive(self, page):
        with pytest.raises(ValidationError):
            HomedepotReviewsParams(item_id="320326855", page=page)

    @pytest.mark.parametrize(
        "field",
        [
            "tld",
            "country_code",
            "store_id",
            "customer_zipcode",
            "sort_by",
            "max_page",
            "ratings",
        ],
    )
    def test_unsupported_fields_are_absent_and_rejected(self, field):
        assert field not in HomedepotReviewsParams.model_fields
        with pytest.raises(ValidationError):
            HomedepotReviewsParams(item_id="320326855", **{field: "1"})


class TestHomedepotToolDispatch:
    @pytest.mark.parametrize(
        "tool_name,arguments,expected_path",
        [
            (
                "homedepot_search",
                {"search_term": "cordless drill"},
                "/structured/homedepot/search",
            ),
            (
                "homedepot_product",
                {"item_id": "320326855"},
                "/structured/homedepot/product",
            ),
            (
                "homedepot_reviews",
                {"item_id": "320326855", "page": 2},
                "/structured/homedepot/reviews",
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
        assert params_arg.query_params() == arguments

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

    @pytest.mark.parametrize("tool_name", ["homedepot_product", "homedepot_reviews"])
    @pytest.mark.asyncio
    async def test_call_without_identifier_is_a_tool_error(self, mocker, tool_name):
        mock_run = mocker.patch(
            "scraperapi_mcp_server.sdes.homedepot.run_sde",
            new_callable=mocker.AsyncMock,
        )
        from mcp.server.fastmcp.exceptions import ToolError
        from scraperapi_mcp_server.server import mcp

        with pytest.raises(ToolError, match="Provide one of item_id, gtin or url."):
            await mcp.call_tool(tool_name, {"params": {}})

        mock_run.assert_not_awaited()


class TestHomedepotToolListing:
    @pytest.mark.parametrize(
        "tool_name,title",
        [
            ("homedepot_search", "Home Depot Search"),
            ("homedepot_product", "Home Depot Product"),
            ("homedepot_reviews", "Home Depot Reviews"),
        ],
    )
    @pytest.mark.asyncio
    async def test_tool_is_listed_with_title_and_read_only_annotations(
        self, tool_name, title
    ):
        from scraperapi_mcp_server.server import mcp

        tools = {tool.name: tool for tool in await mcp.list_tools()}
        tool = tools[tool_name]
        assert tool.title == title
        assert tool.annotations.readOnlyHint is True
        assert "When to use:" in tool.description
        assert "When NOT to use:" in tool.description


@pytest.mark.parametrize(
    "model, arguments",
    [
        (HomedepotSearchParams, {"search_term": "drill"}),
        (HomedepotProductParams, {"item_id": "320326855"}),
        (HomedepotReviewsParams, {"item_id": "320326855"}),
    ],
)
def test_output_format_is_not_accepted(model, arguments):
    # Home Depot endpoints return JSON only.
    with pytest.raises(ValidationError):
        model(**arguments, output_format="csv")
