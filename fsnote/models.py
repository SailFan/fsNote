from __future__ import annotations
from enum import Enum
from PyQt6.QtWidgets import QPlainTextEdit


class SyntaxType(Enum):
    NONE = "Normal"
    PYTHON = "Python"
    JAVASCRIPT = "JavaScript"
    TYPESCRIPT = "TypeScript"
    HTML = "HTML"
    CSS = "CSS"
    CPP = "C++"
    JAVA = "Java"
    SWIFT = "Swift"
    SQL = "SQL"
    MARKDOWN = "Markdown"
    JSON = "JSON"
    XML = "XML"
    BASH = "Bash"
    RUBY = "Ruby"
    PHP = "PHP"
    GO = "Go"
    RUST = "Rust"


class LineEndingType(Enum):
    LF = "LF (Unix)"
    CRLF = "CRLF (Windows)"
    CR = "CR (Mac)"


class Document:
    def __init__(self, file_name: str = "未命名", text: str = "", file_path: str = ""):
        self.file_name = file_name
        self.text = text
        self.file_path = file_path
        self.modified = False
        self.syntax_type = SyntaxType.NONE
        self.line_ending = LineEndingType.LF
        self.encoding = "UTF-8"
        self.editor: QPlainTextEdit | None = None
        self.line_area: "LineNumberArea" | None = None
        self.highlighter: object | None = None

    def detect_syntax(self, ext: str):
        mapping = {
            ".py": SyntaxType.PYTHON,
            ".js": SyntaxType.JAVASCRIPT,
            ".jsx": SyntaxType.JAVASCRIPT,
            ".ts": SyntaxType.TYPESCRIPT,
            ".tsx": SyntaxType.TYPESCRIPT,
            ".html": SyntaxType.HTML,
            ".htm": SyntaxType.HTML,
            ".css": SyntaxType.CSS,
            ".scss": SyntaxType.CSS,
            ".less": SyntaxType.CSS,
            ".c": SyntaxType.CPP,
            ".cpp": SyntaxType.CPP,
            ".cc": SyntaxType.CPP,
            ".cxx": SyntaxType.CPP,
            ".h": SyntaxType.CPP,
            ".hpp": SyntaxType.CPP,
            ".java": SyntaxType.JAVA,
            ".swift": SyntaxType.SWIFT,
            ".sql": SyntaxType.SQL,
            ".md": SyntaxType.MARKDOWN,
            ".markdown": SyntaxType.MARKDOWN,
            ".json": SyntaxType.JSON,
            ".xml": SyntaxType.XML,
            ".svg": SyntaxType.XML,
            ".sh": SyntaxType.BASH,
            ".bash": SyntaxType.BASH,
            ".zsh": SyntaxType.BASH,
            ".rb": SyntaxType.RUBY,
            ".php": SyntaxType.PHP,
            ".go": SyntaxType.GO,
            ".rs": SyntaxType.RUST,
        }
        self.syntax_type = mapping.get(ext, SyntaxType.NONE)
