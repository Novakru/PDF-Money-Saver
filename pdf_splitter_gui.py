from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QFont
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QRadioButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from pdf_splitter import SplitResult, split_pdf


class ClickablePathEdit(QLineEdit):
    activated = Signal(str)

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self._path = ""
        self.setReadOnly(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("单击打开，或使用右侧按钮快速访问")

    def set_path(self, path: str) -> None:
        self._path = path
        self.setText(path)
        self.setToolTip(path if path else "尚未生成")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._path:
            self.activated.emit(self._path)
        super().mousePressEvent(event)


class DropZone(QFrame):
    clicked = Signal()
    pdf_dropped = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(260)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)

        self.title = QLabel("拖入 PDF")
        self.title.setObjectName("dropTitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setFont(QFont("Microsoft YaHei UI", 24, QFont.Bold))

        self.subtitle = QLabel("或点击右上角选择 PDF")
        self.subtitle.setObjectName("dropSubtitle")
        self.subtitle.setAlignment(Qt.AlignCenter)

        self.hint = QLabel("支持单面 / 双面规则拆分为彩色 PDF 和黑白 PDF")
        self.hint.setObjectName("dropHint")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setWordWrap(True)

        layout.addStretch(1)
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)
        layout.addWidget(self.hint)
        layout.addStretch(1)

    def set_drag_active(self, active: bool) -> None:
        self.setProperty("dragActive", active)
        if active:
            self.title.setText("松开即可导入")
            self.subtitle.setText("检测到 PDF，松手后就能开始处理")
            self.hint.setText("我会自动读取路径并开始拆分，不需要额外操作")
        else:
            self.title.setText("拖入 PDF")
            self.subtitle.setText("或点击右上角选择 PDF")
            self.hint.setText("支持单面 / 双面规则拆分为彩色 PDF 和黑白 PDF")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._has_pdf(event.mimeData().urls()):
            event.acceptProposedAction()
            self.set_drag_active(True)

    def dragLeaveEvent(self, event) -> None:
        self.set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self.set_drag_active(False)
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.suffix.lower() == ".pdf":
                self.pdf_dropped.emit(str(path))
                event.acceptProposedAction()
                return

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()
        super().mousePressEvent(event)

    @staticmethod
    def _has_pdf(urls) -> bool:
        return any(Path(url.toLocalFile()).suffix.lower() == ".pdf" for url in urls)


