import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters, stdio_client

from projetmcp.agent.cli import PACKAGE_ROOT, _run_mcp_tool
from projetmcp.errors import MCPToolError


async def _call_tool(module_name, tool_name, arguments, env=None):
    child_env = os.environ.copy()
    existing_pythonpath = child_env.get("PYTHONPATH")
    pythonpath = os.pathsep.join(
        path for path in (PACKAGE_ROOT, existing_pythonpath) if path
    )
    child_env.update({"PYTHONPATH": pythonpath, **(env or {})})
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", module_name],
        env=child_env,
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments=arguments)

    assert not result.isError
    assert result.content
    assert hasattr(result.content[0], "text")
    return json.loads(result.content[0].text)


@pytest.mark.integration
def test_network_server_returns_real_network_statistics():
    payload = asyncio.run(
        _call_tool(
            "projetmcp.servers.network",
            "get_network_stats",
            {},
        )
    )

    assert payload["success"] is True
    assert payload["bytes_sent"] >= 0
    assert payload["bytes_received"] >= 0
    assert payload["packets_sent"] >= 0
    assert payload["packets_received"] >= 0


@pytest.mark.integration
def test_log_server_returns_failed_logins_from_real_log_file(tmp_path):
    auth_log = tmp_path / "auth.log"
    auth_log.write_text(
        "\n".join(
            (
                "May 9 10:01:23 server sshd[1234]: Failed password for root from 192.0.2.1 port 22 ssh2",
                "May 9 10:01:25 server sshd[1235]: Failed password for admin from 192.0.2.1 port 22 ssh2",
                "May 9 10:01:28 server sshd[1236]: Accepted password for alice from 192.0.2.2 port 22 ssh2",
            )
        ),
        encoding="utf-8",
    )

    payload = asyncio.run(
        _call_tool(
            "projetmcp.servers.logs",
            "get_failed_logins",
            {},
            env={"AUTH_LOG_PATH": str(auth_log)},
        )
    )

    assert payload["success"] is True
    assert payload["failed_users"] == {"root": 1, "admin": 1}
    assert payload["total_unique_users"] == 2


@pytest.mark.integration
def test_unavailable_mcp_server_raises_explicit_error():
    with pytest.raises(MCPToolError, match="Unable to call MCP tool"):
        _run_mcp_tool(
            "projetmcp.servers.module_that_does_not_exist",
            "missing_tool",
            {},
        )
