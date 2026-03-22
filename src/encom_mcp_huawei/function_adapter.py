"""华为云 FunctionGraph 适配器.

将 MCP Server 适配为华为云 FunctionGraph HTTP 触发器的入口函数。
支持任意 BaseMCPServer 子类的部署。

Usage:
    ```python
    from video_mcp.server import VideoMCPServer
    from video_mcp.config import VideoMCPConfig
    from encom_mcp_huawei import FunctionGraphAdapter

    adapter = FunctionGraphAdapter(VideoMCPServer, VideoMCPConfig)
    handler = adapter.create_handler()
    # FunctionGraph 入口: handler(event, context)
    ```
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable, Type

logger = logging.getLogger(__name__)


class FunctionGraphAdapter:
    """Adapts an MCP server to Huawei Cloud FunctionGraph HTTP trigger.

    Converts HTTP trigger events into MCP protocol (JSON-RPC) messages
    and returns appropriate responses.

    Args:
        server_class: BaseMCPServer subclass to instantiate.
        config_class: MCPServerConfig subclass for configuration.
    """

    def __init__(
        self,
        server_class: Type,
        config_class: Type | None = None,
    ):
        self.server_class = server_class
        self.config_class = config_class

    def create_handler(self) -> Callable:
        """Create a FunctionGraph-compatible handler function.

        Returns:
            A callable `handler(event, context) -> dict` suitable for
            FunctionGraph HTTP trigger.
        """
        from encom_mcp.config import MCPServerConfig

        config_class = self.config_class or MCPServerConfig
        server_class = self.server_class

        def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
            """FunctionGraph HTTP trigger entry point."""
            try:
                config = config_class.load()
                server_instance = server_class(config=config)

                # Parse request
                body = event.get("body", "{}")
                if isinstance(body, str):
                    body = json.loads(body)

                # Health check
                path = event.get("path", "/")
                if path == config.health_check_path:
                    return _json_response(200, {
                        "status": "healthy",
                        "server": config.server_name,
                        "version": config.server_version,
                    })

                # Authentication — verify service JWT from encom-be
                if getattr(config, "auth_enabled", False):
                    request_headers = event.get("headers", {})
                    try:
                        server_instance.authenticate_request(request_headers)
                    except PermissionError as auth_err:
                        return _json_response(401, {
                            "error": str(auth_err),
                        })

                # Process MCP JSON-RPC request
                loop = asyncio.new_event_loop()
                try:
                    result = loop.run_until_complete(
                        _process_mcp_request(server_instance, body)
                    )
                finally:
                    loop.close()

                return _json_response(200, result)

            except Exception as e:
                logger.error("FunctionGraph handler error: %s", e)
                return _json_response(500, {"error": str(e)})

        return handler


async def _process_mcp_request(server: Any, request: dict) -> dict:
    """Process an MCP JSON-RPC request.

    Supports the core MCP methods required by encom-be:

    * ``initialize`` — returns server info and capabilities.
    * ``tools/list`` — returns available tools.
    * ``tools/call`` — invokes a tool.
    * ``resources/list`` — lists resources (for encom-mcp protocol).
    * ``resources/read`` — reads a resource.

    Args:
        server: MCP server instance.
        request: JSON-RPC request dict.

    Returns:
        JSON-RPC response dict.
    """
    method = request.get("method", "")
    params = request.get("params", {})
    request_id = request.get("id")

    try:
        if method == "initialize":
            # Return server info and capabilities
            config = getattr(server, "config", None)
            server_name = getattr(config, "server_name", "mcp-server") if config else "mcp-server"
            server_version = getattr(config, "server_version", "0.1.0") if config else "0.1.0"
            description = getattr(config, "description", None) if config else None
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": server_name,
                        "version": server_version,
                    },
                    "instructions": description,
                },
            }
        elif method == "tools/list":
            tools = server.server.list_tools()
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"tools": tools},
            }
        elif method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})
            result = await server.server.call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": result,
            }
        elif method == "resources/list":
            if hasattr(server.server, "list_resources"):
                resources = server.server.list_resources()
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"resources": resources},
                }
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"resources": []},
            }
        elif method == "resources/read":
            uri = params.get("uri", "")
            if hasattr(server.server, "read_resource"):
                content = await server.server.read_resource(uri)
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"contents": content},
                }
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": "resources/read not supported"},
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
    except Exception as e:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32000, "message": str(e)},
        }


def _json_response(status_code: int, body: dict) -> dict:
    """Create a FunctionGraph HTTP response."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