class SplitWorker(QObject):
    progress = Signal(int, int, int, bool)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, input_pdf: Path, mode: str) -> None:
        super().__init__()
        self.input_pdf = input_pdf
        self.mode = mode

    def run(self) -> None:
        try:
            result = split_pdf(
                self.input_pdf,
                mode=self.mode,
                progress_callback=self.progress.emit,
            )
            self.finished.emit(result)
        except Exception:
            self.failed.emit(traceback.format_exc())


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PDF 彩色/黑白拆分器")
        self.resize(960, 680)
        self.input_pdf: Path | None = None
        self.result: SplitResult | None = None
        self.thread: QThread | None = None
        self.worker: SplitWorker | None = None

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(28, 24, 28, 24)
        main.setSpacing(18)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("PDF 打印省钱助手")
        title.setObjectName("appTitle")
        subtitle = QLabel("把彩色页和纯黑页分开，打印时少花冤枉钱")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box, 1)
        self.choose_button = QPushButton("选择 PDF")
        self.choose_button.setObjectName("primaryButton")
        self.choose_button.clicked.connect(self.choose_file)
        self.choose_button.setMinimumWidth(120)
        header.addWidget(self.choose_button)
        main.addLayout(header)

        center = QGridLayout()
        center.setColumnStretch(0, 3)
        center.setColumnStretch(1, 2)
        center.setHorizontalSpacing(18)
        self.drop_zone = DropZone()
        self.drop_zone.pdf_dropped.connect(self.handle_drop_zone)
        self.drop_zone.clicked.connect(self.choose_file)
        center.addWidget(self.drop_zone, 0, 0, 2, 1)

        self.mode_card = self.make_card()
        self.mode_card.setMinimumHeight(220)
        mode_layout = QVBoxLayout(self.mode_card)
        mode_layout.setContentsMargins(20, 20, 20, 20)
        mode_layout.setSpacing(12)
        mode_label = QLabel("打印方式")
        mode_label.setObjectName("cardTitle")
        mode_layout.addWidget(mode_label)
        self.single_radio = QRadioButton("单面打印")
        self.duplex_radio = QRadioButton("双面打印")
        self.single_radio.setChecked(True)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.single_radio)
        self.mode_group.addButton(self.duplex_radio)
        mode_layout.addWidget(self.single_radio)
        mode_layout.addWidget(self.duplex_radio)
        rule = QLabel("双面模式按 (1,2)、(3,4) 成组判断；只要同一张纸的任意一面出现彩色，就整张归入彩色 PDF。")
        rule.setWordWrap(True)
        rule.setObjectName("modeRule")
        rule.setMinimumHeight(72)
        rule.setAlignment(Qt.AlignTop)
        mode_layout.addWidget(rule)
        mode_layout.addStretch(1)
        center.addWidget(self.mode_card, 0, 1)

        self.money_card = self.make_card()
        money_layout = QVBoxLayout(self.money_card)
        money_layout.setContentsMargins(18, 16, 18, 16)
        money_title = QLabel("省钱面板")
        money_title.setObjectName("cardTitle")
        money_layout.addWidget(money_title)
        self.savings_label = QLabel("省 ¥0.00")
        self.savings_label.setObjectName("savings")
        self.cost_label = QLabel("彩色 ¥1/张，黑白 ¥0.1/张")
        self.cost_label.setObjectName("smallText")
        self.units_label = QLabel("等待 PDF")
        self.units_label.setObjectName("smallText")
        money_layout.addWidget(self.savings_label)
        money_layout.addWidget(self.cost_label)
        money_layout.addWidget(self.units_label)
        money_layout.addStretch(1)
        center.addWidget(self.money_card, 1, 1)
        main.addLayout(center, 1)

        path_card = self.make_card()
        path_layout = QGridLayout(path_card)
        path_layout.setContentsMargins(18, 16, 18, 16)
        path_layout.setHorizontalSpacing(10)
        path_layout.setVerticalSpacing(10)
        path_title = QLabel("路径")
        path_title.setObjectName("cardTitle")
        path_layout.addWidget(path_title, 0, 0, 1, 4)
        self.input_field = self.make_path_field("尚未选择 PDF")
        self.color_field = self.make_path_field("尚未导出")
        self.black_field = self.make_path_field("尚未导出")
        self.input_field.activated.connect(self.open_input)
        self.color_field.activated.connect(self.open_color)
        self.black_field.activated.connect(self.open_black)
        path_layout.addWidget(QLabel("源文件"), 1, 0)
        path_layout.addWidget(self.input_field, 1, 1)
        path_layout.addWidget(self.link_button("打开", self.open_input), 1, 2)
        path_layout.addWidget(self.link_button("文件夹", self.open_input_folder), 1, 3)
        path_layout.addWidget(QLabel("彩色 PDF"), 2, 0)
        path_layout.addWidget(self.color_field, 2, 1)
        path_layout.addWidget(self.link_button("打开", self.open_color), 2, 2)
        path_layout.addWidget(self.link_button("文件夹", self.open_output_folder), 2, 3)
        path_layout.addWidget(QLabel("黑白 PDF"), 3, 0)
        path_layout.addWidget(self.black_field, 3, 1)
        path_layout.addWidget(self.link_button("打开", self.open_black), 3, 2)
        path_layout.addWidget(self.link_button("文件夹", self.open_output_folder), 3, 3)
        main.addWidget(path_card)

        footer = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.status_label = QLabel("准备就绪")
        self.status_label.setObjectName("status")
        self.start_button = QPushButton("开始拆分")
        self.start_button.setObjectName("primaryButton")
        self.start_button.clicked.connect(self.start_split)
        self.start_button.setEnabled(False)
        footer.addWidget(self.progress, 1)
        footer.addWidget(self.status_label)
        footer.addWidget(self.start_button)
        main.addLayout(footer)

        self.apply_style()

    def make_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        return card

    @staticmethod
    def make_path_field(text: str) -> QLineEdit:
        field = ClickablePathEdit(text)
        field.setObjectName("pathField")
        return field

    @staticmethod
    def link_button(text: str, slot) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("linkButton")
        button.clicked.connect(slot)
        return button

    def handle_drop_zone(self, value: str) -> None:
        if value:
            self.set_input(Path(value))
        else:
            self.choose_file()

    def choose_file(self) -> None:
        self.raise_()
        self.activateWindow()
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 PDF",
            "",
            "PDF Files (*.pdf)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path:
            self.set_input(Path(path))

    def set_input(self, path: Path) -> None:
        self.input_pdf = path
        self.result = None
        self.input_field.set_path(str(path))
        self.color_field.set_path("尚未导出")
        self.black_field.set_path("尚未导出")
        self.savings_label.setText("省 ¥0.00")
        self.units_label.setText("等待拆分")
        self.progress.setValue(0)
        self.status_label.setText("已选择 PDF")
        self.start_button.setEnabled(True)

    def start_split(self) -> None:
        if not self.input_pdf:
            return
        mode = "duplex" if self.duplex_radio.isChecked() else "single"
        self.start_button.setEnabled(False)
        self.choose_button.setEnabled(False)
        self.progress.setValue(0)
        self.status_label.setText("正在分析页面")

        self.thread = QThread()
        self.worker = SplitWorker(self.input_pdf, mode)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.start()

    def on_progress(self, page: int, total: int, _page_number: int, is_color: bool) -> None:
        value = int(page / max(total, 1) * 100)
        self.progress.setValue(value)
        kind = "彩色" if is_color else "黑白"
        self.status_label.setText(f"第 {page}/{total} 页：{kind}")

    def on_finished(self, result: SplitResult) -> None:
        self.result = result
        self.progress.setValue(100)
        self.status_label.setText("导出完成")
        self.color_field.set_path(str(result.color_pdf))
        self.black_field.set_path(str(result.black_pdf))
        self.savings_label.setText(f"省 ¥{result.savings:.2f}")
        unit_name = "张纸" if result.mode == "duplex" else "页"
        self.units_label.setText(
            f"彩色 {result.color_units} {unit_name}，黑白 {result.black_units} {unit_name}，"
            f"预计花费 ¥{result.actual_cost:.2f}"
        )
        QMessageBox.information(
            self,
            "拆分完成",
            "已经生成彩色和黑白 PDF，可以点击路径直接打开。",
        )
        self.start_button.setEnabled(True)
        self.choose_button.setEnabled(True)
        self.thread = None
        self.worker = None

    def on_failed(self, message: str) -> None:
        self.status_label.setText("处理失败")
        self.start_button.setEnabled(True)
        self.choose_button.setEnabled(True)
        QMessageBox.critical(self, "处理失败", message)
        self.thread = None
        self.worker = None

    def open_path(self, path: Path | None) -> None:
        if path and path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_folder(self, path: Path | None) -> None:
        if path:
            folder = path if path.is_dir() else path.parent
            if folder.exists():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def open_input(self) -> None:
        self.open_path(self.input_pdf)

    def open_input_folder(self) -> None:
        self.open_folder(self.input_pdf)

    def open_color(self) -> None:
        self.open_path(self.result.color_pdf if self.result else None)

    def open_black(self) -> None:
        self.open_path(self.result.black_pdf if self.result else None)

    def open_output_folder(self) -> None:
        if self.result:
            self.open_folder(self.result.color_pdf)

    def apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget#root {
                background: #f4f7f6;
                color: #1f2a2e;
                font-family: "Microsoft YaHei UI", "Segoe UI";
                font-size: 14px;
            }
            QLabel#appTitle {
                font-size: 28px;
                font-weight: 800;
                color: #132023;
            }
            QLabel#appSubtitle, QLabel#smallText, QLabel#status {
                color: #607077;
            }
            QLabel#modeRule {
                color: #526166;
                font-size: 15px;
                line-height: 1.35;
                padding-top: 4px;
            }
            QFrame#dropZone {
                background: #ffffff;
                border: 2px dashed #7aa6a1;
                border-radius: 8px;
            }
            QFrame#dropZone[dragActive="true"] {
                background: #e8faf7;
                border: 3px solid #1e8a7a;
            }
            QLabel#dropTitle {
                color: #153f3a;
            }
            QLabel#dropSubtitle {
                color: #1e8a7a;
                font-size: 18px;
                font-weight: 700;
            }
            QLabel#dropHint {
                color: #738286;
                font-size: 13px;
            }
            QFrame#card {
                background: #ffffff;
                border: 1px solid #dbe5e3;
                border-radius: 8px;
            }
            QLabel#cardTitle {
                font-size: 16px;
                font-weight: 800;
                color: #172529;
            }
            QLabel#savings {
                font-size: 34px;
                font-weight: 900;
                color: #b53a2e;
            }
            QPushButton {
                border-radius: 6px;
                padding: 9px 14px;
                font-weight: 700;
            }
            QPushButton#primaryButton {
                background: #1e8a7a;
                color: white;
                border: 1px solid #1e8a7a;
            }
            QPushButton#primaryButton:disabled {
                background: #9fb8b5;
                border-color: #9fb8b5;
            }
            QPushButton#linkButton {
                background: #eef4f3;
                color: #176a5f;
                border: 1px solid #d2dfdd;
                min-width: 56px;
            }
            QLineEdit#pathField {
                background: #f8fbfa;
                border: 1px solid #dbe5e3;
                border-radius: 6px;
                padding: 8px 10px;
                color: #314044;
            }
            QLineEdit#pathField:hover {
                border-color: #1e8a7a;
                background: #f3fbf9;
            }
            QRadioButton {
                spacing: 8px;
                padding: 4px 0;
            }
            QProgressBar {
                background: #dfe8e6;
                border: none;
                border-radius: 6px;
                height: 16px;
                text-align: center;
                color: #1f2a2e;
            }
            QProgressBar::chunk {
                background: #d7634f;
                border-radius: 6px;
            }
            """
        )


def main() -> int:
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
