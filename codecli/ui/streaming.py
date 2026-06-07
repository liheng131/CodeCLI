from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from rich.live import Live
from rich.spinner import Spinner
from rich.console import Group, RenderableType

from codecli.ui.console import console
from codecli.ui.renderer import Renderer

class StreamingDisplay:
    """处理大模型流式输出与工具调用状态的实时显示器。"""
    
    def __init__(self) -> None:
        """初始化 StreamingDisplay。"""
        self.text_content: str = ""
        self.status_message: str | None = None
        self._live: Live | None = None

    def append_text(self, text: str) -> None:
        """追加流式文本并触发渲染刷新。
        
        Args:
            text: 新到达的文本片段。
        """
        self.text_content += text
        self._refresh()

    def update_status(self, status: str | None) -> None:
        """更新当前工具运行状态。
        
        Args:
            status: 工具状态提示文字。传入 None 时表示清除状态（恢复纯文本显示）。
        """
        self.status_message = status
        self._refresh()

    def _get_renderable(self) -> RenderableType:
        """内部方法：组装当前要渲染的对象（文本 Markdown + 尾部的 Spinner）。
        
        Returns:
            组装好的 Rich RenderableType。
        """
        renderables: list[RenderableType] = []
        if self.text_content:
            renderables.append(Renderer.render_markdown(self.text_content))
            
        if self.status_message:
            # 使用 Spinner 搭配状态信息
            renderables.append(Spinner("dots", text=self.status_message))
            
        return Group(*renderables)

    def _refresh(self) -> None:
        """刷新 Live 视图。"""
        if self._live and self._live.is_started:
            self._live.update(self._get_renderable())

    @contextmanager
    def run(self) -> Generator[StreamingDisplay, None, None]:
        """作为上下文管理器使用，启动 Rich.Live 实时刷新渲染。"""
        self._live = Live(self._get_renderable(), console=console, refresh_per_second=10)
        try:
            with self._live:
                yield self
        finally:
            self._live = None
            self.text_content = ""
            self.status_message = None
