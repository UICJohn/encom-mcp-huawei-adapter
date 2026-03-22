"""Tests for FunctionGraphAdapter."""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from encom_mcp_huawei.function_adapter import (
    FunctionGraphAdapter,
    _json_response,
    _process_mcp_request,
)


class TestJsonResponse:
    def test_creates_response(self):
        resp = _json_response(200, {"status": "ok"})
        assert resp["statusCode"] == 200
        assert resp["headers"]["Content-Type"] == "application/json"
        assert json.loads(resp["body"]) == {"status": "ok"}

    def test_error_response(self):
        resp = _json_response(500, {"error": "boom"})
        assert resp["statusCode"] == 500


class TestFunctionGraphAdapter:
    def test_create_handler(self):
        adapter = FunctionGraphAdapter(
            server_class=MagicMock,
            config_class=None,
        )
        handler = adapter.create_handler()
        assert callable(handler)

    def test_health_check(self):
        mock_config_cls = MagicMock()
        mock_config = MagicMock()
        mock_config.health_check_path = "/health"
        mock_config.server_name = "test"
        mock_config.server_version = "0.1.0"
        mock_config_cls.load.return_value = mock_config

        mock_server_cls = MagicMock()

        adapter = FunctionGraphAdapter(mock_server_cls, mock_config_cls)
        handler = adapter.create_handler()

        result = handler({"path": "/health", "body": "{}"}, None)
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["status"] == "healthy"


# ---------------------------------------------------------------------------
# _process_mcp_request — expanded MCP method coverage
# ---------------------------------------------------------------------------


class TestProcessMCPRequest:
    """Tests for _process_mcp_request with full MCP protocol support."""

    @pytest.mark.asyncio
    async def test_initialize_returns_server_info(self):
        """initialize method should return serverInfo and capabilities."""
        mock_config = MagicMock()
        mock_config.server_name = "video-mcp"
        mock_config.server_version = "1.0.0"
        mock_config.description = "Video processing server"

        mock_server = MagicMock()
        mock_server.config = mock_config

        result = await _process_mcp_request(mock_server, {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {},
        })

        assert result["id"] == 1
        assert result["result"]["serverInfo"]["name"] == "video-mcp"
        assert result["result"]["serverInfo"]["version"] == "1.0.0"
        assert result["result"]["instructions"] == "Video processing server"
        assert result["result"]["protocolVersion"] == "2024-11-05"

    @pytest.mark.asyncio
    async def test_initialize_without_config(self):
        """initialize should use defaults when config is missing."""
        mock_server = MagicMock(spec=[])  # No config attribute

        result = await _process_mcp_request(mock_server, {
            "method": "initialize",
            "id": 2,
        })

        assert result["result"]["serverInfo"]["name"] == "mcp-server"

    @pytest.mark.asyncio
    async def test_tools_list(self):
        """tools/list should return available tools."""
        mock_server = MagicMock()
        mock_server.server.list_tools.return_value = [
            {"name": "search", "description": "Search docs"},
        ]

        result = await _process_mcp_request(mock_server, {
            "method": "tools/list",
            "id": 3,
        })

        assert result["result"]["tools"] == [
            {"name": "search", "description": "Search docs"},
        ]

    @pytest.mark.asyncio
    async def test_tools_call(self):
        """tools/call should invoke a tool with arguments."""
        mock_server = MagicMock()
        mock_server.server.call_tool = AsyncMock(
            return_value={"content": [{"type": "text", "text": "result"}]},
        )

        result = await _process_mcp_request(mock_server, {
            "method": "tools/call",
            "id": 4,
            "params": {"name": "search", "arguments": {"query": "test"}},
        })

        mock_server.server.call_tool.assert_called_once_with("search", {"query": "test"})
        assert result["result"]["content"][0]["text"] == "result"

    @pytest.mark.asyncio
    async def test_resources_list(self):
        """resources/list should return available resources."""
        mock_server = MagicMock()
        mock_server.server.list_resources.return_value = [
            {"uri": "encom://configs", "name": "configs"},
        ]

        result = await _process_mcp_request(mock_server, {
            "method": "resources/list",
            "id": 5,
        })

        assert result["result"]["resources"] == [
            {"uri": "encom://configs", "name": "configs"},
        ]

    @pytest.mark.asyncio
    async def test_resources_list_not_supported(self):
        """resources/list should return empty when server doesn't support it."""
        mock_server = MagicMock(spec=[])
        mock_server.server = MagicMock(spec=[])

        result = await _process_mcp_request(mock_server, {
            "method": "resources/list",
            "id": 6,
        })

        assert result["result"]["resources"] == []

    @pytest.mark.asyncio
    async def test_resources_read(self):
        """resources/read should read a specific resource."""
        mock_server = MagicMock()
        mock_server.server.read_resource = AsyncMock(
            return_value=[{"text": '{"configs": []}'}],
        )

        result = await _process_mcp_request(mock_server, {
            "method": "resources/read",
            "id": 7,
            "params": {"uri": "encom://configs"},
        })

        mock_server.server.read_resource.assert_called_once_with("encom://configs")
        assert result["result"]["contents"] == [{"text": '{"configs": []}'}]

    @pytest.mark.asyncio
    async def test_resources_read_not_supported(self):
        """resources/read should return error when not supported."""
        mock_server = MagicMock(spec=[])
        mock_server.server = MagicMock(spec=[])

        result = await _process_mcp_request(mock_server, {
            "method": "resources/read",
            "id": 8,
            "params": {"uri": "encom://configs"},
        })

        assert result["error"]["code"] == -32601

    @pytest.mark.asyncio
    async def test_unknown_method(self):
        """Unknown methods should return method-not-found error."""
        mock_server = MagicMock()

        result = await _process_mcp_request(mock_server, {
            "method": "unknown/method",
            "id": 9,
        })

        assert result["error"]["code"] == -32601
        assert "unknown/method" in result["error"]["message"]

    @pytest.mark.asyncio
    async def test_tool_call_exception(self):
        """Exceptions in tool calls should be returned as RPC errors."""
        mock_server = MagicMock()
        mock_server.server.call_tool = AsyncMock(
            side_effect=RuntimeError("Tool failed"),
        )

        result = await _process_mcp_request(mock_server, {
            "method": "tools/call",
            "id": 10,
            "params": {"name": "bad_tool", "arguments": {}},
        })

        assert result["error"]["code"] == -32000
        assert "Tool failed" in result["error"]["message"]


