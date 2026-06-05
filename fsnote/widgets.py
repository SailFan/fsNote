from __future__ import annotations
from PyQt6.QtWidgets import (
    QWidget, QPlainTextEdit, QHBoxLayout, QVBoxLayout,
    QPushButton, QLineEdit, QLabel, QScrollArea, QFrame,
    QSizePolicy
)
from PyQt6.QtCore import Qt, QRect, QSize, pyqtSignal, QRectF
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QTextCursor, QPen, QFontMetricsF,
    QTextBlock
)

from models import Document


class LineNumberArea(QWidget):
    def __init__(self, editor: QPlainTextEdit):
        super().__init__(editor)
        self.editor = editor
        self.setFixedWidth(self._width())
        self._bg_color = "#252526"
        self._panel_color = "#252526"
        self._line_color = "#858585"

    def set_colors(self, bg: str, panel: str, line: str):
        self._bg_color = bg
        self._panel_color = panel
        self._line_color = line

    def _width(self) -> int:
        blocks = self.editor.blockCount()
        digits = len(str(max(1, blocks)))
        width = 10 + self.editor.fontMetrics().horizontalAdvance("9") * digits
        return max(30, width)

    def update_width(self, _=None):
        width = self._width()
        if self.width() != width:
            self.setFixedWidth(width)
            self.editor.setViewportMargins(width, 0, 0, 0)

    def update_slot(self, rect: QRect, dy: int):
        if dy:
            self.scroll(0, dy)
        else:
            self.update(0, rect.y(), self.width(), rect.height())
        if rect.contains(self.editor.viewport().rect()):
            self.update_width()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor(self._panel_color))

        sep = QColor(self._panel_color).lighter(150)
        if sep.value() > 180:
            sep = sep.darker(120)
        painter.setPen(sep)
        painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())

        fmt = self.editor.font()
        painter.setFont(fmt)

        block = self.editor.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.editor.blockBoundingGeometry(block).translated(self.editor.contentOffset()).top())
        bottom = top + round(self.editor.blockBoundingRect(block).height())
        current_line = self.editor.textCursor().blockNumber()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                h = int(fmt.pointSize() * 1.5)
                if block_number == current_line:
                    painter.setPen(QColor(self._line_color))
                    painter.drawText(
                        0, top, self.width() - 5, h,
                        int(Qt.AlignmentFlag.AlignRight), number
                    )
                else:
                    muted = QColor(self._line_color).darker(140) if QColor(self._line_color).value() > 60 else QColor(self._line_color).lighter(200)
                    painter.setPen(muted)
                    painter.drawText(
                        0, top, self.width() - 5, h,
                        int(Qt.AlignmentFlag.AlignRight), number
                    )

            block = block.next()
            top = bottom
            bottom = top + round(self.editor.blockBoundingRect(block).height())
            block_number += 1

        painter.end()


