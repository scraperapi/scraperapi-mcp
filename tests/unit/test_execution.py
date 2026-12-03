import inspect

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from scraperapi_mcp_server import execution


async def _request():
    raise AssertionError("the request must not be sent")


@pytest.mark.asyncio
async def test_run_request_closes_the_request_when_the_guard_fails(mocker):
    mocker.patch.object(execution.settings, "API_KEY", "")
    request = _request()

    with pytest.raises(ToolError, match="API_KEY"):
        await execution.run_request(request)

    assert inspect.getcoroutinestate(request) == inspect.CORO_CLOSED
