import sys
import os
import logging

# Подавление предупреждения libpng (настраивается до создания QApplication)
os.environ["QT_LOGGING_RULES"] = "qt.gui.imageio=false"

from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QPoint, QPropertyAnimation, QEasingCurve, QRect, QUrl
)
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLabel, QMessageBox, QPushButton
)
from PyQt6.QtGui import QIcon, QPainter, QBrush, QColor, QFont, QDesktopServices, QTextCursor

# Импорт действий из модуля actions
from actions import clear_temp, fix_internet, restart_sound, sfc_check, kill_hung_processes

ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")

# --- Цветовые константы ---
MAIN_BACKGROUND      = "#171a21"    # основной фон окна
BUTTON_COLOR         = "#1b2838"    # базовый цвет кнопок
BUTTON_HOVER         = "#3498db"    # hover-цвет для кнопок (используется в стилях, но теперь без анимации)
BUTTON_PRESSED       = "#1e3d6a"    # цвет при нажатии
TITLE_BAR_COLOR      = "#171a21"    # фон тайтл-бара
EXTRA_TEXT_COLOR     = "#3498db"    # цвет для текста "by scworch"

# --- Размеры ---
WINDOW_WIDTH           = 600
WINDOW_BASE_HEIGHT     = 400     # базовая высота окна
CONSOLE_EXPANDED_HEIGHT = 250     # высота консоли в развернутом состоянии
CONSOLE_COLLAPSED_HEIGHT = 40      # высота консоли при сворачивании (та же высота, что у кнопки toggle)

# Для кнопок мы будем использовать обычный QPushButton с заданным стильом.
# В стилевом описании hover-псевдокласс убран – эффект hover отсутствует.

BUTTON_STYLE = f"""
    QPushButton {{
        background-color: {BUTTON_COLOR};
        color: white;
        border: none;
        border-radius: 10px;
        font-size: 14px;
        padding: 5px 10px;
    }}
    QPushButton:pressed {{
        background-color: {BUTTON_PRESSED};
    }}
"""

# --- Поток для выполнения команд ---
class Worker(QThread):
    log_signal = pyqtSignal(str)

    def __init__(self, action_func, *args, **kwargs):
        super().__init__()
        self.action_func = action_func
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            self.action_func(self.log_signal, *self.args, **self.kwargs)
            self.log_signal.emit("Действие выполнено успешно.\n")
        except Exception as e:
            self.log_signal.emit(f"Ошибка: {e}\n")

# --- Кастомный тайтл-бар ---
class TitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.start = QPoint(0, 0)
        self.pressing = False
        self.setFixedHeight(40)
        # Задаём отступы: слева 10, справа 10, сверху/снизу 0
        self.setContentsMargins(10, 0, 10, 0)
        
        # Заголовок (шрифт 16)
        self.title_label = QLabel("FixPC")
        self.title_label.setStyleSheet("color: white;")
        self.title_label.setFont(QFont("Segoe UI", 16))
        
        # Дополнительный текст "by scworch" с нужным цветом
        self.extra_label = QLabel(
            '<a href="https://github.com/scworch" style="color: %s; text-decoration: none; font-weight: bold; font-size: 16px;">by scworch</a>' 
            % EXTRA_TEXT_COLOR
        )
        self.extra_label.setFont(QFont("Segoe UI", 16))
        self.extra_label.setOpenExternalLinks(True)
        
        # Кнопки minimize и close – простые QPushButton без hover эффекта.
        # Для minimize используем синий hover-цвет в оформлении кнопки (но без анимации):
        self.btn_minimize = QPushButton(self)
        self.btn_minimize.setFixedSize(50, 50)
        min_icon_path = os.path.join(ICON_DIR, "minimize.png")
        if os.path.exists(min_icon_path):
            self.btn_minimize.setIcon(QIcon(min_icon_path))
        else:
            self.btn_minimize.setText("_")
            self.btn_minimize.setFont(QFont("Segoe UI", 16))
        self.btn_minimize.setStyleSheet("background: none; border: none;")
        self.btn_minimize.clicked.connect(self.parent.showMinimized)
        
        # Для close – красный цвет для оформления (просто зададим нужный цвет в иконке или оставим текст)
        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(50, 50)
        close_icon_path = os.path.join(ICON_DIR, "close.png")
        if os.path.exists(close_icon_path):
            self.btn_close.setIcon(QIcon(close_icon_path))
        else:
            self.btn_close.setText("X")
            self.btn_close.setFont(QFont("Segoe UI", 16))
        self.btn_close.setStyleSheet("background: none; border: none;")
        self.btn_close.clicked.connect(self.parent.close)
        
        # Размещаем системные кнопки в отдельном layout с уменьшенным расстоянием
        sys_buttons_layout = QHBoxLayout()
        sys_buttons_layout.setContentsMargins(0, 0, 0, 0)
        sys_buttons_layout.setSpacing(5)
        sys_buttons_layout.addWidget(self.btn_minimize)
        sys_buttons_layout.addWidget(self.btn_close)
        
        # Основной layout тайтл-бара: сначала название и дополнительный текст, затем растягивающийся spacer и системные кнопки.
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(10)
        layout.addWidget(self.title_label)
        layout.addWidget(self.extra_label)
        layout.addStretch()
        layout.addLayout(sys_buttons_layout)
        self.setLayout(layout)
        self.setStyleSheet("background-color: %s;" % TITLE_BAR_COLOR)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start = event.globalPosition().toPoint()
            self.pressing = True

    def mouseMoveEvent(self, event):
        if self.pressing:
            self.parent.move(self.parent.pos() + event.globalPosition().toPoint() - self.start)
            self.start = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):
        self.pressing = False

