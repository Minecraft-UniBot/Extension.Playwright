"""
Playwright 渲染引擎扩展。

将 HTML+CSS 渲染为 PNG 字节，基于 Playwright 驱动真实浏览器内核
（Chromium / Firefox / WebKit），支持现代 CSS 特性与复杂布局。
依赖 `playwright` 库，经 `Extension.toml` 的 `[dependencies].python` 声明，
由框架自动同步到 `pyproject.toml` 的 `extensions` 可选组。

首次使用需在配置中选择浏览器内核（推荐 chromium），选择后会自动安装。
"""

import asyncio
import sys
from typing import Any

from playwright.async_api import async_playwright

from Scripts.Extensions import BaseRenderer, Extension

from .Config import BROWSER_TYPES, PlaywrightConfig

# 唯一扩展实例，能力经实例装饰器登记；元数据以 Extension.toml 为准
extension = Extension(config_model=PlaywrightConfig)


@extension.register_renderer
class PlaywrightRenderer(BaseRenderer):
    """使用 Playwright 驱动浏览器渲染 HTML+CSS 为 PNG 字节。"""

    name = 'playwright'

    def __init__(self) -> None:
        self._playwright: Any = None
        self._browser: Any = None
        self._ready = False

    async def setup(self) -> None:
        """启动浏览器实例，供后续渲染复用。"""
        config = extension.config.value
        if not config.browser_type:
            raise RuntimeError('尚未选择浏览器内核，请在扩展配置中选择（推荐 chromium）！')
        if config.browser_type not in BROWSER_TYPES:
            raise RuntimeError(f'不支持的浏览器内核：{config.browser_type}，可选值：{" / ".join(BROWSER_TYPES)}！')
        self._playwright = await async_playwright().start()
        browser_type = getattr(self._playwright, config.browser_type)
        try:
            self._browser = await browser_type.launch(
                headless=True,
                args=['--no-sandbox', '--disable-dev-shm-usage'],
            )
        except Exception:
            # 浏览器内核未安装：自动安装后重试
            await self._install_browser(config.browser_type)
            self._browser = await browser_type.launch(
                headless=True,
                args=['--no-sandbox', '--disable-dev-shm-usage'],
            )
        self._ready = True

    @staticmethod
    async def _install_browser(browser_type: str) -> None:
        """自动安装指定浏览器内核（playwright install <browser>）。"""
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            '-m',
            'playwright',
            'install',
            browser_type,
        )
        await process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f'自动安装浏览器内核 {browser_type} 失败，请手动执行 playwright install {browser_type}！')

    async def render(self, html: str, css: str) -> bytes:
        """渲染为 PNG 字节（在独立页面中加载 HTML+CSS 后截图）。"""
        if not self._ready:
            raise RuntimeError('Playwright 渲染引擎尚未初始化，请先调用 setup()！')
        config = extension.config.value
        # 视口高度为 0 表示自适应：full_page 自动截取内容完整高度
        viewport_height = config.viewport_height or 800
        page = await self._browser.new_page(
            viewport={'width': config.viewport_width, 'height': viewport_height},
            device_scale_factor=config.device_scale_factor,
        )
        try:
            await page.set_content(
                f'<!DOCTYPE html><html><head><style>{css}</style></head>'
                f'<body>{html}</body></html>',
                wait_until='networkidle',
            )
            await page.wait_for_timeout(config.wait_ms)
            return await page.screenshot(type='png', full_page=True)
        finally:
            await page.close()

    async def shutdown(self) -> None:
        """关闭浏览器并释放 Playwright 资源。"""
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None
        self._ready = False