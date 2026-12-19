"""
Playwright 渲染引擎扩展。

将 HTML+CSS 渲染为 PNG 字节，基于 Playwright 驱动真实浏览器内核
（Chromium / Firefox / WebKit），支持现代 CSS 特性与复杂布局。
依赖 `playwright` 库，经 `Extension.toml` 的 `[dependencies].python` 声明，
由框架自动同步到 `pyproject.toml` 的 `extensions` 可选组。

首次使用需在配置中选择浏览器内核（推荐 chromium），选择后会后台自动安装，
不阻塞启动；浏览器下载默认使用国内镜像源，失败时自动回退官方源。
"""

import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from playwright.async_api import async_playwright

from Core.Extension import BaseRenderer, Extension, FileAsset
from Core.Logging import logger

from .Config import BROWSER_TYPES, PlaywrightConfig

# 唯一扩展实例，能力经实例装饰器登记；元数据以 Extension.toml 为准
extension = Extension(config_model=PlaywrightConfig)

# 注入到渲染文档的 CSS 重置：清除浏览器默认 body 外边距（默认 8px），避免截图四周留白
_RESET_CSS = 'html,body{margin:0;padding:0;}'
# 自适应高度时的初始视口高度：设小值使 full_page 直接按内容高度截取（内容低于此值时以该值兜底）
_ADAPTIVE_MIN_VIEWPORT_HEIGHT = 10


