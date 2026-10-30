"""Persistent connector registry backed by the official MCP Python client."""

from __future__ import annotations

import json
import re
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from jsonschema import ValidationError as JsonSchemaError, validate as validate_json
from pydantic import BaseModel, ConfigDict, Field

from .db import connect, json_value, now_iso
from .mcp_runtime import call_mcp_tool, list_mcp_tools
from .workflows import TOOL_MANIFESTS, _run_tool

router = APIRouter(prefix="/api/connectors", tags=["mcp_connectors"])


class RegisterConnectorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_.-]+$")
    display_name: str = Field(min_length=2, max_length=100)
    kind: Literal["mcp_stdio", "mcp_streamable_http", "mcp_sse"]
    description: str = Field(min_length=5, max_length=300)
    config: dict[str, Any]


class CallToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_name: str = Field(min_length=2, max_length=128)
    connector_id: str | None = Field(default=None, max_length=64)
    args: dict[str, Any] = Field(default_factory=dict)
    source_caller: Literal["live_assistant", "workflow", "manual", "mcp_studio"] = "manual"
    confirmed: bool = False


def _validate_config(kind: str, config: dict[str, Any]) -> None:
    allowed = {"mcp_stdio": {"command", "args", "cwd", "env_vars"},
               "mcp_streamable_http": {"url", "headers_env"},
               "mcp_sse": {"url", "headers_env"}}[kind]
    unknown = set(config) - allowed
    if unknown:
        raise ValueError(f"Unsupported connector config fields: {', '.join(sorted(unknown))}")
    # Validate all secret references before persistence so a failed handshake cannot
    # leave a pasted credential in the local connector database.
    if kind != "mcp_stdio":
        if not isinstance(config.get("url"), str):
            raise ValueError("MCP HTTP transports require a url")
        refs = config.get("headers_env", {})
        if not isinstance(refs, dict):
            raise ValueError("headers_env must map header names to environment-variable names")
        for header, env_name in refs.items():
            if not isinstance(header, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,64}", header):
                raise ValueError("Invalid HTTP header name")
            if not isinstance(env_name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", env_name):
                raise ValueError("Credentials must be environment-variable names, never raw values")
    else:
        if not isinstance(config.get("command"), str):
            raise ValueError("MCP stdio transport requires a command")
        refs = config.get("env_vars", [])
        if not isinstance(refs, list) or any(not isinstance(name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", name) for name in refs):
            raise ValueError("env_vars must list environment-variable names, never secret values")


def _public_tool(connector: dict[str, Any], tool: dict[str, Any]) -> dict[str, Any]:
    annotations = tool.get("annotations", {})
    is_read = annotations.get("readOnlyHint") is True
    return {
        "name": f"{connector['name']}.{tool['name']}",
        "mcp_tool_name": tool["name"],
        "category": "mcp_connector",
        "connector_id": connector["id"],
        "connector_name": connector["display_name"],
        "kind": connector["kind"],
        "description": tool.get("description", ""),
        "args": tool.get("args", {}),
        "input_schema": tool.get("input_schema", {"type": "object", "properties": {}}),
        "annotations": annotations,
        "risk": "low" if is_read else "high",
        "side_effects": "read" if is_read else "write_or_unknown",
        "enabled": bool(connector["enabled"]) and connector["status"] == "connected",
    }


def get_workflow_tool_manifests() -> dict[str, dict[str, Any]]:
    """Expose connected MCP tools to workflow compilation with explicit egress/risk metadata."""
    type_map = {"string": "string", "integer": "integer", "boolean": "boolean",
                "object": "object", "array": "object"}
    with connect() as db:
        rows = db.execute("SELECT id,name,kind,display_name,tools FROM mcp_connectors WHERE status='connected' AND enabled=1").fetchall()
    manifests: dict[str, dict[str, Any]] = {}
    for row in rows:
        for tool in json_value(row["tools"], []):
            raw_name = tool.get("name")
            if not isinstance(raw_name, str):
                continue
            name = f"{row['name']}.{raw_name}"
            if name in TOOL_MANIFESTS:
                continue
            schema = tool.get("input_schema", {})
            properties = schema.get("properties", {}) if isinstance(schema, dict) else {}
            required = schema.get("required", []) if isinstance(schema, dict) else []
            args = {}
            unsupported = False
            for arg, definition in properties.items():
                type_name = type_map.get(definition.get("type")) if isinstance(definition, dict) else None
                if not type_name:
                    unsupported = True
                    break
                args[arg] = type_name
            if unsupported or set(required) - set(args):
                continue
            is_read = tool.get("annotations", {}).get("readOnlyHint") is True
            manifests[name] = {
                "side_effects": "external_read" if is_read else "external_write",
                "risk": "low" if is_read else "high",
                "inverse": None,
                "needs_scope": f"mcp.{row['name']}",
                "data_egress": f"MCP server: {row['display_name']}",
                "outputs": {"result": "object", "success": "boolean"},
                "output_taint": "untrusted",
                "args": args,
                "required_args": required,
                "connector_id": row["id"],
                "mcp_tool_name": raw_name,
            }
    return manifests


def get_all_available_tools() -> list[dict[str, Any]]:
    """List local workflow tools and only MCP tools confirmed by a real handshake."""
    catalog = [{
        "name": name,
        "category": "built_in",
        "connector_name": "Threadline local tools",
        "description": f"Local Threadline tool ({manifest.get('side_effects', 'read')}; {manifest.get('risk', 'low')} risk)",
        "args": manifest.get("args", {}),
        "risk": manifest.get("risk", "low"),
        "side_effects": manifest.get("side_effects", "read"),
        "enabled": True,
    } for name, manifest in TOOL_MANIFESTS.items()]

    with connect() as db:
        connectors = db.execute(
            "SELECT id,name,display_name,kind,status,tools,enabled FROM mcp_connectors ORDER BY name"
        ).fetchall()
    for row in connectors:
        connector = dict(row)
        if connector["status"] != "connected" or not connector["enabled"]:
            continue
        for tool in json_value(connector["tools"], []):
            catalog.append(_public_tool(connector, tool))
    return catalog


def _execute_builtin(tool_name: str, args: dict[str, Any], confirmed: bool) -> dict[str, Any]:
    manifest = TOOL_MANIFESTS.get(tool_name)
    if not manifest:
        raise HTTPException(404, "Tool is not registered")
    if manifest.get("side_effects") not in {"read", "verification"} and not confirmed:
        raise HTTPException(428, "This local tool can change data. Confirm the operation before running it.")
    expected = manifest.get("args", {})
    if set(args) - set(expected):
        raise HTTPException(422, f"Unexpected arguments for {tool_name}")
    try:
        result = _run_tool(tool_name, args)
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"tool_name": tool_name, "category": "built_in", "success": True, "result": result}


def execute_universal_tool(
    tool_name: str,
    args: dict[str, Any],
    caller: str = "manual",
    connector_id: str | None = None,
    confirmed: bool = False,
) -> dict[str, Any]:
    """Execute local tools or a discovered MCP tool; never return fake connector data."""
    if tool_name in TOOL_MANIFESTS:
        return _execute_builtin(tool_name, args, confirmed)

    with connect() as db:
        rows = db.execute(
            "SELECT * FROM mcp_connectors WHERE status='connected' AND enabled=1 ORDER BY name"
        ).fetchall()
    matches = []
    for row in rows:
        connector = dict(row)
        if connector_id and connector["id"] != connector_id:
            continue
        for tool in json_value(connector["tools"], []):
            if f"{connector['name']}.{tool.get('name')}" == tool_name:
                matches.append((connector, tool))
    if not matches:
        raise HTTPException(404, "Tool not found on an enabled, connected MCP server")
    if len(matches) > 1:
        raise HTTPException(409, "This tool name exists on multiple MCP servers; provide connector_id")
    connector, tool = matches[0]
    annotations = tool.get("annotations", {})
    if not confirmed:
        access = "read-only" if annotations.get("readOnlyHint") is True else "write-capable or unknown"
        raise HTTPException(428, f"This external {access} MCP call can disclose its arguments to {connector['display_name']}. Review and confirm before execution.")
    try:
        validate_json(instance=args, schema=tool.get("input_schema", {"type": "object", "properties": {}}))
    except JsonSchemaError as exc:
        raise HTTPException(422, f"Tool arguments do not match the server schema: {exc.message}") from exc
    call_id = "egress_mcp_" + uuid4().hex[:12]
    payload = json.dumps({"tool": tool_name, "arguments": args}, ensure_ascii=False)
    with connect() as db:
        db.execute(
            "INSERT INTO egress_events(id,model,source_ids,redacted_fields,payload,status,created_at,response_summary) VALUES(?,?,?,?,?,?,?,?)",
            (call_id, f"MCP: {connector['display_name']}", "[]", 0, payload, "sending", now_iso(), None),
        )
    try:
        result = call_mcp_tool(connector["kind"], json_value(connector["config"], {}), tool.get("name"), args)
    except Exception as exc:
        safe_error = str(exc).splitlines()[0][:300]
        with connect() as db:
            db.execute("UPDATE mcp_connectors SET status='disconnected',updated_at=? WHERE id=?",
                       (now_iso(), connector["id"]))
            db.execute("UPDATE egress_events SET status='failed',response_summary=? WHERE id=?",
                       (safe_error, call_id))
        raise HTTPException(502, f"MCP tool call failed; connector marked disconnected: {safe_error}") from exc

    with connect() as db:
        db.execute("UPDATE egress_events SET status=?,response_summary=? WHERE id=?",
                   ("sent" if result.get("success") else "failed",
                    "MCP tool call completed" if result.get("success") else "MCP server returned an error", call_id))
        db.execute("INSERT INTO activity(id,event_type,detail,created_at) VALUES(?,?,?,?)",
                   (str(uuid4()), "mcp_tool_called", f"{connector['name']} · {tool_name} · caller={caller}", now_iso()))
    return {"tool_name": tool_name, "connector_id": connector["id"], "connector_name": connector["display_name"],
            "egress_receipt_id": call_id, **result}


@router.get("")
@router.get("/")
def list_connectors():
    with connect() as db:
        rows = db.execute("SELECT * FROM mcp_connectors ORDER BY created_at ASC").fetchall()
    return [{
        "id": row["id"], "name": row["name"], "display_name": row["display_name"],
        "kind": row["kind"], "description": row["description"], "status": row["status"],
        "config": json_value(row["config"], {}), "tools": json_value(row["tools"], []),
        "enabled": bool(row["enabled"]), "updated_at": row["updated_at"],
    } for row in rows]


def _probe_and_save(connector_id: str, kind: str, config: dict[str, Any]) -> list[dict[str, Any]]:
    tools = list_mcp_tools(kind, config)
    names = [tool["name"] for tool in tools]
    if len(names) != len(set(names)):
        raise ValueError("MCP server returned duplicate tool names")
    with connect() as db:
        db.execute("UPDATE mcp_connectors SET status='connected',tools=?,enabled=1,updated_at=? WHERE id=?",
                   (json.dumps(tools, ensure_ascii=False), now_iso(), connector_id))
    return tools


@router.post("")
@router.post("/")
def register_connector(body: RegisterConnectorRequest):
    try:
        _validate_config(body.kind, body.config)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    connector_id = "conn_" + uuid4().hex[:10]
    now = now_iso()
    with connect() as db:
        db.execute(
            """INSERT INTO mcp_connectors(id,name,display_name,kind,description,status,config,tools,enabled,created_at,updated_at)
               VALUES(?,?,?,?,?,'connecting',?,'[]',0,?,?)
               ON CONFLICT(name) DO UPDATE SET display_name=excluded.display_name,kind=excluded.kind,
               description=excluded.description,status='connecting',config=excluded.config,tools='[]',enabled=0,updated_at=excluded.updated_at""",
            (connector_id, body.name, body.display_name, body.kind, body.description,
             json.dumps(body.config, ensure_ascii=False), now, now),
        )
        row = db.execute("SELECT id FROM mcp_connectors WHERE name=?", (body.name,)).fetchone()
        connector_id = row["id"]
    try:
        tools = _probe_and_save(connector_id, body.kind, body.config)
    except Exception as exc:
        with connect() as db:
            db.execute("UPDATE mcp_connectors SET status='disconnected',enabled=0,tools='[]',updated_at=? WHERE id=?",
                       (now_iso(), connector_id))
        raise HTTPException(502, f"MCP handshake failed; connector saved as disconnected: {str(exc).splitlines()[0][:300]}") from exc
    return {"registered": True, "connector_id": connector_id, "name": body.name,
            "status": "connected", "tools": tools}


@router.post("/{connector_id}/probe")
def probe_connector(connector_id: str):
    with connect() as db:
        row = db.execute("SELECT kind,config FROM mcp_connectors WHERE id=?", (connector_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Connector not found")
    config = json_value(row["config"], {})
    try:
        tools = _probe_and_save(connector_id, row["kind"], config)
    except Exception as exc:
        with connect() as db:
            db.execute("UPDATE mcp_connectors SET status='disconnected',enabled=0,updated_at=? WHERE id=?",
                       (now_iso(), connector_id))
        raise HTTPException(502, f"MCP handshake failed: {str(exc).splitlines()[0][:300]}") from exc
    return {"connector_id": connector_id, "status": "connected", "tools": tools}


@router.post("/{connector_id}/toggle")
def toggle_connector(connector_id: str):
    with connect() as db:
        row = db.execute("SELECT enabled,status FROM mcp_connectors WHERE id=?", (connector_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Connector not found")
        if not row["enabled"] and row["status"] != "connected":
            raise HTTPException(409, "Connector is not connected. Probe it after configuring its MCP transport first.")
        new_value = 0 if row["enabled"] else 1
        db.execute("UPDATE mcp_connectors SET enabled=?,updated_at=? WHERE id=?",
                   (new_value, now_iso(), connector_id))
    return {"connector_id": connector_id, "enabled": bool(new_value)}


@router.get("/all_tools")
def get_unified_tool_catalog():
    tools = get_all_available_tools()
    return {"total_tools": len(tools), "tools": tools}


@router.post("/call_tool")
def api_call_tool(body: CallToolRequest):
    return execute_universal_tool(body.tool_name, body.args, body.source_caller,
                                  body.connector_id, body.confirmed)