class TestContainerConfig:
    def test_default_config(self):
        from encom_mcp_huawei.container_adapter import ContainerConfig

        config = ContainerConfig()
        assert config.swr_region == "cn-north-4"
        assert config.cce_namespace == "default"

    def test_swr_image_url(self):
        from encom_mcp_huawei.container_adapter import ContainerConfig

        config = ContainerConfig(
            swr_region="cn-north-4",
            swr_organization="encom",
            swr_image_name="video-mcp",
            swr_image_tag="v1.0",
        )
        assert config.swr_image_url == "swr.cn-north-4.myhuaweicloud.com/encom/video-mcp:v1.0"


# ---------------------------------------------------------------------------
# FunctionGraphAdapter auth enforcement
# ---------------------------------------------------------------------------


class TestFunctionGraphAdapterAuth:
    """Tests for JWT auth in the FunctionGraph handler."""

    def test_auth_rejects_missing_token(self):
        """Handler should return 401 when auth is enabled and no token."""
        mock_config_cls = MagicMock()
        mock_config = MagicMock()
        mock_config.health_check_path = "/health"
        mock_config.auth_enabled = True
        mock_config_cls.load.return_value = mock_config

        mock_server_cls = MagicMock()
        mock_server_instance = MagicMock()
        mock_server_instance.authenticate_request.side_effect = PermissionError(
            "Missing Authorization header"
        )
        mock_server_cls.return_value = mock_server_instance

        adapter = FunctionGraphAdapter(mock_server_cls, mock_config_cls)
        handler = adapter.create_handler()

        result = handler(
            {"path": "/mcp", "body": '{"method": "tools/list"}', "headers": {}},
            None,
        )
        assert result["statusCode"] == 401
        body = json.loads(result["body"])
        assert "Missing" in body["error"]

    def test_auth_passes_valid_token(self):
        """Handler should process request when auth succeeds."""
        mock_config_cls = MagicMock()
        mock_config = MagicMock()
        mock_config.health_check_path = "/health"
        mock_config.auth_enabled = True
        mock_config_cls.load.return_value = mock_config

        mock_server_cls = MagicMock()
        mock_server_instance = MagicMock()
        mock_server_instance.authenticate_request.return_value = {
            "iss": "encom-be", "sub": "mcp-service",
        }
        mock_server_instance.config = mock_config
        mock_server_instance.server.list_tools.return_value = []
        mock_server_cls.return_value = mock_server_instance

        adapter = FunctionGraphAdapter(mock_server_cls, mock_config_cls)
        handler = adapter.create_handler()

        result = handler(
            {
                "path": "/mcp",
                "body": json.dumps({
                    "jsonrpc": "2.0", "id": 1,
                    "method": "tools/list",
                }),
                "headers": {"Authorization": "Bearer valid-token"},
            },
            None,
        )
        assert result["statusCode"] == 200

    def test_auth_skipped_when_disabled(self):
        """Handler should skip auth when auth_enabled is False."""
        mock_config_cls = MagicMock()
        mock_config = MagicMock()
        mock_config.health_check_path = "/health"
        mock_config.auth_enabled = False
        mock_config_cls.load.return_value = mock_config

        mock_server_cls = MagicMock()
        mock_server_instance = MagicMock()
        mock_server_instance.config = mock_config
        mock_server_instance.server.list_tools.return_value = []
        mock_server_cls.return_value = mock_server_instance

        adapter = FunctionGraphAdapter(mock_server_cls, mock_config_cls)
        handler = adapter.create_handler()

        result = handler(
            {
                "path": "/mcp",
                "body": json.dumps({
                    "jsonrpc": "2.0", "id": 1,
                    "method": "tools/list",
                }),
            },
            None,
        )
        assert result["statusCode"] == 200
        # authenticate_request should NOT have been called
        mock_server_instance.authenticate_request.assert_not_called()

    def test_health_check_bypasses_auth(self):
        """Health check should work even with auth enabled."""
        mock_config_cls = MagicMock()
        mock_config = MagicMock()
        mock_config.health_check_path = "/health"
        mock_config.server_name = "test"
        mock_config.server_version = "0.1.0"
        mock_config.auth_enabled = True
        mock_config_cls.load.return_value = mock_config

        mock_server_cls = MagicMock()

        adapter = FunctionGraphAdapter(mock_server_cls, mock_config_cls)
        handler = adapter.create_handler()

        result = handler({"path": "/health", "body": "{}"}, None)
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["status"] == "healthy"
