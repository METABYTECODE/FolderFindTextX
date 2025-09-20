import os
import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QFileDialog, QListWidget, QListWidgetItem, 
                             QMessageBox, QProgressBar, QTextEdit, QSplitter,
                             QFrame, QSizePolicy)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QPalette, QColor
import subprocess
import threading

class FileSearchWorker(QThread):
    """Поток для поиска файлов"""
    progress_updated = pyqtSignal(int)
    file_found = pyqtSignal(str, str, int)  # путь, текст строки, номер строки
    search_finished = pyqtSignal()
    error_occurred = pyqtSignal(str)

    def __init__(self, directory, search_text):
        super().__init__()
        self.directory = directory
        self.search_text = search_text.lower()
        self._is_running = True

    def run(self):
        try:
            # Получаем список всех файлов
            all_files = []
            for root, dirs, files in os.walk(self.directory):
                for file in files:
                    file_path = os.path.join(root, file)
                    all_files.append(file_path)
            
            total_files = len(all_files)
            
            if total_files == 0:
                self.error_occurred.emit("В указанной директории нет файлов")
                return

            processed = 0
            for file_path in all_files:
                if not self._is_running:
                    return
                
                # Пропускаем директории (на всякий случай)
                if os.path.isdir(file_path):
                    continue
                    
                try:
                    # Пытаемся прочитать файл как текстовый
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        line_number = 0
                        for line in f:
                            line_number += 1
                            if self.search_text in line.lower():
                                self.file_found.emit(file_path, line.strip(), line_number)
                except (UnicodeDecodeError, PermissionError, OSError):
                    # Если файл бинарный или нет прав доступа, пропускаем его
                    continue
                except Exception as e:
                    # Другие ошибки - просто продолжаем
                    continue
                
                processed += 1
                progress = int((processed / total_files) * 100)
                self.progress_updated.emit(progress)

            self.search_finished.emit()

        except Exception as e:
            self.error_occurred.emit(str(e))

    def stop(self):
        self._is_running = False

class ModernFileSearchApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Folder Find Text X")
        self.setGeometry(100, 100, 1000, 700)
        self.setup_ui()
        self.apply_styles()
        
        self.search_thread = None
        self.current_results = []

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Заголовок
        title_label = QLabel("Folder Find Text X")
        title_label.setAlignment(Qt.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title_label.setFont(title_font)
        main_layout.addWidget(title_label)

        # Поля ввода
        input_layout = QHBoxLayout()
        
        # Поле директории
        dir_layout = QVBoxLayout()
        dir_layout.addWidget(QLabel("Директория:"))
        self.dir_input = QLineEdit()
        self.dir_input.setPlaceholderText("Выберите директорию для поиска...")
        dir_layout.addWidget(self.dir_input)
        
        # Кнопка выбора директории
        self.dir_button = QPushButton("Обзор...")
        self.dir_button.clicked.connect(self.select_directory)
        dir_layout.addWidget(self.dir_button)
        input_layout.addLayout(dir_layout)

        # Поле поиска
        search_layout = QVBoxLayout()
        search_layout.addWidget(QLabel("Текст для поиска:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Введите текст для поиска...")
        self.search_input.returnPressed.connect(self.start_search)
        search_layout.addWidget(self.search_input)
        input_layout.addLayout(search_layout)

        main_layout.addLayout(input_layout)

        # Кнопки управления
        button_layout = QHBoxLayout()
        
        self.search_button = QPushButton("Начать поиск")
        self.search_button.clicked.connect(self.start_search)
        self.search_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        
        self.stop_button = QPushButton("Остановить")
        self.stop_button.clicked.connect(self.stop_search)
        self.stop_button.setEnabled(False)
        
        button_layout.addWidget(self.search_button)
        button_layout.addWidget(self.stop_button)
        main_layout.addLayout(button_layout)

        # Прогресс бар
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

        # Разделитель
        splitter = QSplitter(Qt.Vertical)

        # Список результатов
        results_frame = QFrame()
        results_frame.setFrameStyle(QFrame.StyledPanel)
        results_layout = QVBoxLayout(results_frame)
        results_layout.addWidget(QLabel("Результаты поиска:"))
        
        self.results_list = QListWidget()
        self.results_list.itemDoubleClicked.connect(self.open_file_in_explorer)
        self.results_list.itemSelectionChanged.connect(self.show_result_details)
        results_layout.addWidget(self.results_list)
        
        splitter.addWidget(results_frame)

        # Детали результата
        details_frame = QFrame()
        details_frame.setFrameStyle(QFrame.StyledPanel)
        details_layout = QVBoxLayout(details_frame)
        details_layout.addWidget(QLabel("Детали:"))
        
        self.details_text = QTextEdit()
        self.details_text.setReadOnly(True)
        details_layout.addWidget(self.details_text)
        
        splitter.addWidget(details_frame)
        splitter.setSizes([400, 200])

        main_layout.addWidget(splitter)

        # Статус бар
        self.statusBar().showMessage("Готов к работе")

    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f0f0f0;
            }
            QLabel {
                color: #333333;
                font-weight: bold;
            }
            QLineEdit {
                padding: 8px;
                border: 2px solid #cccccc;
                border-radius: 5px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border-color: #4CAF50;
            }
            QPushButton {
                background-color: #007acc;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #005a9e;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
            QListWidget {
                border: 2px solid #cccccc;
                border-radius: 5px;
                background-color: white;
                alternate-background-color: #f8f8f8;
            }
            QListWidget::item:selected {
                background-color: #4CAF50;
                color: white;
            }
            QTextEdit {
                border: 2px solid #cccccc;
                border-radius: 5px;
                background-color: white;
                font-family: 'Courier New', monospace;
            }
            QProgressBar {
                border: 2px solid #cccccc;
                border-radius: 5px;
                text-align: center;
                background-color: white;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                width: 10px;
            }
        """)

    def select_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "Выберите директорию")
        if directory:
            self.dir_input.setText(directory)

    def start_search(self):
        directory = self.dir_input.text().strip()
        search_text = self.search_input.text().strip()

        if not directory or not os.path.isdir(directory):
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, выберите корректную директорию")
            return

        if not search_text:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, введите текст для поиска")
            return

        # Очищаем предыдущие результаты
        self.results_list.clear()
        self.details_text.clear()
        self.current_results = []
        
        # Показываем прогресс бар
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Меняем состояние кнопок
        self.search_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        
        self.statusBar().showMessage("Поиск...")

        # Запускаем поиск в отдельном потоке
        self.search_thread = FileSearchWorker(directory, search_text)
        self.search_thread.file_found.connect(self.add_result)
        self.search_thread.progress_updated.connect(self.update_progress)
        self.search_thread.search_finished.connect(self.search_finished)
        self.search_thread.error_occurred.connect(self.show_error)
        self.search_thread.start()

    def stop_search(self):
        if self.search_thread and self.search_thread.isRunning():
            self.search_thread.stop()
            self.search_thread.wait()
        self.search_finished()

    def add_result(self, file_path, line_text, line_number):
        # Сохраняем результат
        result = {
            'path': file_path,
            'line_text': line_text,
            'line_number': line_number
        }
        self.current_results.append(result)
        
        # Добавляем в список
        filename = os.path.basename(file_path)
        item_text = f"{filename} (строка {line_number})"
        item = QListWidgetItem(item_text)
        item.setData(Qt.UserRole, len(self.current_results) - 1)  # Сохраняем индекс
        self.results_list.addItem(item)

    def update_progress(self, value):
        self.progress_bar.setValue(value)

    def search_finished(self):
        self.progress_bar.setVisible(False)
        self.search_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        
        count = len(self.current_results)
        self.statusBar().showMessage(f"Поиск завершен. Найдено результатов: {count}")

    def show_error(self, error_message):
        QMessageBox.critical(self, "Ошибка", f"Произошла ошибка:\n{error_message}")
        self.search_finished()

    def show_result_details(self):
        current_item = self.results_list.currentItem()
        if current_item:
            index = current_item.data(Qt.UserRole)
            if 0 <= index < len(self.current_results):
                result = self.current_results[index]
                file_path = result['path']
                
                # Показываем детали в текстовом поле
                details = f"Файл: {file_path}\n"
                details += f"Строка {result['line_number']}: {result['line_text']}\n\n"
                details += f"Полный путь: {os.path.abspath(file_path)}"
                self.details_text.setPlainText(details)

    def open_file_in_explorer(self, item):
        index = item.data(Qt.UserRole)
        if 0 <= index < len(self.current_results):
            result = self.current_results[index]
            file_path = result['path']
            
            # Показываем детали в текстовом поле
            details = f"Файл: {file_path}\n"
            details += f"Строка {result['line_number']}: {result['line_text']}\n\n"
            details += f"Полный путь: {os.path.abspath(file_path)}"
            self.details_text.setPlainText(details)
            
            # Открываем проводник и выделяем файл
            try:
                if sys.platform == "win32":
                    subprocess.Popen(f'explorer /select,"{os.path.abspath(file_path)}"')
                elif sys.platform == "darwin":  # macOS
                    subprocess.Popen(["open", "-R", file_path])
                else:  # Linux
                    subprocess.Popen(["xdg-open", os.path.dirname(file_path)])
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", f"Не удалось открыть проводник: {str(e)}")

def main():
    app = QApplication(sys.argv)
    
    # Устанавливаем стиль приложения
    app.setStyle('Fusion')
    
    window = ModernFileSearchApp()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()