class TabBar(QWidget):
    tab_selected = pyqtSignal(object)
    tab_closed = pyqtSignal(object)
    new_tab_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self._tabs: list[tuple[Document, QWidget]] = []
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 2, 4, 2)
        self._layout.setSpacing(1)
        self._layout.addStretch()
        self._selected_doc: Document | None = None
        self._bg = "#1e1e1e"
        self._panel = "#252526"
        self._fg = "#d4d4d4"
        self._accent = "#0e639c"
        self._muted = "#858585"

        self._new_btn = QPushButton("+")
        self._new_btn.setFixedSize(28, 28)
        self._new_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {self._muted};
                border: none;
                font-size: 18px;
                font-weight: bold;
            }}
            QPushButton:hover {{ color: {self._fg}; }}
        """)
        self._new_btn.clicked.connect(self.new_tab_requested.emit)
        self._layout.addWidget(self._new_btn)

    def set_theme_colors(self, bg: str, panel: str, fg: str, accent: str, muted: str):
        self._bg = bg
        self._panel = panel
        self._fg = fg
        self._accent = accent
        self._muted = muted
        self.setStyleSheet(f"QWidget {{ background-color: {panel}; }}")
        for d, tab in self._tabs:
            tab.set_colors(bg, panel, fg, accent, muted)
        if self._new_btn:
            self._new_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; border: none; font-size: 18px;
                    font-weight: bold; color: {muted};
                }}
                QPushButton:hover {{ color: {fg}; }}
            """)

    def add_tab(self, doc: Document):
        tab = _TabButton(doc, self._selected_doc == doc)
        tab.set_colors(self._bg, self._panel, self._fg, self._accent, self._muted)
        tab.clicked.connect(lambda: self.tab_selected.emit(doc))
        tab.close_requested.connect(lambda: self.tab_closed.emit(doc))
        self._tabs.append((doc, tab))
        self._layout.insertWidget(len(self._tabs) - 1, tab)

    def remove_tab(self, doc: Document):
        for d, tab in self._tabs:
            if d == doc:
                self._layout.removeWidget(tab)
                tab.deleteLater()
                self._tabs.remove((d, tab))
                break

    def select_tab(self, doc: Document):
        self._selected_doc = doc
        for d, tab in self._tabs:
            tab.set_selected(d == doc)

    def update_tab(self, doc: Document):
        for d, tab in self._tabs:
            if d == doc:
                tab.update_content()
                break


class _TabButton(QWidget):
    clicked = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, doc: Document, selected: bool = False):
        super().__init__()
        self._doc = doc
        self._selected = selected
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(80)
        font = self.font()
        font.setPointSize(font.pointSize() + 2)
        self.setFont(font)
        self._bg = "#1e1e1e"
        self._panel = "#252526"
        self._fg = "#d4d4d4"
        self._accent = "#0e639c"
        self._muted = "#858585"

    def set_colors(self, bg: str, panel: str, fg: str, accent: str, muted: str):
        self._bg = bg
        self._panel = panel
        self._fg = fg
        self._accent = accent
        self._muted = muted

    def set_selected(self, selected: bool):
        self._selected = selected
        self.update()

    def update_content(self):
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            fm = self.fontMetrics()
            text = self._doc.file_name
            text_w = fm.horizontalAdvance(text) + 30
            x = event.position().x()
            # close button
            if x > self.width() - 24 and x < self.width() - 4:
                self.close_requested.emit()
            # double-click area (middle of tab text)
            elif x < text_w:
                self.clicked.emit()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._start_rename()
        super().mouseDoubleClickEvent(event)

    def _start_rename(self):
        from PyQt6.QtWidgets import QInputDialog
        new_name, ok = QInputDialog.getText(
            self, "重命名标签", "新名称:",
            text=self._doc.file_name
        )
        if ok and new_name.strip():
            self._doc.file_name = new_name.strip()
            self.update()
            self.parent().update_tab(self._doc) if self.parent() else None

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.rect()

        if self._selected:
            painter.fillRect(rect, QColor(self._panel))
            painter.setPen(QColor(self._accent))
            painter.drawLine(0, rect.height() - 2, rect.width(), rect.height() - 2)
        else:
            painter.fillRect(rect, QColor(self._bg))

        painter.setPen(QColor(self._fg) if self._selected else QColor(self._muted))
        painter.setFont(self.font())

        text = self._doc.file_name
        if self._doc.modified:
            text = "● " + text
        painter.drawText(10, 0, rect.width() - 30, rect.height(),
                         int(Qt.AlignmentFlag.AlignVCenter), text)

        # close button
        close_rect = QRect(rect.width() - 22, (rect.height() - 16) // 2, 16, 16)
        painter.setPen(QColor(self._muted))
        painter.drawText(close_rect, int(Qt.AlignmentFlag.AlignCenter), "×")

        painter.end()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)


