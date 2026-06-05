from PyQt6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont
from PyQt6.QtCore import QRegularExpression
from models import SyntaxType


class SyntaxHighlighter(QSyntaxHighlighter):
    def __init__(self, parent, syntax_type: SyntaxType):
        super().__init__(parent)
        self._rules: list[tuple[QRegularExpression, QTextCharFormat]] = []
        self._set_rules(syntax_type)

    def _set_rules(self, syntax_type: SyntaxType):
        rules = SYNTAX_RULES.get(syntax_type, [])
        for pattern, fmt in rules:
            self._rules.append((QRegularExpression(pattern), fmt))

    def highlightBlock(self, text: str):
        for pattern, fmt in self._rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                match = it.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)

        self._highlight_comments(text)
        self._highlight_strings(text)

    def _highlight_comments(self, text: str):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#6a9955"))
        fmt.setFontItalic(True)

        single_line = QRegularExpression(r"//[^\n]*|#[^\n]*")
        it = single_line.globalMatch(text)
        while it.hasNext():
            match = it.next()
            self.setFormat(match.capturedStart(), match.capturedLength(), fmt)

        multi_start = QRegularExpression(r"/\*")
        multi_end = QRegularExpression(r"\*/")
        self._highlight_multiline(text, multi_start, multi_end, fmt)

    def _highlight_strings(self, text: str):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#ce9178"))

        patterns = [
            r'"[^"\\]*(?:\\.[^"\\]*)*"',
            r"'[^'\\]*(?:\\.[^'\\]*)*'",
            r'`[^`\\]*(?:\\.[^`\\]*)*`',
            r'"""[^"]*(?:"""|$)',
            r"'''[^']*(?:'''|$)",
        ]
        for pat in patterns:
            re = QRegularExpression(pat)
            it = re.globalMatch(text)
            while it.hasNext():
                match = it.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)

    def _highlight_multiline(self, text: str, start_re: QRegularExpression,
                             end_re: QRegularExpression, fmt: QTextCharFormat):
        self.setCurrentBlockState(0)

        start_index = 0
        if self.previousBlockState() != 1:
            match = start_re.match(text, start_index)
            start_index = match.capturedStart() if match.hasMatch() else -1

        while start_index >= 0:
            match = end_re.match(text, start_index + 2)
            end_index = match.capturedStart() if match.hasMatch() else -1

            if end_index == -1:
                self.setCurrentBlockState(1)
                self.setFormat(start_index, len(text) - start_index, fmt)
                break
            else:
                length = end_index - start_index + match.capturedLength()
                self.setFormat(start_index, length, fmt)
                match = start_re.match(text, start_index + length)
                start_index = match.capturedStart() if match.hasMatch() else -1


def _keyword_fmt(color: str = "#569cd6"):
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    fmt.setFontWeight(QFont.Weight.Bold)
    return fmt


def _type_fmt(color: str = "#4ec9b0"):
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    return fmt


def _number_fmt():
    fmt = QTextCharFormat()
    fmt.setForeground(QColor("#b5cea8"))
    return fmt


def _string_fmt():
    fmt = QTextCharFormat()
    fmt.setForeground(QColor("#ce9178"))
    return fmt


def _comment_fmt():
    fmt = QTextCharFormat()
    fmt.setForeground(QColor("#6a9955"))
    fmt.setFontItalic(True)
    return fmt


def _decorator_fmt():
    fmt = QTextCharFormat()
    fmt.setForeground(QColor("#d7ba7d"))
    return fmt


PYTHON_KEYWORDS = (
    "False|None|True|and|as|assert|async|await|break|class|"
    "continue|def|del|elif|else|except|finally|for|from|global|"
    "if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|"
    "try|while|with|yield|print|self|super|type|__init__|__str__|__repr__"
)

JAVASCRIPT_KEYWORDS = (
    "async|await|break|case|catch|class|const|continue|debugger|default|"
    "delete|do|else|export|extends|finally|for|function|if|import|"
    "in|instanceof|let|new|of|return|static|super|switch|this|"
    "throw|try|typeof|var|void|while|with|yield|true|false|null|undefined"
)

CPP_KEYWORDS = (
    "alignas|alignof|auto|bool|break|case|catch|char|class|const|"
    "constexpr|continue|decltype|default|delete|do|double|else|enum|"
    "explicit|export|extern|false|float|for|friend|goto|if|inline|"
    "int|long|mutable|namespace|new|noexcept|nullptr|operator|override|"
    "private|protected|public|register|return|short|signed|sizeof|static|"
    "struct|switch|template|this|throw|true|try|typedef|typeid|typename|"
    "union|unsigned|using|virtual|void|volatile|while|include|define|ifdef|endif"
)