# --- Главное окно ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.base_height = WINDOW_BASE_HEIGHT
        self.resize(WINDOW_WIDTH, self.base_height)
        # Флаг: консоль изначально свернута (высота 40)
        self.console_visible = False

        self.init_ui()

        if not os.path.exists("logs"):
            os.makedirs("logs")
        logging.basicConfig(
            filename=os.path.join("logs", "fixpc.log"),
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )

    def init_ui(self):
        # Центральный виджет с закругленным фоном
        self.central_widget = QWidget(self)
        self.central_widget.setObjectName("central_widget")
        self.central_widget.setStyleSheet(
            f"""
            #central_widget {{
                background-color: {MAIN_BACKGROUND};
                border-radius: 15px;
            }}
            """
        )
        self.setCentralWidget(self.central_widget)

        # Верхняя панель
        self.title_bar = TitleBar(self)

        # Кнопки действий – простые кнопки с заданным стилем
        self.btn_clear_temp = QPushButton("Очистить временные файлы")
        self.btn_fix_internet = QPushButton("Починить интернет-соединение")
        self.btn_restart_sound = QPushButton("Перезапустить звук")
        self.btn_sfc_check = QPushButton("Проверка системы")
        self.btn_kill_hung = QPushButton("Убить зависшие процессы")

        for btn in [self.btn_clear_temp, self.btn_fix_internet,
                    self.btn_restart_sound, self.btn_sfc_check, self.btn_kill_hung]:
            btn.setFixedHeight(40)
            btn.setStyleSheet(BUTTON_STYLE)

        self.btn_clear_temp.clicked.connect(self.on_clear_temp)
        self.btn_fix_internet.clicked.connect(lambda: self.start_worker(fix_internet.action))
        self.btn_restart_sound.clicked.connect(lambda: self.start_worker(restart_sound.action))
        self.btn_sfc_check.clicked.connect(lambda: self.start_worker(sfc_check.action))
        self.btn_kill_hung.clicked.connect(lambda: self.start_worker(kill_hung_processes.action))

        # Консоль (лог)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet(
            """
            background-color: #04090f;
            color: white;
            font-size: 13px;
            border: none;
            border-radius: 20px;
            padding: 5px;
            """
        )
        self.log_container = QWidget()
        self.log_layout = QVBoxLayout(self.log_container)
        self.log_layout.setContentsMargins(20, 0, 20, 20)
        self.log_layout.addWidget(self.log_text)
        # При старте консоль свернута – высота 40 пикселей
        self.log_container.setFixedHeight(CONSOLE_COLLAPSED_HEIGHT)

        # Кнопка для переключения консоли – обычная кнопка
        self.btn_toggle_console = QPushButton("")
        self.btn_toggle_console.setFixedSize(40, 40)
        console_icon_path = os.path.join(ICON_DIR, "console.png")
        if os.path.exists(console_icon_path):
            self.btn_toggle_console.setIcon(QIcon(console_icon_path))
        else:
            self.btn_toggle_console.setText("C")
            self.btn_toggle_console.setFont(QFont("Segoe UI", 16))
        # Стиль кнопки toggle без hover эффекта
        self.btn_toggle_console.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {BUTTON_COLOR};
                border-radius: 20px;
            }}
            QPushButton:pressed {{
                background-color: {BUTTON_PRESSED};
            }}
            """
        )
        self.btn_toggle_console.clicked.connect(self.toggle_console)

        # Основной layout центрального виджета
        main_layout = QVBoxLayout(self.central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        main_layout.addWidget(self.title_bar)

        buttons_container = QWidget()
        buttons_layout = QVBoxLayout(buttons_container)
        buttons_layout.setContentsMargins(20, 20, 20, 0)
        buttons_layout.setSpacing(15)
        buttons_layout.addWidget(self.btn_clear_temp)
        buttons_layout.addWidget(self.btn_fix_internet)
        buttons_layout.addWidget(self.btn_restart_sound)
        buttons_layout.addWidget(self.btn_sfc_check)
        buttons_layout.addWidget(self.btn_kill_hung)
        buttons_layout.addStretch()
        main_layout.addWidget(buttons_container)
        main_layout.addWidget(self.log_container)

        # Контейнер для кнопки консоли – остаётся неподвижным
        self.console_btn_container = QWidget(self.central_widget)
        self.console_btn_container.setGeometry(self.width() - 60, self.height() - 60, 40, 40)
        console_btn_layout = QVBoxLayout(self.console_btn_container)
        console_btn_layout.setContentsMargins(0, 0, 0, 0)
        console_btn_layout.addWidget(self.btn_toggle_console)
        self.console_btn_container.show()

    def on_clear_temp(self):
        reply = QMessageBox.question(
            self, 'Очистка корзины',
            "Вы уверены, что хотите очистить корзину?\nЭтот процесс выполнится только при подтверждении.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        clear_recycle_bin = (reply == QMessageBox.StandardButton.Yes)
        self.start_worker(clear_temp.action, clear_recycle_bin)

    def start_worker(self, action_func, *args, **kwargs):
        self.worker = Worker(action_func, *args, **kwargs)
        self.worker.log_signal.connect(self.update_log)
        self.worker.start()

    def update_log(self, message):
        self.log_text.append(message)
        # Прокручиваем к концу (используем QTextCursor.MoveOperation.End)
        self.log_text.moveCursor(QTextCursor.MoveOperation.End)
        logging.info(message.strip())

    def toggle_console(self):
        # При нажатии на кнопку консоли изменяем высоту окна и log_container
        current_geom = self.geometry()
        if not self.console_visible:
            new_height = self.base_height + CONSOLE_EXPANDED_HEIGHT
            new_log_height = CONSOLE_EXPANDED_HEIGHT
        else:
            new_height = self.base_height
            new_log_height = CONSOLE_COLLAPSED_HEIGHT

        # Анимация изменения высоты окна
        self.win_anim = QPropertyAnimation(self, b"geometry")
        self.win_anim.setDuration(400)
        self.win_anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        self.win_anim.setStartValue(current_geom)
        self.win_anim.setEndValue(QRect(current_geom.x(), current_geom.y(), current_geom.width(), new_height))
        self.win_anim.start()

        # Немедленно меняем высоту log_container (можно также анимировать, если нужно)
        self.log_container.setFixedHeight(new_log_height)

        self.console_visible = not self.console_visible

    def resizeEvent(self, event):
        self.console_btn_container.setGeometry(
            self.width() - 60, self.height() - 60, 40, 40
        )
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        brush = QBrush(QColor(MAIN_BACKGROUND))
        rect = self.rect()
        rect.adjust(0, 0, -1, -1)
        painter.setBrush(brush)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 15, 15)

def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