class FindReplaceWidget(QFrame):
    find_next = pyqtSignal(str)
    find_prev = pyqtSignal(str)
    replace_one = pyqtSignal(str, str)
    replace_all = pyqtSignal(str, str)
    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = "find"
        self.setStyleSheet("""
            QFrame {
                background-color: #333333;
                border-bottom: 1px solid #444444;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)

        find_row = QHBoxLayout()
        find_label = QLabel("查找:")
        find_label.setStyleSheet("color: #d4d4d4;")
        self.find_input = QLineEdit()
        self.find_input.setStyleSheet("""
            QLineEdit {
                background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 2px 4px; border-radius: 2px;
            }
        """)
        self.find_input.returnPressed.connect(self._on_find_next)

        find_prev_btn = QPushButton("▲")
        find_prev_btn.setToolTip("查找上一个")
        find_prev_btn.setFixedSize(24, 22)
        find_prev_btn.setStyleSheet(self._btn_style())
        find_prev_btn.clicked.connect(lambda: self.find_prev.emit(self.find_input.text()))

        find_next_btn = QPushButton("▼")
        find_next_btn.setToolTip("查找下一个")
        find_next_btn.setFixedSize(24, 22)
        find_next_btn.setStyleSheet(self._btn_style())
        find_next_btn.clicked.connect(lambda: self.find_next.emit(self.find_input.text()))

        close_btn = QPushButton("×")
        close_btn.setFixedSize(20, 22)
        close_btn.setStyleSheet(self._btn_style())
        close_btn.clicked.connect(self.closed.emit)

        find_row.addWidget(find_label)
        find_row.addWidget(self.find_input, 1)
        find_row.addWidget(find_prev_btn)
        find_row.addWidget(find_next_btn)
        find_row.addWidget(close_btn)

        replace_row = QHBoxLayout()
        self.replace_label = QLabel("替换:")
        self.replace_label.setStyleSheet("color: #d4d4d4;")
        self.replace_input = QLineEdit()
        self.replace_input.setStyleSheet("""
            QLineEdit {
                background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 2px 4px; border-radius: 2px;
            }
        """)
        self.replace_input.returnPressed.connect(self._on_replace_one)

        self.replace_btn = QPushButton("替换")
        self.replace_btn.setStyleSheet(self._btn_style())
        self.replace_btn.clicked.connect(lambda: self.replace_one.emit(self.find_input.text(), self.replace_input.text()))

        self.replace_all_btn = QPushButton("全部替换")
        self.replace_all_btn.setStyleSheet(self._btn_style())
        self.replace_all_btn.clicked.connect(lambda: self.replace_all.emit(self.find_input.text(), self.replace_input.text()))

        replace_row.addWidget(self.replace_label)
        replace_row.addWidget(self.replace_input, 1)
        replace_row.addWidget(self.replace_btn)
        replace_row.addWidget(self.replace_all_btn)

        layout.addLayout(find_row)
        layout.addLayout(replace_row)

        self.replace_label.setVisible(False)
        self.replace_input.setVisible(False)
        self.replace_btn.setVisible(False)
        self.replace_all_btn.setVisible(False)

    @property
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, val: str):
        self._mode = val
        show = val == "replace"
        self.replace_label.setVisible(show)
        self.replace_input.setVisible(show)
        self.replace_btn.setVisible(show)
        self.replace_all_btn.setVisible(show)
        if not show:
            parent = self.parent()
            if parent and hasattr(parent, 'find_widget'):
                pass  # keep reference

    def _btn_style(self) -> str:
        return """
            QPushButton {
                background: #3c3c3c; color: #d4d4d4; border: 1px solid #555;
                padding: 2px 6px; border-radius: 2px;
            }
            QPushButton:hover { background: #4a4a4a; }
        """

    def _on_find_next(self):
        self.find_next.emit(self.find_input.text())

    def _on_replace_one(self):
        self.replace_one.emit(self.find_input.text(), self.replace_input.text())
