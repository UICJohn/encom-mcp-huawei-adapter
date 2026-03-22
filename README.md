# Encom MCP Huawei Adapter

华为云部署适配器，为 Encom MCP 服务器提供华为云 FunctionGraph 和 CCE 容器部署支持。

## 设计理念

MCP 服务器项目（如 video-mcp、document-mcp）只关注 MCP 协议的工具实现。
华为云部署的适配逻辑由本库统一提供，保持职责分离。

## 组件

### FunctionGraphAdapter

将任意 `BaseMCPServer` 适配为华为云 FunctionGraph HTTP 触发器：

```python
from video_mcp.server import VideoMCPServer
from video_mcp.config import VideoMCPConfig
from encom_mcp_huawei import FunctionGraphAdapter

adapter = FunctionGraphAdapter(VideoMCPServer, VideoMCPConfig)
handler = adapter.create_handler()
# 部署到 FunctionGraph，入口函数: handler
```

### ContainerConfig

华为云容器服务 (CCE) + 镜像仓库 (SWR) 配置：

```python
from encom_mcp_huawei import ContainerConfig

config = ContainerConfig()
print(config.swr_image_url)
# swr.cn-north-4.myhuaweicloud.com/org/image:tag
```

## 使用模式

创建华为云专用部署项目（如 `huawei-video-mcp`），组合 adapter + MCP server：

```
huawei-video-mcp/
├── handler.py       # FunctionGraph 入口
├── Dockerfile       # CCE 容器部署
└── pyproject.toml   # 依赖 video-mcp + encom-mcp-huawei-adapter
```

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| HUAWEI_SWR_REGION | SWR 区域 | cn-north-4 |
| HUAWEI_SWR_ORGANIZATION | SWR 组织 | |
| HUAWEI_SWR_IMAGE_NAME | 镜像名称 | |
| HUAWEI_SWR_IMAGE_TAG | 镜像标签 | latest |
| HUAWEI_CCE_CLUSTER_ID | CCE 集群 ID | |
| HUAWEI_CCE_NAMESPACE | K8s 命名空间 | default |

## License

MIT
