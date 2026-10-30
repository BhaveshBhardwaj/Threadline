"""Real MCP client transports with conservative credential and process handling.

Connector records store only endpoint/process configuration and environment-variable
names. Secret values are read from the Threadline process environment at call time.
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import re
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from .config import DATA_DIR


def _secret_headers(config: dict[str, Any]) -> dict[str, str]:
    refs = config.get("headers_env", {})
    if not isinstance(refs, dict):
        raise ValueError("headers_env must map header names to environment-variable names")
    headers: dict[str, str] = {}
    for header, env_name in refs.items():
        if not isinstance(header, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,64}", header):
            raise ValueError("Invalid HTTP header name in connector configuration")
        if not isinstance(env_name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", env_name):
            raise ValueError("Credential references must be environment-variable names")
        value = os.environ.get(env_name)
        if not value:
            raise ValueError(f"Connector credential environment variable {env_name} is not set")
        headers[header] = value
    return headers


def _validate_endpoint(url: Any) -> str:
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("A valid MCP endpoint URL is required")
    parsed = urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("MCP endpoint must be an HTTP(S) URL without embedded credentials")
    host = parsed.hostname.casefold()
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    if parsed.scheme == "http" and host not in local_hosts:
        raise ValueError("Plain HTTP MCP endpoints are allowed only on loopback; use HTTPS remotely")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip and not ip.is_loopback and (ip.is_private or ip.is_link_local or ip.is_reserved):
        raise ValueError("Private and link-local IP MCP endpoints are blocked; use loopback or a public HTTPS hostname")
    try:
        resolved = {ipaddress.ip_address(item[4][0].split("%", 1)[0])
                    for item in socket.getaddrinfo(host, parsed.port, type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise ValueError("MCP hostname did not resolve") from exc
    if any(not address.is_global and not address.is_loopback for address in resolved):
        raise ValueError("MCP hostname resolves to a private, link-local, or reserved network")
    if any(address.is_loopback for address in resolved) and host not in local_hosts:
        raise ValueError("Loopback MCP destinations must use an explicit loopback hostname")
    return url


def _stdio_parameters(config: dict[str, Any]) -> StdioServerParameters:
    allowed = {part.strip().casefold() for part in os.getenv("THREADLINE_MCP_STDIO_ALLOWLIST", "").split(",") if part.strip()}
    command = config.get("command")
    if (not isinstance(command, str) or "/" in command or "\\" in command
            or Path(command).name.casefold() not in allowed):
        raise ValueError("This stdio command is not in THREADLINE_MCP_STDIO_ALLOWLIST")
    args = config.get("args", [])
    if not isinstance(args, list) or len(args) > 64 or any(not isinstance(arg, str) or len(arg) > 2000 for arg in args):
        raise ValueError("stdio args must be a list of at most 64 short strings")
    cwd_value = config.get("cwd")
    workspace = (DATA_DIR / "workspace").resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    cwd = Path(cwd_value).resolve() if cwd_value else workspace
    try:
        cwd.relative_to(workspace)
    except ValueError as exc:
        raise ValueError("stdio working directory must stay inside Threadline's workspace") from exc
    refs = config.get("env_vars", [])
    if not isinstance(refs, list) or any(not isinstance(x, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", x) for x in refs):
        raise ValueError("env_vars must list environment-variable names, never secret values")
    env: dict[str, str] = {}
    for name in refs:
        value = os.environ.get(name)
        if not value:
            raise ValueError(f"Connector environment variable {name} is not set")
        env[name] = value
    return StdioServerParameters(command=command, args=args, cwd=str(cwd), env=env)


@asynccontextmanager
async def _session(kind: str, config: dict[str, Any]) -> AsyncIterator[ClientSession]:
    if kind == "mcp_stdio":
        async with stdio_client(_stdio_parameters(config)) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session
        return

    url = _validate_endpoint(config.get("url"))
    headers = _secret_headers(config)
    if kind == "mcp_sse":
        async with sse_client(url, headers=headers, timeout=10, sse_read_timeout=35) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session
        return
    if kind != "mcp_streamable_http":
        raise ValueError("Supported MCP transports are stdio, Streamable HTTP, and legacy SSE")

    async with httpx.AsyncClient(headers=headers, timeout=httpx.Timeout(35, connect=8)) as client:
        async with streamable_http_client(url, http_client=client) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session


async def _with_session(kind: str, config: dict[str, Any], operation: str,
                        tool_name: str | None = None, arguments: dict[str, Any] | None = None):
    async with _session(kind, config) as session:
        if operation == "list_tools":
            result = await session.list_tools()
            tools = []
            for tool in result.tools:
                annotations = getattr(tool, "annotations", None)
                annotations_data = annotations.model_dump(by_alias=True, exclude_none=True) if annotations else {}
                schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {"type": "object", "properties": {}}
                tools.append({
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": schema,
                    "args": schema.get("properties", {}),
                    "annotations": annotations_data,
                })
            return tools
        if operation == "call_tool":
            result = await session.call_tool(tool_name, arguments=arguments or {})
            structured = getattr(result, "structuredContent", None) or getattr(result, "structured_content", None)
            content = [block.model_dump(by_alias=True, exclude_none=True) if hasattr(block, "model_dump") else str(block)
                       for block in (result.content or [])]
            return {"success": not bool(result.isError), "structured": structured, "content": content}
        raise ValueError("Unknown MCP operation")


def list_mcp_tools(kind: str, config: dict[str, Any]) -> list[dict[str, Any]]:
    return asyncio.run(asyncio.wait_for(_with_session(kind, config, "list_tools"), timeout=45))


def call_mcp_tool(kind: str, config: dict[str, Any], tool_name: str,
                  arguments: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(asyncio.wait_for(
        _with_session(kind, config, "call_tool", tool_name, arguments), timeout=45
    ))
