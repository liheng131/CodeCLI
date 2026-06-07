from __future__ import annotations

from rich.markdown import Markdown
from rich.syntax import Syntax
from rich.table import Table

class Renderer:
    """提供统一的格式化输出对象封装。"""
    
    @staticmethod
    def render_markdown(text: str) -> Markdown:
        """渲染 Markdown 文本，默认代码高亮主题为 monokai。
        
        Args:
            text: Markdown 格式的原始字符串。
            
        Returns:
            Rich Markdown 渲染对象。
        """
        return Markdown(text, code_theme="monokai")
        
    @staticmethod
    def render_syntax(code: str, lexer_name: str) -> Syntax:
        """独立渲染代码片段。
        
        Args:
            code: 代码字符串。
            lexer_name: 语法高亮名称（如 'python'）。
            
        Returns:
            Rich Syntax 渲染对象。
        """
        return Syntax(code, lexer_name, theme="monokai", line_numbers=True)
        
    @staticmethod
    def render_table(title: str, columns: list[str], rows: list[list[str]]) -> Table:
        """渲染简单的表格。
        
        Args:
            title: 表格标题。
            columns: 列名列表。
            rows: 数据行列表。
            
        Returns:
            Rich Table 渲染对象。
        """
        table = Table(title=title)
        for col in columns:
            table.add_column(col)
        for row in rows:
            table.add_row(*row)
        return table