JAVA_KEYWORDS = (
    "abstract|assert|boolean|break|byte|case|catch|char|class|"
    "const|continue|default|do|double|else|enum|extends|false|final|"
    "finally|float|for|goto|if|implements|import|instanceof|int|"
    "interface|long|native|new|null|package|private|protected|public|"
    "return|short|static|strictfp|super|switch|synchronized|this|"
    "throw|throws|transient|true|try|void|volatile|while|String|System"
)

SWIFT_KEYWORDS = (
    "actor|associatedtype|async|await|break|case|catch|class|continue|"
    "default|defer|deinit|do|else|enum|extension|fallthrough|false|"
    "fileprivate|for|func|guard|if|import|in|init|inout|internal|"
    "isolated|let|nonisolated|nil|open|operator|private|protocol|"
    "public|repeat|rethrows|return|self|static|struct|subscript|super|"
    "switch|throw|throws|true|try|typealias|var|where|while|Any|String|Int|Bool"
)

SQL_KEYWORDS = (
    "SELECT|FROM|WHERE|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|"
    "TABLE|DROP|ALTER|ADD|COLUMN|INDEX|VIEW|JOIN|LEFT|RIGHT|INNER|"
    "OUTER|FULL|CROSS|ON|AND|OR|NOT|IN|IS|NULL|LIKE|BETWEEN|EXISTS|"
    "ORDER|BY|GROUP|BY|HAVING|LIMIT|OFFSET|AS|DISTINCT|COUNT|SUM|"
    "AVG|MAX|MIN|UNION|ALL|PRIMARY|KEY|FOREIGN|REFERENCES|CASCADE|"
    "INTEGER|VARCHAR|TEXT|BOOLEAN|DATE|FLOAT|DOUBLE|DECIMAL|NUMBER|BIGINT"
)


def _make_rule(pattern: str, fmt: QTextCharFormat) -> tuple[str, QTextCharFormat]:
    return (pattern, fmt)


