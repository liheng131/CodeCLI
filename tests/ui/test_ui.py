from __future__ import annotations

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.spinner import Spinner

from codecli.ui.console import console
from codecli.ui.renderer import Renderer
from codecli.ui.streaming import StreamingDisplay

def test_global_console():
    """测试全局 console 实例的一致性。"""
    assert isinstance(console, Console)
    
    # 二次导入验证单例
    from codecli.ui.console import console as console2
    assert console is console2

def test_renderer_markdown():
    """测试 Renderer Markdown 渲染使用正确的主题。"""
    md_text = "```python\nprint('hello')\n```"
    renderable = Renderer.render_markdown(md_text)
    
    assert isinstance(renderable, Markdown)
    # 验证内置的高亮主题
    assert renderable.code_theme == "monokai"

def test_streaming_display_append():
    """测试 StreamingDisplay 基础文本追加。"""
    display = StreamingDisplay()
    
    display.append_text("Hello ")
    display.append_text("World")
    
    # 此时应只有 Markdown 渲染对象
    renderable = display._get_renderable()
    assert isinstance(renderable, Group)
    assert len(renderable.renderables) == 1
    assert isinstance(renderable.renderables[0], Markdown)
    # 由于 Rich 内部机制，不容易直接断言渲染出完整字符串内容，但可验证其不含 Spinner

def test_streaming_display_status():
    """测试 StreamingDisplay 添加/移除状态信息。"""
    display = StreamingDisplay()
    
    display.append_text("Task start.")
    display.update_status("Processing...")
    
    renderable = display._get_renderable()
    assert isinstance(renderable, Group)
    assert len(renderable.renderables) == 2
    assert isinstance(renderable.renderables[0], Markdown)
    assert isinstance(renderable.renderables[1], Spinner)
    assert str(renderable.renderables[1].text) == "Processing..."
    
    display.update_status(None)
    renderable2 = display._get_renderable()
    assert len(renderable2.renderables) == 1
    assert isinstance(renderable2.renderables[0], Markdown)

def test_streaming_display_run_context(mocker):
    """测试 StreamingDisplay 上下文管理器行为。"""
    display = StreamingDisplay()
    # 避免启动真实的 Live 导致阻塞和刷屏
    mocker.patch("codecli.ui.streaming.Live.start")
    mocker.patch("codecli.ui.streaming.Live.stop")
    
    with display.run() as disp:
        assert disp is display
        assert disp._live is not None
        
    # 退出上下文后应清空
    assert display._live is None
    assert display.text_content == ""
    assert display.status_message is None
