import sys
import os
import re
import json
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QTextEdit, QVBoxLayout,
    QHBoxLayout, QWidget, QPushButton, QLineEdit, QLabel, QMenu,
    QMenuBar, QFileDialog, QMessageBox, QStatusBar, QInputDialog,
    QScrollArea, QFrame, QSplitter, QToolBar, QCheckBox, QDialog,
    QDialogButtonBox, QComboBox, QPlainTextEdit
)
from PyQt6.QtCore import Qt, QRect, QSize, pyqtSignal, QTimer
from PyQt6.QtGui import (
    QFont, QFontMetricsF, QAction, QKeySequence, QSyntaxHighlighter, QTextCharFormat,
    QColor, QPainter, QTextCursor, QTextFormat, QBrush, QIcon, QTextDocument,
    QPalette, QShortcut
)


from models import Document, SyntaxType, LineEndingType
from syntax import SyntaxHighlighter as SyntaxHighlightEngine
from widgets import LineNumberArea, FindReplaceWidget, TabBar

VERSION = "1.0.0"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"fsNote v{VERSION}")
        self.resize(1100, 700)
        self.setMinimumSize(600, 400)

        self.documents: list[Document] = []
        self.current_doc: Document | None = None
        self.font_size = 13
        self.font_name = "Menlo" if sys.platform == "darwin" else ("Monospace" if sys.platform == "linux" else "Consolas")
        self.macro_actions: list[tuple[str, str, int, int]] = []
        self.is_recording = False
        self._theme_colors = {
            "bg": "#1e1e1e", "panel": "#252526", "fg": "#d4d4d4",
            "input_bg": "#3c3c3c", "border": "#555",
            "line_fg": "#858585", "accent": "#0e639c"
        }

        self._init_ui()
        self._init_menus()
        self._init_shortcuts()
        self._setup_theme()

        self.new_document()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tab_bar = TabBar()
        self.tab_bar.tab_selected.connect(self._switch_tab)
        self.tab_bar.tab_closed.connect(self._close_tab)
        self.tab_bar.new_tab_requested.connect(self.new_document)
        layout.addWidget(self.tab_bar)

        self.find_widget = FindReplaceWidget()
        self.find_widget.setVisible(False)
        self.find_widget.find_next.connect(self._find_next)
        self.find_widget.find_prev.connect(self._find_prev)
        self.find_widget.replace_one.connect(self._replace_one)
        self.find_widget.replace_all.connect(self._replace_all)
        self.find_widget.closed.connect(lambda: self.find_widget.setVisible(False))
        layout.addWidget(self.find_widget)

        self.editor_stack = QWidget()
        self.editor_layout = QVBoxLayout(self.editor_stack)
        self.editor_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.editor_stack, 1)

        self.status_bar = self.statusBar()
        self.status_cursor = QLabel("行: 1  列: 1")
        self.status_encoding = QLabel("UTF-8")
        self.status_line_ending = QLabel("LF (Unix)")
        self.status_chars = QLabel("0 字符")
        self.status_syntax = QLabel("Normal")

        self.status_bar.addWidget(self.status_cursor)
        self.status_bar.addPermanentWidget(self.status_chars)
        self.status_bar.addPermanentWidget(self.status_syntax)
        self.status_bar.addPermanentWidget(self.status_line_ending)
        self.status_bar.addPermanentWidget(self.status_encoding)

    def _init_menus(self):
        menubar = self.menuBar()

        pref_menu = menubar.addMenu("首选项(&P)")
        font_act = QAction("字体设置(&F)...", self)
        font_act.triggered.connect(self._show_font_settings)
        pref_menu.addAction(font_act)

        theme_act = QAction("主题设置(&T)...", self)
        theme_act.triggered.connect(self._show_theme_settings)
        pref_menu.addAction(theme_act)

        pref_menu.addSeparator()
        reset_act = QAction("恢复默认设置", self)
        reset_act.triggered.connect(self._reset_preferences)
        pref_menu.addAction(reset_act)

        file_menu = menubar.addMenu("文件(&F)")
        new_act = QAction("新建(&N)", self)
        new_act.setShortcut(QKeySequence("Ctrl+N"))
        new_act.triggered.connect(self.new_document)
        file_menu.addAction(new_act)

        open_act = QAction("打开(&O)...", self)
        open_act.setShortcut(QKeySequence("Ctrl+O"))
        open_act.triggered.connect(self.open_file)
        file_menu.addAction(open_act)

        file_menu.addSeparator()

        save_act = QAction("保存(&S)", self)
        save_act.setShortcut(QKeySequence("Ctrl+S"))
        save_act.triggered.connect(self.save_file)
        file_menu.addAction(save_act)

        save_as_act = QAction("另存为(&A)...", self)
        save_as_act.setShortcut(QKeySequence("Ctrl+Shift+S"))
        save_as_act.triggered.connect(self.save_file_as)
        file_menu.addAction(save_as_act)

        file_menu.addSeparator()
        close_other_act = QAction("关闭其他标签页", self)
        close_other_act.triggered.connect(self._close_other_tabs)
        file_menu.addAction(close_other_act)
        close_left_act = QAction("关闭左侧标签页", self)
        close_left_act.triggered.connect(self._close_left_tabs)
        file_menu.addAction(close_left_act)
        close_right_act = QAction("关闭右侧标签页", self)
        close_right_act.triggered.connect(self._close_right_tabs)
        file_menu.addAction(close_right_act)

        file_menu.addSeparator()
        exit_act = QAction("退出(&Q)", self)
        exit_act.setShortcut(QKeySequence("Ctrl+Q"))
        exit_act.triggered.connect(self.close)
        file_menu.addAction(exit_act)

        edit_menu = menubar.addMenu("编辑(&E)")
        find_act = QAction("查找(&F)...", self)
        find_act.setShortcut(QKeySequence("Ctrl+F"))
        find_act.triggered.connect(self._show_find)
        edit_menu.addAction(find_act)

        replace_act = QAction("替换(&H)...", self)
        replace_act.setShortcut(QKeySequence("Ctrl+H"))
        replace_act.triggered.connect(self._show_replace)
        edit_menu.addAction(replace_act)

        edit_menu.addSeparator()

        tool_menu = menubar.addMenu("工具(&T)")
        fmt_act = QAction("JSON 格式化", self)
        fmt_act.triggered.connect(self._json_format)
        tool_menu.addAction(fmt_act)

        mini_act = QAction("JSON 压缩", self)
        mini_act.triggered.connect(self._json_minify)
        tool_menu.addAction(mini_act)

        tool_menu.addSeparator()
        sort_act = QAction("排序行", self)
        sort_act.triggered.connect(self._sort_lines)
        tool_menu.addAction(sort_act)

        upper_act = QAction("转大写", self)
        upper_act.triggered.connect(self._to_upper)
        tool_menu.addAction(upper_act)

        lower_act = QAction("转小写", self)
        lower_act.triggered.connect(self._to_lower)
        tool_menu.addAction(lower_act)

        tool_menu.addSeparator()
        diff_act = QAction("文本对比(&D)...", self)
        diff_act.triggered.connect(self._show_diff)
        tool_menu.addAction(diff_act)

        tool_menu.addSeparator()
        regex_act = QAction("正则批量处理(&R)...", self)
        regex_act.setShortcut(QKeySequence("Ctrl+Shift+X"))
        regex_act.triggered.connect(self._show_regex_batch)
        tool_menu.addAction(regex_act)

        macro_menu = menubar.addMenu("宏(&M)")
        rec_act = QAction("开始录制(&R)", self)
        rec_act.setShortcut(QKeySequence("Ctrl+Shift+R"))
        rec_act.triggered.connect(self._start_macro)
        macro_menu.addAction(rec_act)

        stop_act = QAction("停止录制(&S)", self)
        stop_act.setShortcut(QKeySequence("Ctrl+Shift+S"))
        stop_act.triggered.connect(self._stop_macro)
        macro_menu.addAction(stop_act)

        play_act = QAction("播放宏(&P)", self)
        play_act.setShortcut(QKeySequence("Ctrl+Shift+P"))
        play_act.triggered.connect(self._play_macro)
        macro_menu.addAction(play_act)

        view_menu = menubar.addMenu("视图(&V)")
        zoom_in = QAction("放大", self)
        zoom_in.setShortcut(QKeySequence("Ctrl++"))
        zoom_in.triggered.connect(lambda: self._zoom(2))
        view_menu.addAction(zoom_in)

        zoom_out = QAction("缩小", self)
        zoom_out.setShortcut(QKeySequence("Ctrl+-"))
        zoom_out.triggered.connect(lambda: self._zoom(-2))
        view_menu.addAction(zoom_out)

        zoom_reset = QAction("重置缩放", self)
        zoom_reset.setShortcut(QKeySequence("Ctrl+0"))
        zoom_reset.triggered.connect(lambda: self._set_font_size(13))
        view_menu.addAction(zoom_reset)

        help_menu = menubar.addMenu("帮助(&H)")
        about_act = QAction("关于 fsNote(&A)", self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

        shortcut_act = QAction("快捷键(&K)", self)
        shortcut_act.triggered.connect(self._show_shortcuts)
        help_menu.addAction(shortcut_act)

    def _init_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+Tab"), self).activated.connect(self._next_tab)
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self).activated.connect(self._prev_tab)

    def _setup_theme(self):
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#1e1e1e"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#d4d4d4"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#252526"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#d4d4d4"))
        self.setPalette(palette)

    def _create_editor(self, doc: Document) -> QPlainTextEdit:
        editor = QPlainTextEdit()
        editor.setPlainText(doc.text)
        editor.setFont(QFont(self.font_name, self.font_size))
        editor.setTabStopDistance(QFontMetricsF(editor.font()).horizontalAdvance(" ") * 4)
        tc = self._theme_colors
        editor.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {tc["bg"]}; color: {tc["fg"]};
                selection-background-color: #264f78; border: none;
            }}
        """)
        editor.cursorPositionChanged.connect(lambda: self._update_cursor_pos(editor))
        editor.textChanged.connect(lambda: self._on_text_changed(doc, editor))

        line_area = LineNumberArea(editor)
        line_area.set_colors(tc["bg"], tc["panel"], tc["line_fg"])
        editor.setViewportMargins(line_area._width(), 0, 0, 0)
        editor.blockCountChanged.connect(line_area.update_width)
        editor.updateRequest.connect(line_area.update_slot)
        line_area.update_width()

        doc.editor = editor
        doc.line_area = line_area
        doc.highlighter = SyntaxHighlightEngine(editor.document(), doc.syntax_type)

        return editor

    def new_document(self):
        count = sum(1 for d in self.documents if d.file_name.startswith("未命名"))
        name = f"未命名 {count + 1}" if count > 0 else "未命名"
        doc = Document(name)
        self.documents.append(doc)
        self._add_editor_tab(doc)
        self._switch_tab(doc)

    def open_file(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "打开文件", "",
            "所有文件 (*);;文本文件 (*.txt);;源代码文件 (*.py *.js *.html *.css *.cpp *.c *.h *.java *.swift *.md *.sql *.json *.xml)"
        )
        for path in paths:
            self._open_single_file(path)

    def _open_single_file(self, path: str):
        for doc in self.documents:
            if doc.file_path == path:
                self._switch_tab(doc)
                return

        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
            name = os.path.basename(path)
            doc = Document(name, text, path)
            ext = os.path.splitext(path)[1].lower()
            doc.detect_syntax(ext)
            self.documents.append(doc)
            self._add_editor_tab(doc)
            self._switch_tab(doc)
        except Exception as e:
            QMessageBox.warning(self, "打开失败", str(e))

    def save_file(self):
        if not self.current_doc:
            return
        if self.current_doc.file_path and os.path.exists(self.current_doc.file_path):
            self._write_file(self.current_doc)
        else:
            self.save_file_as()

    def save_file_as(self):
        if not self.current_doc:
            return
        path, _ = QFileDialog.getSaveFileName(self, "另存为", self.current_doc.file_name, "所有文件 (*)")
        if path:
            self.current_doc.file_path = path
            self.current_doc.file_name = os.path.basename(path)
            self._write_file(self.current_doc)
            self.tab_bar.update_tab(self.current_doc)

    def _write_file(self, doc: Document):
        try:
            with open(doc.file_path, "w", encoding="utf-8") as f:
                f.write(doc.editor.toPlainText() if doc.editor else doc.text)
            doc.modified = False
            self._update_tab_indicator(doc)
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))

    def _add_editor_tab(self, doc: Document):
        editor = self._create_editor(doc)
        editor.setVisible(False)
        self.editor_layout.addWidget(editor)
        self.tab_bar.add_tab(doc)

    def _switch_tab(self, doc: Document):
        if self.current_doc and self.current_doc.editor:
            self.current_doc.editor.setVisible(False)
            self.current_doc.text = self.current_doc.editor.toPlainText()

        self.current_doc = doc
        self.tab_bar.select_tab(doc)

        if doc.editor:
            doc.editor.setVisible(True)
            doc.editor.setFocus()
            self._update_cursor_pos(doc.editor)
            self._update_status_bar(doc)

    def _close_tab(self, doc: Document):
        if doc.modified:
            ret = QMessageBox.question(
                self, "保存更改",
                f"是否保存对 \"{doc.file_name}\" 的更改？",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
            )
            if ret == QMessageBox.StandardButton.Save:
                self.save_file()
            elif ret == QMessageBox.StandardButton.Cancel:
                return

        idx = self.documents.index(doc)
        self.documents.remove(doc)
        self.tab_bar.remove_tab(doc)

        if doc.editor:
            self.editor_layout.removeWidget(doc.editor)
            doc.editor.deleteLater()

        if self.documents:
            new_idx = min(idx, len(self.documents) - 1)
            self._switch_tab(self.documents[new_idx])
        else:
            self.current_doc = None
            self.status_cursor.setText("行: 1  列: 1")
            self.status_chars.setText("0 字符")

    def _prompt_unsaved(self, docs: list) -> bool:
        unsaved = [d for d in docs if d.modified]
        if unsaved:
            names = "\n".join(f"  • {d.file_name}" for d in unsaved[:5])
            more = f"\n  ...还有 {len(unsaved) - 5} 个" if len(unsaved) > 5 else ""
            ret = QMessageBox.question(
                self, "未保存的更改",
                f"以下文件尚未保存:\n{names}{more}\n\n是否保存后再关闭？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
            )
            if ret == QMessageBox.StandardButton.Yes:
                for d in unsaved:
                    self.current_doc = d
                    self.save_file()
                return False
            elif ret == QMessageBox.StandardButton.Cancel:
                return True
        return False

    def _close_other_tabs(self):
        if not self.current_doc:
            return
        others = [d for d in self.documents if d != self.current_doc]
        if self._prompt_unsaved(others):
            return
        for d in list(others):
            idx = self.documents.index(d)
            self.documents.remove(d)
            self.tab_bar.remove_tab(d)
            if d.editor:
                self.editor_layout.removeWidget(d.editor)
                d.editor.deleteLater()
        self._switch_tab(self.current_doc)

    def _close_left_tabs(self):
        if not self.current_doc:
            return
        idx = self.documents.index(self.current_doc)
        left = self.documents[:idx]
        if self._prompt_unsaved(left):
            return
        for d in list(left):
            self.documents.remove(d)
            self.tab_bar.remove_tab(d)
            if d.editor:
                self.editor_layout.removeWidget(d.editor)
                d.editor.deleteLater()
        self._switch_tab(self.current_doc)

    def _close_right_tabs(self):
        if not self.current_doc:
            return
        idx = self.documents.index(self.current_doc)
        right = self.documents[idx + 1:]
        if self._prompt_unsaved(right):
            return
        for d in list(right):
            self.documents.remove(d)
            self.tab_bar.remove_tab(d)
            if d.editor:
                self.editor_layout.removeWidget(d.editor)
                d.editor.deleteLater()
        self._switch_tab(self.current_doc)

    def _on_text_changed(self, doc: Document, editor: QPlainTextEdit):
        if not doc.modified:
            doc.modified = True
            self._update_tab_indicator(doc)
        self.status_chars.setText(f"{len(editor.toPlainText())} 字符")

    def _update_cursor_pos(self, editor: QPlainTextEdit):
        cursor = editor.textCursor()
        line = cursor.blockNumber() + 1
        col = cursor.columnNumber() + 1
        self.status_cursor.setText(f"行: {line}  列: {col}")

    def _update_status_bar(self, doc: Document):
        self.status_encoding.setText("UTF-8")
        self.status_line_ending.setText(doc.line_ending.value)
        self.status_syntax.setText(doc.syntax_type.value)
        text = doc.editor.toPlainText() if doc.editor else doc.text
        self.status_chars.setText(f"{len(text)} 字符")

    def _update_tab_indicator(self, doc: Document):
        self.tab_bar.update_tab(doc)

    def _show_find(self):
        self.find_widget.mode = "find"
        self.find_widget.setVisible(True)
        self.find_widget.find_input.setFocus()
        if self.current_doc and self.current_doc.editor:
            cursor = self.current_doc.editor.textCursor()
            if cursor.hasSelection():
                self.find_widget.find_input.setText(cursor.selectedText())

    def _show_replace(self):
        self.find_widget.mode = "replace"
        self.find_widget.replace_input.setVisible(True)
        self.find_widget.replace_label.setVisible(True)
        self.find_widget.replace_btn.setVisible(True)
        self.find_widget.replace_all_btn.setVisible(True)
        self.find_widget.setVisible(True)
        self.find_widget.find_input.setFocus()
        if self.current_doc and self.current_doc.editor:
            cursor = self.current_doc.editor.textCursor()
            if cursor.hasSelection():
                self.find_widget.find_input.setText(cursor.selectedText())

    def _find_next(self, text: str):
        self._find_text(text, forward=True)

    def _find_prev(self, text: str):
        self._find_text(text, forward=False)

    def _find_text(self, text: str, forward: bool = True):
        if not self.current_doc or not self.current_doc.editor or not text:
            return
        editor = self.current_doc.editor
        cursor = editor.textCursor()
        doc = editor.document()

        flags = QTextDocument.FindFlag.FindCaseSensitively
        if not forward:
            flags |= QTextDocument.FindFlag.FindBackward

        found = doc.find(text, cursor, flags)
        if found.isNull():
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            found = doc.find(text, cursor, flags)
            if found.isNull():
                return

        editor.setTextCursor(found)

    def _replace_one(self, find_text: str, replace_text: str):
        if not self.current_doc or not self.current_doc.editor or not find_text:
            return
        editor = self.current_doc.editor
        cursor = editor.textCursor()
        if cursor.hasSelection() and cursor.selectedText() == find_text:
            cursor.insertText(replace_text)
        self._find_next(find_text)

    def _replace_all(self, find_text: str, replace_text: str):
        if not self.current_doc or not self.current_doc.editor or not find_text:
            return
        editor = self.current_doc.editor
        text = editor.toPlainText()
        count = text.count(find_text)
        editor.setPlainText(text.replace(find_text, replace_text))
        self.status_bar.showMessage(f"替换了 {count} 处", 3000)

    def _json_format(self):
        if not self.current_doc or not self.current_doc.editor:
            return
        editor = self.current_doc.editor
        text = editor.toPlainText()
        try:
            parsed = json.loads(text)
            formatted = json.dumps(parsed, indent=2, ensure_ascii=False)
            editor.setPlainText(formatted)
            self.status_bar.showMessage("✅ JSON 格式化完成", 3000)
        except json.JSONDecodeError as e:
            QMessageBox.warning(self, "JSON 格式错误", str(e))

    def _json_minify(self):
        if not self.current_doc or not self.current_doc.editor:
            return
        editor = self.current_doc.editor
        text = editor.toPlainText()
        try:
            parsed = json.loads(text)
            minified = json.dumps(parsed, separators=(",", ":"), ensure_ascii=False)
            editor.setPlainText(minified)
            self.status_bar.showMessage("✅ JSON 压缩完成", 3000)
        except json.JSONDecodeError as e:
            QMessageBox.warning(self, "JSON 格式错误", str(e))

    def _sort_lines(self):
        if not self.current_doc or not self.current_doc.editor:
            return
        editor = self.current_doc.editor
        cursor = editor.textCursor()
        if cursor.hasSelection():
            text = cursor.selectedText()
            lines = text.split("\u2029")
            lines.sort()
            cursor.insertText("\n".join(lines))
        else:
            text = editor.toPlainText()
            lines = text.split("\n")
            lines.sort()
            editor.setPlainText("\n".join(lines))
        self.status_bar.showMessage("✅ 行排序完成", 3000)

    def _to_upper(self):
        if not self.current_doc or not self.current_doc.editor:
            return
        editor = self.current_doc.editor
        cursor = editor.textCursor()
        if cursor.hasSelection():
            cursor.insertText(cursor.selectedText().upper())
        else:
            editor.setPlainText(editor.toPlainText().upper())
        self.status_bar.showMessage("✅ 已转为大写", 3000)

    def _to_lower(self):
        if not self.current_doc or not self.current_doc.editor:
            return
        editor = self.current_doc.editor
        cursor = editor.textCursor()
        if cursor.hasSelection():
            cursor.insertText(cursor.selectedText().lower())
        else:
            editor.setPlainText(editor.toPlainText().lower())
        self.status_bar.showMessage("✅ 已转为小写", 3000)

    def _show_regex_batch(self):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTextEdit, QCheckBox, QComboBox

        TEMPLATES = [
            ("", "", "--- 选择常用模板 ---"),
            (r"\s+$", "", "删除行尾空格"),
            (r"^\s*[\r\n]+", "", "删除空行"),
            (r"^[ \t]+", "", "删除行首缩进"),
            (r"$", r"\r\n", "换行符转 CRLF"),
            (r"\r\n", r"\n", "CRLF 转 LF"),
            (r"(\d{4})-(\d{2})-(\d{2})", r"$3/$2/$1", "日期格式: 2024-01-15 → 15/01/2024"),
            (r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", r"$3/$2/$1", "日期格式: 2024/1/15 → 15/01/2024"),
            (r"\b([A-Z]+)\b", r"\L$1", "英文转小写（整词）"),
            (r"\b([a-z]+)\b", r"\U$1", "英文转大写（整词）"),
            (r"(?<=[a-z])(?=[A-Z])", r" ", "驼峰转空格: camelCase → camel Case"),
            (r"[A-Z]", r" \0", "大写字母前加空格: HelloWorld → Hello World"),
            (r"[ \t]+", r" ", "合并连续空格为单个"),
            (r"(?<=\d),(?=\d{3})", r"", "删除数字中的千位分隔符: 1,234 → 1234"),
            (r"(\d)(?=(\d{3})+(?!\d))", r"\1,", "数字添加千位分隔符: 12345 → 12,345"),
            (r"<!--[\s\S]*?-->", "", "删除 HTML 注释"),
            (r"//[^\n]*", "", "删除单行注释 (//)"),
            (r"/\*[\s\S]*?\*/", "", "删除多行注释 (/* */)"),
            (r"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", r"[隐藏邮件]", "隐藏邮件地址"),
            (r"1[3-9]\d{9}", r"[隐藏手机]", "隐藏手机号"),
        ]

        dialog = QDialog(self)
        dialog.setWindowTitle("正则批量处理")
        dialog.setMinimumSize(540, 420)
        dialog.setStyleSheet("""
            QDialog { background-color: #1e1e1e; }
            QLabel { color: #d4d4d4; }
            QLineEdit, QPlainTextEdit {
                background-color: #3c3c3c; color: #d4d4d4;
                border: 1px solid #555; border-radius: 3px; padding: 4px;
            }
            QComboBox {
                background-color: #3c3c3c; color: #d4d4d4;
                border: 1px solid #555; border-radius: 3px; padding: 4px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox:hover { background: #4a4a4a; }
            QComboBox QAbstractItemView {
                background: #2d2d2d; color: #d4d4d4; selection-background-color: #094771;
            }
            QCheckBox { color: #d4d4d4; spacing: 6px; }
            QCheckBox::indicator { width: 14px; height: 14px; }
        """)

        layout = QVBoxLayout(dialog)

        layout.addWidget(QLabel("常用模板:"))
        template_combo = QComboBox()
        for _, _, label in TEMPLATES:
            template_combo.addItem(label)
        template_combo.currentIndexChanged.connect(lambda idx:
            self._apply_regex_template(idx, TEMPLATES, find_input, replace_input, dialog)
        )
        layout.addWidget(template_combo)

        layout.addWidget(QLabel("查找正则:"))
        find_input = QLineEdit()
        find_input.setPlaceholderText(r"输入正则表达式，例如: (\d{4})-(\d{2})-(\d{2})")
        layout.addWidget(find_input)

        layout.addWidget(QLabel("替换为:"))
        replace_input = QLineEdit()
        replace_input.setPlaceholderText(r"输入替换文本，例如: $3/$2/$1")
        layout.addWidget(replace_input)

        opts_layout = QHBoxLayout()
        case_cb = QCheckBox("忽略大小写")
        multiline_cb = QCheckBox("多行模式")
        dotall_cb = QCheckBox("点匹配换行")
        opts_layout.addWidget(case_cb)
        opts_layout.addWidget(multiline_cb)
        opts_layout.addWidget(dotall_cb)
        layout.addLayout(opts_layout)

        layout.addWidget(QLabel("预览:"))
        preview = QTextEdit()
        preview.setPlainText(
            (self.current_doc.editor.toPlainText()[:600] + "...")
            if self.current_doc and self.current_doc.editor else ""
        )
        preview.setReadOnly(True)
        preview.setMaximumHeight(120)
        layout.addWidget(preview)

        btn_layout = QHBoxLayout()
        preview_btn = QPushButton("预览")
        preview_btn.setStyleSheet("""
            QPushButton {
                background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 6px 16px; border-radius: 3px;
            }
            QPushButton:hover { background: #4a4a4a; }
        """)
        btn_layout.addWidget(preview_btn)

        replace_all_btn = QPushButton("全部替换")
        replace_all_btn.setStyleSheet("""
            QPushButton {
                background: #0e639c; color: white; border: none;
                padding: 6px 16px; border-radius: 3px;
            }
            QPushButton:hover { background: #1177bb; }
        """)
        btn_layout.addWidget(replace_all_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 6px 16px; border-radius: 3px;
            }
            QPushButton:hover { background: #4a4a4a; }
        """)
        cancel_btn.clicked.connect(dialog.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        def apply_preview():
            if not self.current_doc or not self.current_doc.editor:
                return
            text = self.current_doc.editor.toPlainText()
            pattern = find_input.text()
            repl = replace_input.text()
            if not pattern:
                preview.setPlainText(text[:600])
                return
            try:
                flags = 0
                if case_cb.isChecked():
                    flags |= re.IGNORECASE
                if multiline_cb.isChecked():
                    flags |= re.MULTILINE
                if dotall_cb.isChecked():
                    flags |= re.DOTALL
                result = re.sub(pattern, repl, text, flags=flags)
                preview.setPlainText(result[:600] + ("..." if len(result) > 600 else ""))
            except re.error as e:
                preview.setPlainText(f"正则错误: {e}")

        def do_replace():
            if not self.current_doc or not self.current_doc.editor:
                return
            editor = self.current_doc.editor
            text = editor.toPlainText()
            pattern = find_input.text()
            repl = replace_input.text()
            if not pattern:
                return
            try:
                flags = 0
                if case_cb.isChecked():
                    flags |= re.IGNORECASE
                if multiline_cb.isChecked():
                    flags |= re.MULTILINE
                if dotall_cb.isChecked():
                    flags |= re.DOTALL
                result, count = re.subn(pattern, repl, text, flags=flags)
                editor.setPlainText(result)
                self.status_bar.showMessage(f"✅ 正则替换完成，共 {count} 处", 3000)
                dialog.accept()
            except re.error as e:
                QMessageBox.warning(dialog, "正则错误", str(e))

        preview_btn.clicked.connect(apply_preview)
        replace_all_btn.clicked.connect(do_replace)

        dialog.exec()

    def _show_diff(self):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QSplitter, QLabel, QTextEdit

        dialog = QDialog(self)
        dialog.setWindowTitle("文本对比")
        dialog.resize(900, 550)
        dialog.setStyleSheet("""
            QDialog { background-color: #1e1e1e; }
            QLabel { color: #d4d4d4; padding: 4px; }
            QPlainTextEdit { background-color: #1e1e1e; color: #d4d4d4;
                border: 1px solid #555; font-family: Menlo; font-size: 12px; }
            QTextEdit { background-color: #1e1e1e; color: #d4d4d4;
                border: 1px solid #555; font-family: Menlo; font-size: 12px; }
        """)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(8, 8, 8, 8)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("左侧文本"))
        top_row.addStretch()
        top_row.addWidget(QLabel("右侧文本"))
        layout.addLayout(top_row)

        splitter = QSplitter()
        left_edit = QTextEdit()
        right_edit = QTextEdit()
        left_edit.setAcceptRichText(False)
        right_edit.setAcceptRichText(False)

        if self.current_doc and self.current_doc.editor:
            left_edit.setPlainText(self.current_doc.editor.toPlainText())

        splitter.addWidget(left_edit)
        splitter.addWidget(right_edit)
        layout.addWidget(splitter, 1)

        result_label = QLabel("")
        result_label.setStyleSheet("color: #858585; padding: 2px 4px;")
        layout.addWidget(result_label)

        btn_row = QHBoxLayout()
        compare_btn = QPushButton("逐行对比")
        compare_btn.setStyleSheet("""
            QPushButton { background: #0e639c; color: white; border: none;
                padding: 6px 20px; border-radius: 3px; }
            QPushButton:hover { background: #1177bb; }
        """)
        copy_left_btn = QPushButton("← 右侧覆盖左侧")
        copy_left_btn.setStyleSheet(self._btn_style())
        copy_right_btn = QPushButton("左侧覆盖右侧 →")
        copy_right_btn.setStyleSheet(self._btn_style())
        close_btn = QPushButton("关闭")
        close_btn.setStyleSheet(self._btn_style())
        close_btn.clicked.connect(dialog.accept)

        copy_left_btn.clicked.connect(lambda: (
            left_edit.setPlainText(right_edit.toPlainText()),
            left_edit.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4; border: 1px solid #555; font-family: Menlo; font-size: 12px;"),
            result_label.setText("✅ 已从右侧覆盖左侧"),
        ))
        copy_right_btn.clicked.connect(lambda: (
            right_edit.setPlainText(left_edit.toPlainText()),
            right_edit.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4; border: 1px solid #555; font-family: Menlo; font-size: 12px;"),
            result_label.setText("✅ 已从左侧覆盖右侧"),
        ))

        btn_row.addWidget(compare_btn)
        btn_row.addWidget(copy_left_btn)
        btn_row.addWidget(copy_right_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        def do_compare():
            left_text = left_edit.toPlainText()
            right_text = right_edit.toPlainText()

            if not left_text and not right_text:
                result_label.setText("两边都是空的")
                return

            left_lines = left_text.splitlines()
            right_lines = right_text.splitlines()
            max_lines = max(len(left_lines), len(right_lines))

            same_count = 0
            for i in range(max_lines):
                l = left_lines[i] if i < len(left_lines) else ""
                r = right_lines[i] if i < len(right_lines) else ""
                if l or r:
                    if l == r:
                        same_count += 1

            total = max_lines
            diff_count = total - same_count if total > 0 else 0

            def esc(s):
                return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")

            left_html = "<pre style='margin:0; font-family:Menlo; font-size:12px; background:#1e1e1e; color:#d4d4d4;'>"
            right_html = "<pre style='margin:0; font-family:Menlo; font-size:12px; background:#1e1e1e; color:#d4d4d4;'>"

            for i in range(max_lines):
                l = left_lines[i] if i < len(left_lines) else ""
                r = right_lines[i] if i < len(right_lines) else ""
                if l == r and l == "" and r == "":
                    continue
                if l == r:
                    left_html += f"<div style='background:#1a3a1a; color:#8bc34a;'>{esc(l)}</div>"
                    right_html += f"<div style='background:#1a3a1a; color:#8bc34a;'>{esc(r)}</div>"
                else:
                    left_html += f"<div style='background:#3a1a1a; color:#ff6b6b;'>{esc(l) if l else '&nbsp;'}</div>"
                    right_html += f"<div style='background:#3a1a1a; color:#ff6b6b;'>{esc(r) if r else '&nbsp;'}</div>"

            left_html += "</pre>"
            right_html += "</pre>"

            left_edit.setHtml(left_html)
            right_edit.setHtml(right_html)

            if diff_count == 0:
                result_label.setText(f"✅ 完全一致 ({total} 行)")
            else:
                pct = int(same_count / total * 100) if total > 0 else 0
                result_label.setText(f"📊 共 {total} 行, 相同 {same_count} 行 ({pct}%), 差异 {diff_count} 行")

        compare_btn.clicked.connect(do_compare)
        dialog.exec()

    def _btn_style(self) -> str:
        return """
            QPushButton { background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 6px 12px; border-radius: 3px; }
            QPushButton:hover { background: #4a4a4a; }
        """

    def _apply_regex_template(self, idx, templates, find_input, replace_input, dialog):
        if idx <= 0:
            return
        pattern, repl, _ = templates[idx]
        find_input.setText(pattern)
        replace_input.setText(repl)

    def _show_font_settings(self):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QSpinBox, QLabel

        dialog = QDialog(self)
        dialog.setWindowTitle("字体设置")
        dialog.setFixedSize(380, 200)
        dialog.setStyleSheet("""
            QDialog { background-color: #1e1e1e; }
            QLabel { color: #d4d4d4; }
            QComboBox, QSpinBox {
                background-color: #3c3c3c; color: #d4d4d4;
                border: 1px solid #555; border-radius: 3px; padding: 4px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background: #2d2d2d; color: #d4d4d4; selection-background-color: #094771;
            }
        """)

        layout = QVBoxLayout(dialog)

        layout.addWidget(QLabel("字体:"))
        font_combo = QComboBox()
        font_list = ["Menlo", "Monaco", "SF Mono", "Consolas", "Courier New",
                     "Fira Code", "JetBrains Mono", "Source Code Pro", "DejaVu Sans Mono"]
        current_font = self._get_font_name()
        for f in font_list:
            font_combo.addItem(f)
            if f.lower() == current_font.lower():
                font_combo.setCurrentIndex(font_combo.count() - 1)
        layout.addWidget(font_combo)

        row = QHBoxLayout()
        row.addWidget(QLabel("字号:"))
        size_spin = QSpinBox()
        size_spin.setRange(8, 48)
        size_spin.setValue(int(self.font_size))
        row.addWidget(size_spin)
        row.addStretch()
        layout.addLayout(row)

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.setStyleSheet("""
            QPushButton { background: #0e639c; color: white; border: none;
                padding: 6px 20px; border-radius: 3px; }
            QPushButton:hover { background: #1177bb; }
        """)
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("""
            QPushButton { background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 6px 20px; border-radius: 3px; }
            QPushButton:hover { background: #4a4a4a; }
        """)
        cancel_btn.clicked.connect(dialog.reject)
        ok_btn.clicked.connect(lambda: self._apply_font(font_combo.currentText(), size_spin.value(), dialog))
        btn_row.addStretch()
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

        dialog.exec()

    def _get_font_name(self):
        if self.current_doc and self.current_doc.editor:
            return self.current_doc.editor.font().family()
        return "Menlo"

    def _apply_font(self, name: str, size: int, dialog):
        self.font_size = size
        self.font_name = name
        font = QFont(name, size)
        for doc in self.documents:
            if doc.editor:
                doc.editor.setFont(font)
        dialog.accept()

    def _show_theme_settings(self):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton

        dialog = QDialog(self)
        dialog.setWindowTitle("主题设置")
        dialog.setFixedSize(380, 200)
        dialog.setStyleSheet("""
            QDialog { background-color: #1e1e1e; }
            QLabel { color: #d4d4d4; }
            QComboBox {
                background-color: #3c3c3c; color: #d4d4d4;
                border: 1px solid #555; border-radius: 3px; padding: 4px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background: #2d2d2d; color: #d4d4d4; selection-background-color: #094771;
            }
        """)

        layout = QVBoxLayout(dialog)

        layout.addWidget(QLabel("配色方案:"))
        theme_combo = QComboBox()
        theme_combo.addItem("深色 (Dark)", "dark")
        theme_combo.addItem("浅色 (Light)", "light")
        theme_combo.addItem("高对比深色", "dark_high")
        theme_combo.addItem("护眼绿", "green")
        layout.addWidget(theme_combo)

        preview = QLabel("预览")
        preview.setFixedHeight(40)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setStyleSheet("background: #1e1e1e; color: #d4d4d4; border-radius: 4px; margin: 8px 0;")
        layout.addWidget(preview)

        theme_combo.currentIndexChanged.connect(lambda idx:
            self._theme_preview(idx, theme_combo, preview)
        )

        btn_row = QHBoxLayout()
        ok_btn = QPushButton("应用")
        ok_btn.setStyleSheet("""
            QPushButton { background: #0e639c; color: white; border: none;
                padding: 6px 20px; border-radius: 3px; }
            QPushButton:hover { background: #1177bb; }
        """)
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("""
            QPushButton { background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 6px 20px; border-radius: 3px; }
            QPushButton:hover { background: #4a4a4a; }
        """)
        cancel_btn.clicked.connect(dialog.reject)
        ok_btn.clicked.connect(lambda: self._apply_theme(theme_combo.currentData(), dialog))
        btn_row.addStretch()
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

        dialog.exec()

    def _theme_preview(self, idx, combo, preview):
        theme = combo.itemData(idx)
        colors = {
            "dark": ("#1e1e1e", "#d4d4d4"),
            "light": ("#ffffff", "#1e1e1e"),
            "dark_high": ("#000000", "#ffffff"),
            "green": ("#c7edcc", "#3a3a3a"),
        }
        bg, fg = colors.get(theme, ("#1e1e1e", "#d4d4d4"))
        preview.setStyleSheet(f"background: {bg}; color: {fg}; border-radius: 4px; margin: 8px 0;")

    def _apply_theme(self, theme: str, dialog):
        colors = {
            "dark": ("#1e1e1e", "#252526", "#d4d4d4", "#3c3c3c", "#555", "#858585", "#0e639c"),
            "light": ("#ffffff", "#f0f0f0", "#1e1e1e", "#e0e0e0", "#ccc", "#666666", "#0078d4"),
            "dark_high": ("#000000", "#0a0a0a", "#ffffff", "#333333", "#555", "#aaaaaa", "#0099ff"),
            "green": ("#c7edcc", "#b8d9be", "#3a3a3a", "#a8c9ae", "#888", "#555555", "#2d8c3e"),
        }
        bg, panel, fg, input_bg, border, line_fg, accent = colors.get(theme, colors["dark"])

        self._theme_colors = {
            "bg": bg, "panel": panel, "fg": fg,
            "input_bg": input_bg, "border": border,
            "line_fg": line_fg, "accent": accent
        }

        self.setStyleSheet(f"""
            QMainWindow {{ background-color: {panel}; }}
            QPlainTextEdit {{
                background-color: {bg}; color: {fg};
                selection-background-color: #264f78; border: none;
            }}
        """)

        for doc in self.documents:
            if doc.editor:
                doc.editor.setStyleSheet(f"""
                    QPlainTextEdit {{
                        background-color: {bg}; color: {fg};
                        selection-background-color: #264f78; border: none;
                    }}
                """)
            if doc.line_area:
                doc.line_area.set_colors(bg, panel, line_fg)
                doc.line_area.update()

        self.find_widget.setStyleSheet(f"""
            QFrame {{
                background-color: {panel};
                border-bottom: 1px solid {border};
            }}
            QLineEdit {{ background-color: {input_bg}; color: {fg}; border: 1px solid {border}; }}
            QLabel {{ color: {fg}; }}
        """)

        self.status_bar.setStyleSheet(f"""
            QStatusBar {{ background: {panel}; color: {fg}; }}
            QStatusBar::item {{ border: none; }}
        """)

        self.tab_bar.set_theme_colors(bg, panel, fg, accent, line_fg)
        self.tab_bar.update()

        if dialog:
            dialog.accept()
        self.status_bar.showMessage(f"✅ 主题已切换: {theme}", 3000)

    def _reset_preferences(self):
        self._set_font_size(13)
        self._apply_theme("dark", None)
        self.status_bar.showMessage("✅ 已恢复默认设置", 3000)

    def _show_about(self):
        QMessageBox.about(self, "关于 fsNote",
            f"<h3>fsNote v{VERSION}</h3>"
            "<p>跨平台文本编辑器</p>"
            "<p>基于 PyQt6 构建，风格参考 Notepad++</p>"
            "<p>支持 Windows / macOS / Linux</p>"
        )

    def _show_shortcuts(self):
        shortcuts = (
            "<h3>快捷键</h3>"
            "<table>"
            "<tr><td>Ctrl+N</td><td>新建文件</td></tr>"
            "<tr><td>Ctrl+O</td><td>打开文件</td></tr>"
            "<tr><td>Ctrl+S</td><td>保存</td></tr>"
            "<tr><td>Ctrl+F</td><td>查找</td></tr>"
            "<tr><td>Ctrl+H</td><td>替换</td></tr>"
            "<tr><td>Ctrl++ / Ctrl+-</td><td>放大 / 缩小</td></tr>"
            "<tr><td>Ctrl+0</td><td>重置缩放</td></tr>"
            "<tr><td>Ctrl+Shift+R</td><td>开始录制宏</td></tr>"
            "<tr><td>Ctrl+Shift+P</td><td>播放宏</td></tr>"
            "</table>"
        )
        QMessageBox.about(self, "快捷键", shortcuts)

    def _start_macro(self):
        self.is_recording = True
        self.macro_actions = []
        self.status_bar.showMessage("🎬 宏录制中...")

    def _stop_macro(self):
        self.is_recording = False
        self.status_bar.showMessage(f"✅ 宏录制完成 ({len(self.macro_actions)} 步)", 3000)

    def _play_macro(self):
        if not self.macro_actions:
            self.status_bar.showMessage("没有录制的宏", 3000)
            return
        if not self.current_doc or not self.current_doc.editor:
            return
        editor = self.current_doc.editor
        for action, text, pos, length in self.macro_actions:
            cursor = editor.textCursor()
            if action == "insert":
                cursor.insertText(text)
            elif action == "delete":
                cursor.setPosition(pos)
                cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, length)
                cursor.removeSelectedText()
        self.status_bar.showMessage(f"▶ 宏播放完成 ({len(self.macro_actions)} 步)", 3000)

    def _zoom(self, delta: int):
        self._set_font_size(self.font_size + delta)

    def _set_font_size(self, size: int):
        if size < 6 or size > 48:
            return
        self.font_size = size
        font = QFont(self.font_name, size)
        for doc in self.documents:
            if doc.editor:
                doc.editor.setFont(font)

    def _next_tab(self):
        if len(self.documents) <= 1:
            return
        idx = self.documents.index(self.current_doc)
        idx = (idx + 1) % len(self.documents)
        self._switch_tab(self.documents[idx])

    def _prev_tab(self):
        if len(self.documents) <= 1:
            return
        idx = self.documents.index(self.current_doc)
        idx = (idx - 1) % len(self.documents)
        self._switch_tab(self.documents[idx])

    def closeEvent(self, event):
        unsaved = [d for d in self.documents if d.modified]
        if unsaved:
            ret = QMessageBox.question(
                self, "未保存的更改",
                f"有 {len(unsaved)} 个文件未保存，确定退出？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if ret != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("fsNote")
    app.setApplicationDisplayName("fsNote - Notepad++ 替代品")
    app.setOrganizationName("fsNote")

    window = MainWindow()
    window.show()
    window.raise_()
    window.activateWindow()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