SYNTAX_RULES = {
    SyntaxType.PYTHON: [
        _make_rule(r"\b(" + PYTHON_KEYWORDS + r")\b", _keyword_fmt()),
        _make_rule(r"\b[0-9]+\b", _number_fmt()),
        _make_rule(r"@\w+", _decorator_fmt()),
    ],
    SyntaxType.JAVASCRIPT: [
        _make_rule(r"\b(" + JAVASCRIPT_KEYWORDS + r")\b", _keyword_fmt()),
        _make_rule(r"\b[0-9]+\b", _number_fmt()),
        _make_rule(r"\b(const|let|var)\s+\w+", _keyword_fmt()),
    ],
    SyntaxType.TYPESCRIPT: [
        _make_rule(r"\b(" + JAVASCRIPT_KEYWORDS + r"|interface|type|enum|as|any|never|unknown)\b", _keyword_fmt()),
        _make_rule(r"\b[0-9]+\b", _number_fmt()),
    ],
    SyntaxType.HTML: [
        _make_rule(r"</?[\w\-]+", _keyword_fmt("#569cd6")),
        _make_rule(r"</?[\w\-]+[^>]*>", _keyword_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
        _make_rule(r"'[^']*'", _string_fmt()),
    ],
    SyntaxType.CSS: [
        _make_rule(r"[\w\-]+(?=\s*\{)", _type_fmt("#d7ba7d")),
        _make_rule(r"#[0-9a-fA-F]{3,8}\b", _number_fmt()),
        _make_rule(r"\b[0-9]+(\.[0-9]+)?(px|em|rem|%|vh|vw|pt|cm|mm)?\b", _number_fmt()),
        _make_rule(r"(color|background|margin|padding|border|font|display|position|width|height|top|left|right|bottom|flex|grid|align|justify|overflow|opacity|transform|transition|animation|z-index|box-shadow)", _keyword_fmt()),
    ],
    SyntaxType.CPP: [
        _make_rule(r"\b(" + CPP_KEYWORDS + r")\b", _keyword_fmt()),
        _make_rule(r"\b[0-9]+[uUlLfF]?\b", _number_fmt()),
        _make_rule(r"#\w+", _keyword_fmt("#d7ba7d")),
    ],
    SyntaxType.JAVA: [
        _make_rule(r"\b(" + JAVA_KEYWORDS + r")\b", _keyword_fmt()),
        _make_rule(r"\b[0-9]+[lLfFdD]?\b", _number_fmt()),
        _make_rule(r"@\w+", _decorator_fmt()),
    ],
    SyntaxType.SWIFT: [
        _make_rule(r"\b(" + SWIFT_KEYWORDS + r")\b", _keyword_fmt()),
        _make_rule(r"\b[0-9]+\b", _number_fmt()),
    ],
    SyntaxType.SQL: [
        _make_rule(r"\b(" + SQL_KEYWORDS + r")\b", _keyword_fmt("#569cd6")),
        _make_rule(r"'[^']*'", _string_fmt()),
        _make_rule(r"\b[0-9]+\b", _number_fmt()),
    ],
    SyntaxType.MARKDOWN: [
        _make_rule(r"#{1,6}\s.*", _keyword_fmt("#569cd6")),
        _make_rule(r"\*\*[^*]+\*\*", _keyword_fmt("#ce9178")),
        _make_rule(r"\*[^*]+\*", _keyword_fmt("#ce9178")),
        _make_rule(r"`[^`]+`", _type_fmt("#6a9955")),
        _make_rule(r"\[.*?\]\(.*?\)", _string_fmt()),
    ],
    SyntaxType.JSON: [
        _make_rule(r'"[^"]*"\s*:', _keyword_fmt("#9cdcfe")),
        _make_rule(r'"[^"]*"', _string_fmt()),
        _make_rule(r"\btrue\b|\bfalse\b|\bnull\b", _keyword_fmt("#569cd6")),
        _make_rule(r"\b[0-9]+(\.[0-9]+)?\b", _number_fmt()),
    ],
    SyntaxType.XML: [
        _make_rule(r"</?[\w\-]+", _keyword_fmt("#569cd6")),
        _make_rule(r"</?[\w\-]+[^>]*>", _keyword_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
        _make_rule(r"<!--[\s\S]*?-->", _comment_fmt()),
    ],
    SyntaxType.BASH: [
        _make_rule(r"\b(if|then|else|elif|fi|for|while|do|done|case|esac|in|function|return|exit|export|local|source|echo|read|cd|ls|rm|mv|cp|mkdir|touch|cat|grep|sed|awk|chmod|chown|sudo|apt|yum|brew|git|docker|systemctl|service|systemd)\b", _keyword_fmt()),
        _make_rule(r"#[^\n]*", _comment_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
    ],
    SyntaxType.RUBY: [
        _make_rule(r"\b(def|class|module|if|elsif|else|then|end|for|while|until|do|each|map|select|reject|return|yield|require|include|extend|raise|rescue|ensure|begin|case|when|self|nil|true|false|and|or|not|new|puts|gets)\b", _keyword_fmt()),
        _make_rule(r"#[^\n]*", _comment_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
    ],
    SyntaxType.PHP: [
        _make_rule(r"\b(echo|print|if|else|elseif|for|foreach|while|do|switch|case|break|continue|return|function|class|interface|trait|namespace|use|require|include|new|this|self|parent|public|private|protected|static|const|var|true|false|null|__construct|__destruct|__get|__set|__call)\b", _keyword_fmt()),
        _make_rule(r"//[^\n]*|#[^\n]*", _comment_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
    ],
    SyntaxType.GO: [
        _make_rule(r"\b(break|case|chan|const|continue|default|defer|else|fallthrough|for|func|go|goto|if|import|interface|map|package|range|return|select|struct|switch|type|var|true|false|nil|int|string|bool|float64|float32|byte|rune|error|uint|uint8|uint16|uint32|uint64|int8|int16|int32|int64|float32|float64|complex64|complex128|map|slice)\b", _keyword_fmt()),
        _make_rule(r"//[^\n]*", _comment_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
        _make_rule(r"`[^`]*`", _string_fmt()),
    ],
    SyntaxType.RUST: [
        _make_rule(r"\b(fn|let|mut|const|static|if|else|for|while|loop|match|return|break|continue|struct|enum|trait|impl|pub|use|mod|crate|self|super|where|as|in|ref|move|async|await|dyn|type|macro_rules|unsafe|extern|true|false|Some|None|Ok|Err|println|format|vec|String|i32|u32|i64|u64|f32|f64|bool|char|usize|isize|Box|Vec|HashMap|Option|Result|String)\b", _keyword_fmt()),
        _make_rule(r"//[^\n]*", _comment_fmt()),
        _make_rule(r'"[^"]*"', _string_fmt()),
        _make_rule(r"\b[0-9]+\b", _number_fmt()),
    ],
    SyntaxType.NONE: [],
}
