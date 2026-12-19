"""Playwright 渲染引擎配置模型。"""

from typing import Literal

from pydantic import BaseModel, Field

# 支持的浏览器内核类型
BROWSER_TYPES = ('chromium', 'firefox', 'webkit')
# 浏览器默认下载镜像（npmmirror，对应 PLAYWRIGHT_DOWNLOAD_HOST）
DEFAULT_DOWNLOAD_MIRROR = 'https://cdn.npmmirror.com/binaries/playwright'


class PlaywrightConfig(BaseModel):
    """
    Playwright 渲染引擎的业务配置。

    字段会持久化到 `Config/Extensions/Playwright.toml`，并可在 WebUI
    扩展管理面板中动态生成表单编辑。使用 pydantic 约束（如 `ge=`）
    可实现输入校验，校验失败时不会写入配置。
    """

    # 浏览器内核类型（空表示未选择，选择后会自动安装对应浏览器）
    browser_type: Literal['chromium', 'firefox', 'webkit', ''] = Field(
        default='',
        description='浏览器内核类型（chromium / firefox / webkit），选择后会自动安装对应浏览器，推荐使用 chromium',
    )

    # 视口宽度（像素），模板未提供设计尺寸时作为回退值
    viewport_width: int = Field(default=800, ge=100, le=4096, description='渲染视口宽度（像素），模板未指定尺寸时使用')

    # 视口高度（像素），0 表示自适应内容高度；模板未提供设计尺寸时作为回退值
    viewport_height: int = Field(default=0, ge=0, le=4096, description='渲染视口高度（像素），0 表示自适应内容高度')

    # 设备像素比（清晰度）
    device_scale_factor: float = Field(default=2.0, ge=1.0, le=4.0, description='设备像素比，越大图片越清晰')

    # 页面加载完成后额外等待时间（毫秒），用于等待字体/图片等异步资源
    wait_ms: int = Field(default=200, ge=0, le=10000, description='页面加载后额外等待时间（毫秒）')

    # 浏览器内核下载镜像源（PLAYWRIGHT_DOWNLOAD_HOST），留空则使用官方源
    download_mirror: str = Field(
        default=DEFAULT_DOWNLOAD_MIRROR,
        description='浏览器内核下载镜像源（PLAYWRIGHT_DOWNLOAD_HOST），默认使用国内 npmmirror 镜像，留空则使用官方源',
    )
