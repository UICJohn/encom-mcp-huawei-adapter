"""华为云容器服务 (CCE) 部署配置.

为 MCP 服务器提供华为云容器部署的配置和工具。
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class ContainerConfig(BaseSettings):
    """华为云容器服务部署配置.

    提供 CCE (Cloud Container Engine) 和 SWR (Software Repository)
    相关的部署配置。

    Usage:
        ```python
        config = ContainerConfig()
        print(config.swr_image_url)
        ```
    """

    model_config = SettingsConfigDict(
        env_prefix="HUAWEI_",
        extra="ignore",
    )

    # SWR (镜像仓库)
    swr_region: str = "cn-north-4"
    swr_organization: str = ""
    swr_image_name: str = ""
    swr_image_tag: str = "latest"

    # CCE
    cce_cluster_id: str = ""
    cce_namespace: str = "default"

    # IAM
    iam_domain: str = ""
    iam_project_id: str = ""

    @property
    def swr_image_url(self) -> str:
        """Full SWR image URL."""
        return (
            f"swr.{self.swr_region}.myhuaweicloud.com/"
            f"{self.swr_organization}/{self.swr_image_name}:{self.swr_image_tag}"
        )