@extension.register_renderer
class PlaywrightRenderer(BaseRenderer):
    """使用 Playwright 驱动浏览器渲染 HTML+CSS 为 PNG 字节。"""

    name = 'playwright'

    def __init__(self) -> None:
        self._playwright: Any = None
        self._browser: Any = None
        self._base_dir: Path | None = None
        self._base_file: Path | None = None
        self._ready = False
        self._install_task: asyncio.Task[None] | None = None
        self._setup_error = ''

    def deal_file_asset(self, asset: FileAsset) -> str:
        """浏览器需带 file:// 前缀才能加载本地文件。"""
        return asset.path.as_uri()

    async def setup(self) -> None:
        """启动浏览器实例，供后续渲染复用；内核未安装时后台安装，不阻塞启动。"""
        if self._ready or (self._install_task is not None and not self._install_task.done()):
            return
        config = extension.config.value
        if not config.browser_type:
            raise RuntimeError('尚未选择浏览器内核，请在扩展配置中选择（推荐 chromium）！')
        if config.browser_type not in BROWSER_TYPES:
            raise RuntimeError(f'不支持的浏览器内核：{config.browser_type}，可选值：{" / ".join(BROWSER_TYPES)}！')
        self._setup_error = ''
        if self._playwright is None:
            self._playwright = await async_playwright().start()
        try:
            await self._launch_browser(config.browser_type)
        except Exception:
            # 浏览器内核未安装：改为后台任务安装，安装完成后自动启动浏览器
            logger.info(f'浏览器内核 {config.browser_type} 未安装，正在后台自动安装，不阻塞启动...')
            self._install_task = asyncio.create_task(
                self._background_install(config.browser_type, config.download_mirror)
            )
            return
        self._prepare_base_page()
        self._ready = True

    async def _launch_browser(self, browser_type: str) -> None:
        """按指定内核启动无头浏览器实例。"""
        browser_launcher = getattr(self._playwright, browser_type)
        self._browser = await browser_launcher.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage'],
        )

    def _prepare_base_page(self) -> None:
        """创建一次性静态空页面：仅用于让页面源变为 file://，使 file:// 子资源（图片/字体）可加载。"""
        self._base_dir = Path(tempfile.mkdtemp(prefix='unibot_render_'))
        self._base_file = self._base_dir / 'base.html'
        self._base_file.write_text('<html><head></head><body></body></html>', encoding='Utf-8')

    async def _background_install(self, browser_type: str, mirror: str) -> None:
        """后台安装浏览器内核并启动浏览器，失败仅记录日志，不阻塞启动。"""
        try:
            await self._install_browser(browser_type, mirror)
            await self._launch_browser(browser_type)
            self._prepare_base_page()
            self._ready = True
            logger.success(f'浏览器内核 {browser_type} 后台安装完成，Playwright 渲染引擎已就绪！')
        except asyncio.CancelledError:
            raise
        except Exception as error:
            self._setup_error = str(error)
            logger.error(f'浏览器内核 {browser_type} 后台安装失败：{error}')

    @staticmethod
    async def _run_install(browser_type: str, environment: dict[str, str]) -> bool:
        """执行一次 playwright install，返回是否成功。"""
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            '-m',
            'playwright',
            'install',
            browser_type,
            env=environment,
        )
        try:
            await process.communicate()
        except asyncio.CancelledError:
            process.kill()
            await process.wait()
            raise
        return process.returncode == 0

    @classmethod
    async def _install_browser(cls, browser_type: str, mirror: str = '') -> None:
        """自动安装指定浏览器内核（playwright install <browser>），优先使用镜像源。"""
        environment = os.environ.copy()
        mirror = mirror.strip().rstrip('/')
        # 用户显式设置了环境变量时优先尊重，避免配置默认值覆盖自定义下载源
        if mirror and not environment.get('PLAYWRIGHT_DOWNLOAD_HOST'):
            environment['PLAYWRIGHT_DOWNLOAD_HOST'] = mirror
        if await cls._run_install(browser_type, environment):
            return
        used_mirror = environment.get('PLAYWRIGHT_DOWNLOAD_HOST')
        if used_mirror:
            logger.warning(f'使用镜像源 {used_mirror} 安装浏览器内核 {browser_type} 失败，回退官方源重试！')
            environment = os.environ.copy()
            environment.pop('PLAYWRIGHT_DOWNLOAD_HOST', None)
            if await cls._run_install(browser_type, environment):
                return
        raise RuntimeError(f'自动安装浏览器内核 {browser_type} 失败，请手动执行 playwright install {browser_type}！')

    async def render(self, html: str, css: str, size: tuple[int, int] | None = None) -> bytes:
        """
        渲染为 PNG 字节。

            size: (宽度, 高度)；宽度决定布局视口宽度，高度大于 0 表示固定画布高度，
            为 0 或 None 表示按内容自适应截取；未提供时回退到配置视口。
        """
        return await self._render(html, css, size)

    async def _render(self, html: str, css: str, size: tuple[int, int] | None) -> bytes:
        """渲染为 PNG 字节（先导航到一次性 base.html 建立 file:// 源，再 set_content 注入内容）。"""
        if not self._ready:
            if self._install_task is not None and not self._install_task.done():
                raise RuntimeError('浏览器内核正在后台安装中，请稍后再试！')
            # 上次安装失败或尚未初始化：重新触发（未安装时自动转为后台安装）
            await self.setup()
            if not self._ready:
                if self._install_task is not None and not self._install_task.done():
                    raise RuntimeError('浏览器内核正在后台安装中，请稍后再试！')
                raise RuntimeError(f'Playwright 渲染引擎尚未初始化：{self._setup_error or "请先调用 setup()！"}')
        assert self._base_file is not None
        config = extension.config.value
        # 布局尺寸：优先使用模板设计尺寸，缺省回退到配置视口
        design_width, design_height = size if size is not None else (config.viewport_width, config.viewport_height)
        viewport_width = design_width or config.viewport_width
        # 高度 >0 用设计高度（固定画布）；==0 自适应：用小的初始视口，full_page 直接按内容高度截取
        viewport_height = _ADAPTIVE_MIN_VIEWPORT_HEIGHT if design_height <= 0 else design_height
        page = await self._browser.new_page(
            viewport={'width': viewport_width, 'height': viewport_height},
            device_scale_factor=config.device_scale_factor,
        )
        try:
            # 清除浏览器默认 body 外边距，并显式声明 UTF-8 编码（中文内容经 set_content 时避免乱码）
            document = (
                '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
                f'<style>{_RESET_CSS}{css}</style></head>'
                f'<body>{html}</body></html>'
            )
            # set_content 产生的页面源不是 file://，Chromium 会阻止 file:// 子资源（图片/字体）加载；
            # 因此先导航到一次性 base.html（file:// 源），再用 set_content 注入内容，本地资源即可正常加载。
            await page.goto(self._base_file.as_uri(), wait_until='domcontentloaded')
            await page.set_content(document, wait_until='networkidle')
            await page.wait_for_timeout(config.wait_ms)
            return await page.screenshot(type='png', full_page=True)
        finally:
            await page.close()

    async def shutdown(self) -> None:
        """关闭浏览器并释放 Playwright 资源。"""
        if self._install_task is not None:
            self._install_task.cancel()
            try:
                await self._install_task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
            self._install_task = None
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._base_dir is not None:
            shutil.rmtree(self._base_dir, ignore_errors=True)
            self._base_dir = None
            self._base_file = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None
        self._ready = False
    