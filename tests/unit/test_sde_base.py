from typing import Annotated, Optional

import pytest
from pydantic import Field, ValidationError

from scraperapi_mcp_server.execution import run_sde
from scraperapi_mcp_server.sdes.base import (
    BaseSdeOutputParams,
    BaseSdeParams,
    SdeOutputFormat,
    fetch_sde,
)


class _ExampleParams(BaseSdeParams):
    """A stand-in family model exercising required input + an aliased field."""

    query: Annotated[str, Field(description="Search query")]
    sort_by: Annotated[
        Optional[str],
        Field(default=None, serialization_alias="s", description="Sort order"),
    ]


class _SlimParams(BaseSdeOutputParams):
    """A stand-in for a family that takes no tld / country_code."""

    query: Annotated[str, Field(description="Search query")]
    sources: Annotated[Optional[bool], Field(default=None, description="Flag")]


class TestBaseSdeOutputParams:
    def test_only_has_output_format(self):
        assert set(BaseSdeOutputParams.model_fields) == {"output_format"}

    def test_base_sde_params_extends_it(self):
        assert issubclass(BaseSdeParams, BaseSdeOutputParams)
        assert set(BaseSdeParams.model_fields) == {
            "output_format",
            "tld",
            "country_code",
        }

    def test_query_params_defaults_and_serialization(self):
        assert _SlimParams(query="x").query_params() == {
            "query": "x",
            "output_format": "json",
        }
        result = _SlimParams(
            query="x", sources=True, output_format=SdeOutputFormat.CSV
        ).query_params()
        assert result["sources"] == "true"
        assert result["output_format"] == "csv"

    def test_whitespace_stripped(self):
        assert _SlimParams(query="  x  ").query == "x"

    @pytest.mark.parametrize("field", ["tld", "country_code", "bogus"])
    def test_tld_and_country_code_rejected(self, field):
        with pytest.raises(ValidationError):
            _SlimParams(query="x", **{field: "us"})


class TestQueryParams:
    def test_defaults_only_emit_output_format(self):
        params = _ExampleParams(query="laptops")
        assert params.query_params() == {"query": "laptops", "output_format": "json"}

    def test_enum_unwrapped_and_none_dropped(self):
        params = _ExampleParams(query="laptops", output_format=SdeOutputFormat.CSV)
        result = params.query_params()
        assert result["output_format"] == "csv"
        assert "tld" not in result
        assert "country_code" not in result

    def test_serialization_alias_applied(self):
        params = _ExampleParams(query="laptops", sort_by="price-asc")
        result = params.query_params()
        assert result["s"] == "price-asc"
        assert "sort_by" not in result

    def test_optional_common_params_included_when_set(self):
        params = _ExampleParams(query="x", tld="co.uk", country_code="gb")
        result = params.query_params()
        assert result["tld"] == "co.uk"
        assert result["country_code"] == "gb"

    def test_extra_fields_forbidden(self):
        with pytest.raises(ValidationError):
            _ExampleParams(query="x", bogus="y")


class TestFetchSde:
    @pytest.mark.asyncio
    async def test_builds_url_and_injects_auth(self, mocker):
        mock_response = mocker.Mock()
        mock_response.text = '{"results": []}'
        mock_get = mocker.patch(
            "scraperapi_mcp_server.sdes.base.http.get",
            new_callable=mocker.AsyncMock,
            return_value=mock_response,
        )
        mock_settings = mocker.patch("scraperapi_mcp_server.sdes.base.settings")
        mock_settings.API_KEY = "test_api_key"
        mock_settings.API_URL = "https://api.scraperapi.com"
        mock_settings.SCRAPER_SDK = "mcp-server"

        result = await fetch_sde(
            "/structured/amazon/search", _ExampleParams(query="laptops")
        )

        assert result == '{"results": []}'
        mock_get.assert_called_once()
        _, kwargs = mock_get.call_args
        assert (
            mock_get.call_args.args[0]
            == "https://api.scraperapi.com/structured/amazon/search"
        )
        assert kwargs["params"] == {
            "query": "laptops",
            "output_format": "json",
            "api_key": "test_api_key",
            "scraper_sdk": "mcp-server",
        }

    @pytest.mark.asyncio
    async def test_default_timeout_is_none(self, mocker):
        mock_get = mocker.patch(
            "scraperapi_mcp_server.sdes.base.http.get",
            new_callable=mocker.AsyncMock,
            return_value=mocker.Mock(text="{}"),
        )

        await fetch_sde("/structured/amazon/search", _ExampleParams(query="x"))

        assert mock_get.call_args.kwargs["timeout"] is None

    @pytest.mark.asyncio
    async def test_timeout_reaches_http_get(self, mocker):
        mock_get = mocker.patch(
            "scraperapi_mcp_server.sdes.base.http.get",
            new_callable=mocker.AsyncMock,
            return_value=mocker.Mock(text="{}"),
        )

        await fetch_sde("/structured/x/y", _SlimParams(query="x"), timeout=120)

        assert mock_get.call_args.kwargs["timeout"] == 120


class TestRunSdeTimeout:
    @pytest.mark.asyncio
    async def test_timeout_passed_through_to_http_get(self, mocker):
        mock_get = mocker.patch(
            "scraperapi_mcp_server.sdes.base.http.get",
            new_callable=mocker.AsyncMock,
            return_value=mocker.Mock(text='{"ok": true}'),
        )

        result = await run_sde("/structured/x/y", _SlimParams(query="x"), timeout=90)

        assert result == '{"ok": true}'
        assert mock_get.call_args.kwargs["timeout"] == 90

    @pytest.mark.asyncio
    async def test_no_timeout_by_default(self, mocker):
        mock_get = mocker.patch(
            "scraperapi_mcp_server.sdes.base.http.get",
            new_callable=mocker.AsyncMock,
            return_value=mocker.Mock(text="{}"),
        )

        await run_sde("/structured/x/y", _SlimParams(query="x"))

        assert mock_get.call_args.kwargs["timeout"] is None
