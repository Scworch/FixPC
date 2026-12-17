import ctypes
import logging
import os
import subprocess
import sys

os.environ["QT_LOGGING_RULES"] = "qt.gui.imageio=false"

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    QThread,
    pyqtSignal,
)
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QMainWindow,
)

from actions import clear_temp, fix_internet, kill_hung_processes, restart_sound, sfc_check

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(APP_DIR, "icons")
APP_ICON_PATH = os.path.join(ICON_DIR, "fixpc.ico")

MAIN_BACKGROUND = "#202124"
SURFACE_COLOR = "#292B2F"
BUTTON_COLOR = "#34373C"
BUTTON_HOVER = "#41454B"
BUTTON_PRESSED = "#4B5057"
TEXT_COLOR = "#F1F2F3"
MUTED_TEXT_COLOR = "#AEB3BA"
SUBTLE_BORDER = "#41454B"

WINDOW_WIDTH = 660
WINDOW_BASE_HEIGHT = 610
CONSOLE_EXPANDED_HEIGHT = 220

BUTTON_STYLE = f"""
    QPushButton {{
        background-color: {BUTTON_COLOR};
        color: {TEXT_COLOR};
        border: 1px solid {SUBTLE_BORDER};
        border-radius: 8px;
        font-size: 13px;
        font-weight: 500;
        text-align: left;
        padding: 0 14px;
    }}
    QPushButton:hover {{
        background-color: {BUTTON_HOVER};
        border-color: #5A5F66;
    }}
    QPushButton:focus {{
        border: 1px solid #C2C6CC;
    }}
    QPushButton:pressed {{
        background-color: {BUTTON_PRESSED};
    }}
    QPushButton:disabled {{
        color: #777C83;
        background-color: #2B2E32;
        border-color: #36393E;
    }}
"""


def format_bytes(size):
    units = ("Б", "КБ", "МБ", "ГБ", "ТБ")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.0f} {unit}" if unit == "Б" else f"{value:.1f} {unit}"
        value /= 1024


def is_running_as_admin():
    return os.name == "nt" and bool(ctypes.windll.shell32.IsUserAnAdmin())


def build_elevation_parameters(script_path, arguments):
    return subprocess.list2cmdline([os.path.abspath(script_path), *arguments])


def relaunch_as_admin():
    parameters = build_elevation_parameters(__file__, sys.argv[1:])
    shell_execute = ctypes.windll.shell32.ShellExecuteW
    shell_execute.argtypes = (
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_int,
    )
    shell_execute.restype = ctypes.c_void_p
    result = shell_execute(
        None,
        "runas",
        sys.executable,
        parameters,
        APP_DIR,
        1,
    )

    if result and result > 32:
        return True

    if result == 1223:
        logging.info("Administrator elevation was cancelled by the user.")
        return False

    message = (
        "FixPC could not restart with administrator rights. "
        f"Windows error: {result or 'unknown'}."
    )
    ctypes.windll.user32.MessageBoxW(None, message, "FixPC", 0x10)
    logging.error(message)
    return False


class Worker(QThread):
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(object)
    result_signal = pyqtSignal(object)

    def __init__(self, action_func, *args, with_progress=False, **kwargs):
        super().__init__()
        self.action_func = action_func
        self.args = args
        self.kwargs = kwargs
        self.with_progress = with_progress

    def run(self):
        try:
            if self.with_progress:
                result = self.action_func(
                    self.log_signal,
                    *self.args,
                    progress_callback=self.progress_signal.emit,
                    **self.kwargs,
                )
            else:
                result = self.action_func(self.log_signal, *self.args, **self.kwargs)
            self.result_signal.emit({"success": True, "result": result})
        except Exception as error:
            self.log_signal.emit(f"Ошибка: {error}\n")
            self.result_signal.emit({"success": False, "error": str(error)})


class TitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.window = parent
        self.drag_origin = QPoint()
        self.dragging = False
        self.setFixedHeight(46)
        self.setContentsMargins(18, 0, 12, 0)

        self.title_label = QLabel("FixPC")
        self.title_label.setStyleSheet(f"color: {TEXT_COLOR};")
        self.title_label.setFont(QFont("Segoe UI", 15, QFont.Weight.DemiBold))

        self.author_link = QLabel(
            '<a href="https://github.com/scworch" '
            f'style="color: {MUTED_TEXT_COLOR}; text-decoration: none;">by scworch</a>'
        )
        self.author_link.setFont(QFont("Segoe UI", 12))
        self.author_link.setOpenExternalLinks(True)

        self.btn_minimize = self._system_button(
            "minimize.png", "_", self.window.showMinimized
        )
        self.btn_close = self._system_button("close.png", "×", self.window.close)

        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(4)
        buttons_layout.addWidget(self.btn_minimize)
        buttons_layout.addWidget(self.btn_close)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self.title_label)
        layout.addWidget(self.author_link)
        layout.addStretch()
        layout.addLayout(buttons_layout)
        self.setStyleSheet(f"background-color: {MAIN_BACKGROUND};")

    @staticmethod
    def _system_button(icon_name, fallback_text, callback):
        button = QPushButton()
        button.setFixedSize(34, 34)
        icon_path = os.path.join(ICON_DIR, icon_name)
        if os.path.exists(icon_path):
            button.setIcon(QIcon(icon_path))
        else:
            button.setText(fallback_text)
        button.setStyleSheet(
            f"""
            QPushButton {{
                color: {MUTED_TEXT_COLOR};
                background: transparent;
                border: none;
                border-radius: 6px;
                font-size: 16px;
            }}
            QPushButton:hover {{ background-color: {BUTTON_COLOR}; }}
            """
        )
        button.clicked.connect(callback)
        return button

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint()
            self.dragging = True

    def mouseMoveEvent(self, event):
        if self.dragging:
            current = event.globalPosition().toPoint()
            self.window.move(self.window.pos() + current - self.drag_origin)
            self.drag_origin = current

    def mouseReleaseEvent(self, event):
        self.dragging = False


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.base_height = WINDOW_BASE_HEIGHT
        self.console_visible = False
        self.worker = None
        self.action_buttons = []
        self.resize(WINDOW_WIDTH, self.base_height)

        self.init_ui()

        log_dir = os.path.join(APP_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        logging.basicConfig(
            filename=os.path.join(log_dir, "fixpc.log"),
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
        )

    def init_ui(self):
        self.central_widget = QWidget(self)
        self.central_widget.setObjectName("central_widget")
        self.central_widget.setStyleSheet(
            f"""
            #central_widget {{
                background-color: {MAIN_BACKGROUND};
                border-radius: 14px;
            }}
            """
        )
        self.setCentralWidget(self.central_widget)

        self.title_bar = TitleBar(self)
        bytes_column, self.bytes_value = self._metric("Размер удалённых файлов", "0 Б")
        items_column, self.items_value = self._metric("Удалено элементов", "0")
        skipped_column, self.skipped_value = self._metric("Пропущено", "0")

        heading = QLabel("Обслуживание Windows")
        heading.setFont(QFont("Segoe UI", 16, QFont.Weight.DemiBold))
        heading.setStyleSheet(f"color: {TEXT_COLOR};")

        self.admin_status = QLabel()
        self.admin_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.admin_status.setFixedHeight(28)
        self.admin_status.setStyleSheet(
            f"""
            color: {MUTED_TEXT_COLOR};
            background-color: {BUTTON_COLOR};
            border: 1px solid {SUBTLE_BORDER};
            border-radius: 7px;
            padding: 0 10px;
            font-size: 11px;
            """
        )
        if is_running_as_admin():
            self.admin_status.setText("Запуск от администратора")
            self.admin_status.setToolTip("Системные действия запущены с повышенными правами.")
        else:
            self.admin_status.setText("Обычный запуск")
            self.admin_status.setToolTip(
                "Для DISM и некоторых системных папок запустите FixPC от администратора."
            )

        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 0, 0, 0)
        heading_row.addWidget(heading)
        heading_row.addStretch()
        heading_row.addWidget(self.admin_status)

        summary_panel = QFrame()
        summary_panel.setObjectName("summary_panel")
        summary_panel.setFixedHeight(104)
        summary_panel.setStyleSheet(
            f"""
            QFrame#summary_panel {{
                background-color: {SURFACE_COLOR};
                border: 1px solid {SUBTLE_BORDER};
                border-radius: 9px;
            }}
            """
        )
        summary_layout = QHBoxLayout(summary_panel)
        summary_layout.setContentsMargins(16, 11, 16, 9)
        summary_layout.setSpacing(0)
        for index, metric_column in enumerate(
            (bytes_column, items_column, skipped_column)
        ):
            summary_layout.addWidget(metric_column, 1)
            if index < 2:
                divider = QFrame()
                divider.setFrameShape(QFrame.Shape.VLine)
                divider.setStyleSheet(f"color: {SUBTLE_BORDER};")
                summary_layout.addWidget(divider)

        summary_hint = QLabel(
            "Сумма размеров успешно удалённых файлов; результат DISM виден в журнале."
        )
        summary_hint.setStyleSheet(f"color: {MUTED_TEXT_COLOR}; font-size: 10px;")

        actions_heading = QLabel("Действия")
        actions_heading.setStyleSheet(
            f"color: {MUTED_TEXT_COLOR}; font-size: 12px; font-weight: 600;"
        )

        self.btn_clear_temp = QPushButton("Очистить временные файлы")
        self.btn_fix_internet = QPushButton("Сбросить настройки сети")
        self.btn_restart_sound = QPushButton("Перезапустить звук")
        self.btn_sfc_check = QPushButton("Проверить и восстановить Windows")
        self.btn_kill_hung = QPushButton("Завершить зависшие процессы")
        self.action_buttons = [
            self.btn_clear_temp,
            self.btn_fix_internet,
            self.btn_restart_sound,
            self.btn_sfc_check,
            self.btn_kill_hung,
        ]
        tooltips = (
            "Удаляет содержимое временных папок и запускает обслуживание компонентов Windows.",
            "Сбрасывает сетевой стек, DNS и прокси.",
            "Перезапускает системную службу звука.",
            "Запускает DISM и SFC для проверки и восстановления системных файлов.",
            "Принудительно завершает процессы, отмеченные Windows как не отвечающие.",
        )
        actions_layout = QVBoxLayout()
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(8)
        for button, tooltip in zip(self.action_buttons, tooltips):
            button.setFixedHeight(42)
            button.setStyleSheet(BUTTON_STYLE)
            button.setToolTip(tooltip)
            actions_layout.addWidget(button)

        self.btn_clear_temp.clicked.connect(self.on_clear_temp)
        self.btn_fix_internet.clicked.connect(
            lambda: self.start_worker(
                fix_internet.action, action_name="Сброс сетевых настроек"
            )
        )
        self.btn_restart_sound.clicked.connect(
            lambda: self.start_worker(
                restart_sound.action, action_name="Перезапуск звука"
            )
        )
        self.btn_sfc_check.clicked.connect(
            lambda: self.start_worker(
                sfc_check.action, action_name="Проверка системных файлов"
            )
        )
        self.btn_kill_hung.clicked.connect(
            lambda: self.start_worker(
                kill_hung_processes.action, action_name="Завершение зависших процессов"
            )
        )

        self.status_label = QLabel("Готово")
        self.status_label.setStyleSheet(f"color: {MUTED_TEXT_COLOR}; font-size: 12px;")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedSize(96, 7)
        self.progress_bar.setStyleSheet(
            f"""
            QProgressBar {{
                background-color: {BUTTON_COLOR};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: #B8BDC4;
                border-radius: 3px;
            }}
            """
        )
        self.progress_bar.hide()
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()
        status_layout.addWidget(self.progress_bar)

        self.btn_toggle_console = QPushButton("Показать журнал")
        self.btn_toggle_console.setFixedHeight(26)
        self.btn_toggle_console.setStyleSheet(
            f"""
            QPushButton {{
                color: {MUTED_TEXT_COLOR};
                background: transparent;
                border: none;
                text-align: right;
                font-size: 11px;
            }}
            QPushButton:hover {{ color: {TEXT_COLOR}; }}
            """
        )
        self.btn_toggle_console.clicked.connect(self.toggle_console)

        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.document().setMaximumBlockCount(4000)
        self.log_text.setStyleSheet(
            f"""
            QPlainTextEdit {{
                background-color: #18191B;
                color: #D0D3D7;
                border: 1px solid {SUBTLE_BORDER};
                border-radius: 8px;
                padding: 8px;
                font-family: Consolas;
                font-size: 11px;
                selection-background-color: #62676E;
            }}
            """
        )
        self.log_container = QWidget()
        self.log_layout = QVBoxLayout(self.log_container)
        self.log_layout.setContentsMargins(20, 0, 20, 12)
        self.log_layout.addWidget(self.log_text)
        self.log_container.setFixedHeight(0)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(22, 12, 22, 8)
        body_layout.setSpacing(8)
        body_layout.addLayout(heading_row)
        body_layout.addWidget(summary_panel)
        body_layout.addWidget(summary_hint)
        body_layout.addWidget(actions_heading)
        body_layout.addLayout(actions_layout)
        body_layout.addStretch()
        body_layout.addLayout(status_layout)
        body_layout.addWidget(self.btn_toggle_console)

        main_layout = QVBoxLayout(self.central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        main_layout.addWidget(self.title_bar)
        main_layout.addWidget(body, 1)
        main_layout.addWidget(self.log_container)

    def _metric(self, title, initial_value):
        column = QWidget()
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {MUTED_TEXT_COLOR}; font-size: 10px;")
        value_label = QLabel(initial_value)
        value_label.setFont(QFont("Segoe UI", 17, QFont.Weight.DemiBold))
        value_label.setStyleSheet(f"color: {TEXT_COLOR};")
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        return column, value_label

    def on_clear_temp(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Очистка временных файлов")
        dialog.setText("Очистить корзину вместе с временными файлами?")
        dialog.setInformativeText(
            "Если пропустить, будут удалены временные файлы и запущено обслуживание Windows."
        )
        clear_button = dialog.addButton(
            "Очистить корзину", QMessageBox.ButtonRole.AcceptRole
        )
        keep_button = dialog.addButton(
            "Оставить корзину", QMessageBox.ButtonRole.RejectRole
        )
        dialog.setDefaultButton(keep_button)
        dialog.exec()
        clear_recycle_bin = dialog.clickedButton() is clear_button
        self.update_cleanup_metrics(
            {"bytes": 0, "files": 0, "folders": 0, "skipped": 0, "command_failures": 0}
        )
        self.start_worker(
            clear_temp.action,
            clear_recycle_bin,
            action_name="Очистка временных файлов",
            with_progress=True,
        )

    def start_worker(self, action_func, *args, action_name, with_progress=False, **kwargs):
        if self.worker and self.worker.isRunning():
            return

        self.status_label.setText(f"Выполняется: {action_name}")
        self.status_label.setStyleSheet(f"color: {TEXT_COLOR}; font-size: 12px;")
        self.progress_bar.show()
        for button in self.action_buttons:
            button.setEnabled(False)

        self.worker = Worker(
            action_func, *args, with_progress=with_progress, **kwargs
        )
        self.worker.log_signal.connect(self.update_log)
        self.worker.progress_signal.connect(self.update_cleanup_metrics)
        self.worker.result_signal.connect(self.on_worker_result)
        self.worker.finished.connect(self.on_worker_thread_finished)
        self.worker.start()

    def update_cleanup_metrics(self, summary):
        self.bytes_value.setText(format_bytes(summary.get("bytes", 0)))
        self.items_value.setText(
            str(summary.get("files", 0) + summary.get("folders", 0))
        )
        self.skipped_value.setText(
            str(summary.get("skipped", 0) + summary.get("command_failures", 0))
        )

    def on_worker_result(self, result):
        if not result["success"]:
            self.status_label.setText("Ошибка. Откройте журнал.")
            self.status_label.setStyleSheet("color: #C9A6A6; font-size: 12px;")
            return

        summary = result["result"]
        if isinstance(summary, dict) and "bytes" in summary:
            self.update_cleanup_metrics(summary)
            if summary["command_failures"]:
                status = "Очистка завершена с ошибками — см. журнал"
                color = "#C9A6A6"
            elif summary["skipped"]:
                status = "Очистка завершена; часть элементов пропущена"
                color = MUTED_TEXT_COLOR
            else:
                status = "Очистка завершена"
                color = MUTED_TEXT_COLOR
        else:
            status = "Действие завершено"
            color = MUTED_TEXT_COLOR
        self.status_label.setText(status)
        self.status_label.setStyleSheet(f"color: {color}; font-size: 12px;")

    def on_worker_thread_finished(self):
        self.progress_bar.hide()
        for button in self.action_buttons:
            button.setEnabled(True)
        if self.worker:
            self.worker.deleteLater()
            self.worker = None

    def update_log(self, message):
        self.log_text.appendPlainText(message.rstrip("\n"))
        self.log_text.moveCursor(QTextCursor.MoveOperation.End)
        logging.info(message.strip())

    def toggle_console(self):
        current_geometry = self.geometry()
        new_height = (
            self.base_height + CONSOLE_EXPANDED_HEIGHT
            if not self.console_visible
            else self.base_height
        )
        self.log_container.setFixedHeight(
            CONSOLE_EXPANDED_HEIGHT if not self.console_visible else 0
        )
        self.btn_toggle_console.setText(
            "Скрыть журнал" if not self.console_visible else "Показать журнал"
        )

        self.window_animation = QPropertyAnimation(self, b"geometry")
        self.window_animation.setDuration(220)
        self.window_animation.setEasingCurve(QEasingCurve.Type.OutQuad)
        self.window_animation.setStartValue(current_geometry)
        self.window_animation.setEndValue(
            QRect(
                current_geometry.x(),
                current_geometry.y(),
                current_geometry.width(),
                new_height,
            )
        )
        self.window_animation.start()
        self.console_visible = not self.console_visible

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QBrush(QColor(MAIN_BACKGROUND)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 14, 14)


def main():
    if not is_running_as_admin():
        relaunch_as_admin()
        return

    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    app.setWindowIcon(QIcon(APP_ICON_PATH))
    window = MainWindow()
    window.setWindowIcon(QIcon(APP_ICON_PATH))
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
