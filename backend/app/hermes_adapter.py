"""Narrow Hermes-compatible tool-call parser; this is not the Hermes Agent runtime."""

import json
import re
from typing import Any

from .db import connect
from .mcp_connectors import get_all_available_tools


HERMES_SYSTEM_PROMPT = """You are Threadline's tool-call adapter.
You have access to the following tools:

<tools>
{tools_json}
</tools>

To call a tool, respond using the following XML format:
<thought>
Reason about what to do next based on user intent and available tools.
</thought>
<tool_call>
{{"name": "tool_name", "arguments": {{"arg_name": "arg_value"}}}}
</tool_call>

Never claim a side effect completed without an execution receipt. External calls require explicit user confirmation."""


def build_hermes_tools_manifest() -> str:
    """Expose only local read-only tools to the Hermes-compatible parser."""
    manifests = [
        {
            "type": "function",
            "function": {
                "name": "memory.open_loops",
                "description": "Read the user's current open commitments from local Threadline memory.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "source.list",
                "description": "List imported source titles and metadata without reading their contents.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "source.get",
                "description": "Read a short preview of one imported source by its Threadline source ID.",
                "parameters": {
                    "type": "object",
                    "properties": {"source_id": {"type": "string"}},
                    "required": ["source_id"],
                    "additionalProperties": False,
                }
            }
        },
    ]
    for tool in get_all_available_tools():
        if tool.get("category") != "mcp_connector" or tool.get("annotations", {}).get("readOnlyHint") is not True:
            continue
        manifests.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description", "Read-only MCP tool"),
                "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
            },
        })
    return json.dumps(manifests, indent=2)


def parse_hermes_response(model_output: str) -> dict[str, Any]:
    """Extract <thought> and <tool_call> from a Hermes-formatted agent response."""
    thought_match = re.search(r"<thought>(.*?)</thought>", model_output, re.DOTALL)
    thought = thought_match.group(1).strip() if thought_match else ""

    tool_call_match = re.search(r"<tool_call>(.*?)</tool_call>", model_output, re.DOTALL)
    tool_call = None
    if tool_call_match:
        raw_call = tool_call_match.group(1).strip()
        try:
            tool_call = json.loads(raw_call)
        except json.JSONDecodeError:
            # Fallback regex extraction
            name_m = re.search(r'"name":\s*"([^"]+)"', raw_call)
            tool_call = {"name": name_m.group(1) if name_m else "unknown", "arguments": {}}

    # Clean text response (removing XML tags)
    clean_text = re.sub(r"<thought>.*?</thought>", "", model_output, flags=re.DOTALL)
    clean_text = re.sub(r"<tool_call>.*?</tool_call>", "", clean_text, flags=re.DOTALL).strip()

    return {
        "thought": thought,
        "tool_call": tool_call,
        "clean_text": clean_text or "Processed agent step."
    }


def format_hermes_tool_response(tool_name: str, result: Any) -> str:
    """Format tool execution output into a Hermes <tool_response> payload."""
    return f"<tool_response>\n{{\"name\": \"{tool_name}\", \"content\": {json.dumps(result)}}}\n</tool_response>"


def execute_hermes_tool_call(tool_call: dict[str, Any]) -> dict[str, Any]:
    """Run a single allowlisted, local read-only tool; reject everything else."""
    name = tool_call.get("name", "")
    args = tool_call.get("arguments", {})
    if not isinstance(args, dict):
        return {"success": False, "message": "Tool arguments must be a JSON object."}

    if name == "memory.open_loops" and not args:
        with connect() as db:
            rows = db.execute(
                "SELECT id,title,kind,due_at,confidence FROM loops WHERE status='open' "
                "ORDER BY due_at IS NULL,due_at LIMIT 100"
            ).fetchall()
        items = [dict(row) for row in rows]
        return {"success": True, "tool_name": name, "result": {"loops": items},
                "message": f"Read {len(items)} open commitment(s) from local memory."}

    if name == "source.list" and not args:
        with connect() as db:
            rows = db.execute(
                "SELECT id,filename,kind,title,created_at,scanned FROM sources "
                "ORDER BY created_at DESC LIMIT 100"
            ).fetchall()
        items = [dict(row) for row in rows]
        return {"success": True, "tool_name": name, "result": {"sources": items},
                "message": f"Listed {len(items)} imported source(s); source contents were not read."}

    if name == "source.get" and set(args) == {"source_id"} and isinstance(args["source_id"], str):
        with connect() as db:
            row = db.execute(
                "SELECT id,filename,kind,title,content,created_at FROM sources WHERE id=?",
                (args["source_id"],),
            ).fetchone()
        if not row:
            return {"success": False, "tool_name": name, "message": "Source not found."}
        result = dict(row)
        result["preview"] = re.sub(r"\s+", " ", result.pop("content")).strip()[:600]
        return {"success": True, "tool_name": name, "result": result,
                "message": f"Read a short preview of '{result['title']}'."}

    matching_tools = [tool for tool in get_all_available_tools()
                      if tool.get("name") == name and tool.get("category") == "mcp_connector"
                      and tool.get("annotations", {}).get("readOnlyHint") is True]
    if len(matching_tools) == 1:
        tool = matching_tools[0]
        return {"success": False, "approval_required": True, "tool_name": name,
                "connector_id": tool["connector_id"], "connector_name": tool["connector_name"],
                "args": args,
                "message": f"Review the arguments before sending this request to {tool['connector_name']}."}

    return {"success": False, "tool_name": name,
            "message": "That tool is not available through the read-only Hermes-compatible interface."}

