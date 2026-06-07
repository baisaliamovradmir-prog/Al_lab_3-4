import json
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QFont, QPixmap, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput

import sys
from typing import Any




class ZoomableLabel(QLabel):
    """QLabel с поддержкой масштабирования через Ctrl + колесо мыши"""
    def __init__(self):
        super().__init__()
        self.original_pixmap = None
        self.zoom_level = 1.0
        self.min_zoom = 0.1
        self.max_zoom = 5.0

    def set_pixmap_original(self, pixmap: QPixmap) -> None:
        """Устанавливает исходный pixmap и сохраняет копию"""
        self.original_pixmap = pixmap
        self.zoom_level = 1.0
        self.update_display()

    def update_display(self) -> None:
        """Обновляет отображение pixmap с учетом масштаба"""
        if self.original_pixmap is None:
            return

        new_size = self.original_pixmap.size() * self.zoom_level
        scaled_pixmap = self.original_pixmap.scaledToWidth(
            int(new_size.width()),
            Qt.TransformationMode.SmoothTransformation
        )
        super().setPixmap(scaled_pixmap)

    def wheelEvent(self, event):
        """Обработка события колеса мыши для масштабирования"""
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.zoom_level *= 1.1
            else:
                self.zoom_level /= 1.1
            self.zoom_level = max(self.min_zoom, min(self.max_zoom, self.zoom_level))
            self.update_display()
        else:
            super().wheelEvent(event)


class ExpertSystemWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # Имя стартового узла должно совпадать с ключом в JSON
        self.START_NODE: str = "q_1"

        self.setWindowTitle("Manga Advisor")
        self.setMinimumSize(1000, 800)

        self.base_dir = Path(__file__).resolve().parent
        icon_path = self.base_dir / "images" / "0.jpg"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.data_path = self.base_dir / "expert_system.json"

        (
            self.ui_text,
            self.questions_text,
            self.logic_rules,
            self.snake_categories,
            self.category_meta,
            self.result_meta,
        ) = self._load_knowledge_base()

        self.answers: dict[str, str] = {}
        self.log = []
        self.current_node = self.START_NODE

        self.setWindowTitle(self.ui_text.get("system_title", "Экспертная система"))

        # Инициализация медиа-плеера
        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        self.menu_panel = QVBoxLayout()
        self.btn_quiz_start = QPushButton(self.ui_text.get("start_button", "🔍 Диагностика"))
        self.btn_tree_full = QPushButton(self.ui_text.get("tree_button", "🌲 Полное Дерево решений"))
        self.btn_music_pause = QPushButton(self.ui_text.get("pause_button", "⏸️ Пауза музыки"))
        self.btn_close = QPushButton(self.ui_text.get("exit_button", "❌ Выход"))

        for button in [self.btn_quiz_start, self.btn_tree_full, self.btn_music_pause, self.btn_close]:
            button.setFixedHeight(55)
            self.menu_panel.addWidget(button)
        self.menu_panel.addStretch()
        self.main_layout.addLayout(self.menu_panel, 1)

        self.stack = QStackedWidget()
        self.main_layout.addWidget(self.stack, 4)

        self.init_quiz_ui()
        self.init_tree_ui()
        self.init_res_ui()

        self.btn_quiz_start.clicked.connect(self.start_or_restart_quiz)
        self.btn_tree_full.clicked.connect(self.render_complete_tree)
        self.btn_music_pause.clicked.connect(self.toggle_music_pause)
        self.btn_close.clicked.connect(self.close)

        # Проигрывать музыку при запуске
        self._play_music("music/0.mp3")

    def _load_knowledge_base(self) -> tuple[dict[str, Any], dict[str, str], dict[str, dict[str, str]], dict[str, Any], dict[str, Any], dict[str, Any]]:
        if not self.data_path.exists():
            print(f"Ошибка: Файл {self.data_path} не найден!")
            sys.exit(1)

        with self.data_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        ui_text = data.get("ui", {})
        if not isinstance(ui_text, dict):
            ui_text = {}

        questions_text = data.get("questions_text", {})
        if not isinstance(questions_text, dict):
            questions_text = {}

        if "logic_rules" in data and isinstance(data["logic_rules"], dict):
            logic_rules = data["logic_rules"]
        else:
            reserved_keys = {"ui", "questions_text", "result_meta", "category_meta", "snake_categories", "logic_rules"}
            logic_rules = {}
            for key, value in data.items():
                if isinstance(key, str) and key.startswith("q_") and key not in reserved_keys and isinstance(value, dict):
                    logic_rules[key] = value

        snake_categories = data.get("snake_categories", {})
        if not isinstance(snake_categories, dict):
            snake_categories = {}

        category_meta = data.get("category_meta", {})
        if not isinstance(category_meta, dict):
            category_meta = {}

        result_meta = data.get("result_meta", {})
        if not isinstance(result_meta, dict):
            result_meta = {}

        return (
            ui_text,
            questions_text,
            logic_rules,
            snake_categories,
            category_meta,
            result_meta,
        )

    def _play_music(self, music_path: str) -> None:
        """Проигрывает музыку по указанному пути"""
        if not music_path:
            return

        full_path = self.base_dir / music_path
        if full_path.exists():
            current_source = self.media_player.source() # Проверяем, не играет ли уже эта же музыка

            if current_source == QUrl.fromLocalFile(str(full_path)) and self.media_player.isPlaying():
                return  # Музыка уже играет, не перезапускаем

            self.media_player.setSource(QUrl.fromLocalFile(str(full_path)))
            self.media_player.play()
        else:
            print(f"Музыкальный файл не найден: {music_path}")

    def toggle_music_pause(self) -> None:
        """Включает или выключает музыку"""
        if self.media_player.isPlaying():
            self.media_player.pause()
        else:
            self.media_player.play()

    def _result_display_name(self, result_text: str) -> str:
        result_info = self.result_meta.get(result_text, {})
        return result_info.get("title") or result_text

    def _build_path_rules_text(self, result_text: str) -> str:
        """Реконструирует логическую цепочку от начала до результата"""
        path: list[tuple[str, str]] = []
        node_id: str = self.START_NODE

        # Проходим по сохраненным ответам, чтобы восстановить путь
        while node_id in self.questions_text:
            answer = self.answers.get(node_id)
            if not isinstance(answer, str) or not answer:
                break
            path.append((str(node_id), str(answer)))
            next_step = self.logic_rules.get(node_id, {}).get(answer)
            if isinstance(next_step, str) and next_step in self.questions_text:
                node_id = next_step
            else:
                break

        lines = ["Логическое обоснование:", f"Условий пройдено: {len(path)}", ""]
        for index, (question_id, answer) in enumerate(path):
            q_text = self.questions_text[question_id]
            prefix = "ЕСЛИ" if index == 0 else "И"
            lines.append(f'{prefix} "{q_text}" = "{answer}"')

        lines.append("")
        lines.append(f"ТО {self._result_display_name(result_text)}")
        return "\n".join(lines)

    def _category_for_result(self, result_text: str) -> str:
        for cat, snakes in self.snake_categories.items():
            if result_text in snakes:
                return cat
        return "Разное"

    def _category_color(self, category: str) -> str:
        return self.category_meta.get(category, {}).get("color", "#FFFFFF")

    def _category_annotation(self, category: str) -> str:
        return self.category_meta.get(category, {}).get("annotation", "")

    def init_quiz_ui(self):
        self.page_q = QWidget()
        layout = QVBoxLayout(self.page_q)
        self.q_label = QLabel("Нажми позя~зя 'Найти мангу', ~мяю")
        self.q_label.setFont(QFont("Segoe UI", 16))
        self.q_label.setWordWrap(True)
        self.q_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.clicker_clicks = 0
        self.clicker_label = QLabel()
        self.clicker_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Безопасная загрузка стартового изображения
        clicker_pixmap = QPixmap(str(self.base_dir / "images" / "0.jpg"))
        if not clicker_pixmap.isNull():
            self.clicker_label.setPixmap(clicker_pixmap.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.clicker_label.setText("Manga Advisor")

        self.clicker_counter = QLabel("")
        self.clicker_counter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clicker_counter.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        self.clicker_counter.hide()

        def on_clicker_press(event):
            """Пасхалка"""
            if event.button() == Qt.MouseButton.LeftButton:
                self.clicker_clicks += 1 + self.clicker_clicks // 20
                # Бонус: за каждые 20 кликов добавляем +1 к счётчику
                bonus = self.clicker_clicks // 20
                total_score = self.clicker_clicks + bonus
                self.clicker_counter.setText(f"Интерес: {total_score} (Бонус: +{bonus})")
                self.clicker_counter.show()

        self.clicker_label.mousePressEvent = on_clicker_press

        self.answers_layout = QVBoxLayout()

        layout.addStretch()
        layout.addWidget(self.q_label)
        layout.addSpacing(15)
        layout.addWidget(self.clicker_label)
        layout.addWidget(self.clicker_counter)
        layout.addSpacing(15)
        layout.addLayout(self.answers_layout)
        layout.addStretch()
        self.stack.addWidget(self.page_q)

    def init_tree_ui(self):
        self.page_t = QWidget()
        layout = QVBoxLayout(self.page_t)
        self.scroll = QScrollArea()
        self.tree_display = ZoomableLabel()
        self.tree_display.setText("Схема базы знаний")
        self.tree_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.tree_display)
        layout.addWidget(QLabel("Визуализация структуры (Ctrl + колесо мыши для масштабирования):"))
        layout.addWidget(self.scroll)
        self.stack.addWidget(self.page_t)

    def init_res_ui(self):
        self.page_r = QWidget()
        layout = QVBoxLayout(self.page_r)

        result_box = QWidget()
        result_layout = QVBoxLayout(result_box)

        self.res_title_label = QLabel(self.ui_text.get("result_title", "Результат:"))
        self.res_title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.res_title_label.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))

        self.res_name_label = QLabel("")
        self.res_name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.res_name_label.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        self.res_name_label.setWordWrap(True)

        result_layout.addWidget(self.res_title_label)
        result_layout.addWidget(self.res_name_label)

        self.rules_view = QTextEdit()
        self.rules_view.setReadOnly(True)
        self.rules_view.setStyleSheet("background: #262626; color: #F2F2F2; border: none;")

        self.rules_frame = QFrame()
        self.rules_frame.setStyleSheet("QFrame { background: #262626; border: 1px solid #555; border-radius: 10px; }")
        self.rules_frame.setFixedSize(400, 250)
        rules_layout = QVBoxLayout(self.rules_frame)
        rules_layout.addWidget(self.rules_view)

        self.annotation_label = QLabel("")
        self.annotation_label.setFont(QFont("Segoe UI", 14))
        self.annotation_label.setWordWrap(True)

        self.annotation_scroll = QScrollArea()
        self.annotation_scroll.setWidgetResizable(True)
        self.annotation_scroll.setWidget(self.annotation_label)
        self.annotation_scroll.setMinimumHeight(150)

        self.result_image_label = QLabel("Нет фото")
        self.result_image_label.setFixedSize(360, 202)
        self.result_image_label.setScaledContents(True)
        self.result_image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.result_image_label.setStyleSheet("border: 1px solid #333; border-radius: 5px;")

        top_row = QHBoxLayout()
        top_row.addWidget(self.rules_frame)
        top_row.addWidget(self.result_image_label)

        layout.addWidget(result_box)
        layout.addLayout(top_row)
        layout.addWidget(QLabel("<b>Описание:</b>"))
        layout.addWidget(self.annotation_scroll)

        self.stack.addWidget(self.page_r)

    def start_or_restart_quiz(self):
        self.answers = {}
        self.log = []
        self.current_node = self.START_NODE
        self.clicker_label.hide()
        self.clicker_counter.hide()
        self.update_question()
        self.stack.setCurrentIndex(0)
        self._play_music("music/0.mp3")# Вернуть стартовую музыку при переходе на гл экран

    def update_question(self):
        if self.current_node in self.questions_text:
            self.q_label.setText(self.questions_text[self.current_node])

            while self.answers_layout.count():
                child = self.answers_layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()

            options = self.logic_rules.get(self.current_node, {})
            for option in options.keys():
                btn = QPushButton(option)
                btn.setFixedHeight(65)
                btn.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
                btn.clicked.connect(lambda checked, ans=option: self.process_answer(ans))
                self.answers_layout.addWidget(btn)

    def process_answer(self, ans):
        q_text = self.questions_text[self.current_node]

        self.answers[self.current_node] = ans

        next_step = self.logic_rules[self.current_node].get(ans)

        if next_step in self.questions_text:
            self.current_node = next_step
            self.update_question()
        else:
            self.show_final_result(next_step)

    def show_final_result(self, result_text):
        if not result_text:
            result_text = "К сожалению, ничего не найдено"

        category = self._category_for_result(result_text)
        category_annotation = self._category_annotation(category)
        result_info = self.result_meta.get(result_text, {})
        result_title = self._result_display_name(result_text)

        self.res_name_label.setText(result_title)
        self.res_name_label.setStyleSheet(f"color: {self._category_color(category)};")

        # Формирование аннотации
        annotation_text = result_info.get("annotation") or result_info.get("description")
        if not annotation_text:
            annotation_text = self.ui_text.get("result_annotation_template", "").format(
                result=result_title, category=category, category_annotation=category_annotation
            )

        self.annotation_label.setText(annotation_text)
        self.rules_view.setPlainText(self._build_path_rules_text(result_title))

        # Загрузка изображения результата
        image_ref = result_info.get("image", "")
        self._set_result_image(image_ref)

        # Проигрывание музыки результата
        music_ref = result_info.get("music", "")
        self._play_music(music_ref)

        self.stack.setCurrentIndex(2)

    def _set_result_image(self, image_ref: str) -> None:
        self.result_image_label.clear()
        if not image_ref:
            self.result_image_label.setText("Изображение\nотсутствует")
            return

        image_path = self.base_dir / image_ref
        if image_path.exists():
            pixmap = QPixmap(str(image_path))
            if not pixmap.isNull():
                self.result_image_label.setPixmap(pixmap)
                return

        self.result_image_label.setText(f"Файл не найден:\n{image_ref}")

    def render_complete_tree(self):
        """Загрузить дерево"""
        self.stack.setCurrentIndex(1)
        cache_dir = self.base_dir / "cache"
        tree_image_path = cache_dir / "expert_system_tree.png"

        pixmap = QPixmap(str(tree_image_path))
        self.tree_display.set_pixmap_original(pixmap)


def run_app() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = ExpertSystemWindow()
    window.show()
    return app.exec()