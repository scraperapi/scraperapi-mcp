import base64

import pytest
from mcp.server.fastmcp import Image
from mcp.server.fastmcp.exceptions import ToolError
from scraperapi_mcp_server.server import mcp
from scraperapi_mcp_server.scrape.scrape import scrape_tool
from scraperapi_mcp_server.scrape.models import Scrape, ScrapeError, ScrapeResult


class TestMCPServer:
    """Test cases for the MCP server."""

    def test_mcp_server_initialization(self):
        assert mcp.name == "ScraperAPI"

    @pytest.mark.asyncio
    async def test_scrape_tool_success(self, mocker):
        mock_basic_scrape = mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
        )
        params = Scrape(url="https://example.com")
        mock_basic_scrape.return_value = ScrapeResult(
            text="<html><body>Test content</body></html>"
        )

        result = await scrape_tool(params)

        assert result == "<html><body>Test content</body></html>"
        mock_basic_scrape.assert_called_once()

    @pytest.mark.asyncio
    async def test_scrape_tool_returns_image(self, mocker):
        mock_basic_scrape = mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
        )
        params = Scrape(url="https://example.com/photo.png")
        fake_image_bytes = b"\x89PNG\r\n\x1a\nfake-image-data"
        mock_basic_scrape.return_value = ScrapeResult(
            image_data=fake_image_bytes, mime_type="image/png"
        )

        result = await scrape_tool(params)

        assert isinstance(result, Image)
        mock_basic_scrape.assert_called_once()

    @pytest.mark.asyncio
    async def test_scrape_returns_image_through_mcp(self, mocker):
        """Goes through FastMCP, which validates/converts the tool's return value."""
        fake_image_bytes = b"\x89PNG\r\n\x1a\nfake-image-data"
        mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
            return_value=ScrapeResult(
                image_data=fake_image_bytes, mime_type="image/png"
            ),
        )

        content = await mcp.call_tool(
            "scrape", {"params": {"url": "https://example.com/photo.png"}}
        )

        assert len(content) == 1
        assert content[0].type == "image"
        assert content[0].mimeType == "image/png"
        assert base64.b64decode(content[0].data) == fake_image_bytes

    @pytest.mark.asyncio
    async def test_scrape_returns_text_through_mcp(self, mocker):
        mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
            return_value=ScrapeResult(text="Test content"),
        )

        content = await mcp.call_tool(
            "scrape", {"params": {"url": "https://example.com"}}
        )

        assert [(c.type, c.text) for c in content] == [("text", "Test content")]

    @pytest.mark.asyncio
    async def test_scrape_tool_with_all_params(self, mocker):
        mock_basic_scrape = mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
        )
        params = Scrape(
            url="https://test.com",
            render=True,
            country_code="CA",
            premium=True,
            ultra_premium=False,
            device_type="mobile",
        )

        mock_basic_scrape.return_value = ScrapeResult(text="Scraped content")

        result = await scrape_tool(params)

        assert result == "Scraped content"
        mock_basic_scrape.assert_called_once()

    @pytest.mark.asyncio
    async def test_scrape_error_raises_tool_error(self, mocker):
        mock_basic_scrape = mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
        )
        params = Scrape(url="https://example.com")
        mock_basic_scrape.side_effect = ScrapeError(
            "HTTP error 403 when scraping 'https://example.com'"
        )

        with pytest.raises(ToolError, match="HTTP error 403"):
            await scrape_tool(params)

    @pytest.mark.asyncio
    async def test_rate_limit_raises_tool_error(self, mocker):
        mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.basic_scrape",
            new_callable=mocker.AsyncMock,
        )
        mocker.patch(
            "scraperapi_mcp_server.scrape.scrape.require_ready",
            side_effect=ToolError("Rate limit exceeded"),
        )
        params = Scrape(url="https://example.com")

        with pytest.raises(ToolError, match="Rate limit exceeded"):
            await scrape_tool(params)
