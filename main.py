import os
import sys
import re
import subprocess
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QHBoxLayout, QPushButton, QComboBox, QLabel, 
                               QLineEdit, QFileDialog, QProgressBar, QListWidget, 
                               QMessageBox, QSizePolicy)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent

# --- Caminho Relativo do FFmpeg ---
import sys
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FFMPEG_PATH = os.path.join(BASE_DIR, "ffmpeg", "bin", "ffmpeg.exe")

# --- Tema Escuro Moderno em QSS ---
DARK_QSS = """
QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
}
QMainWindow {
    background-color: #11111b;
}
QGroupBox {
    border: 1px solid #313244;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 16px;
    font-weight: bold;
    color: #89b4fa;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 15px;
    padding: 0 5px;
}
QPushButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 6px;
    padding: 10px 20px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #b4d0fb;
}
QPushButton:pressed {
    background-color: #74c7ec;
}
QPushButton:disabled {
    background-color: #45475a;
    color: #6c7086;
}
#btnClear, #btnFolder {
    background-color: #313244;
    color: #cdd6f4;
}
#btnClear:hover, #btnFolder:hover {
    background-color: #45475a;
}
#btnConvert {
    background-color: #a6e3a1;
    color: #1e1e2e;
    font-size: 15px;
    padding: 12px;
}
#btnConvert:hover {
    background-color: #94e2d5;
}
#btnConvert:disabled {
    background-color: #45475a;
    color: #6c7086;
}
QComboBox, QLineEdit {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 8px;
    color: #cdd6f4;
}
QComboBox::drop-down {
    border: none;
    width: 30px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #cdd6f4;
    margin-right: 10px;
}
QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    selection-background-color: #89b4fa;
    border-radius: 6px;
}
QListWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 8px;
    padding: 5px;
    outline: none;
}
QListWidget::item {
    padding: 8px;
    border-radius: 4px;
}
QListWidget::item:selected {
    background-color: #45475a;
    color: #89b4fa;
}
QProgressBar {
    background-color: #313244;
    border: none;
    border-radius: 8px;
    text-align: center;
    color: #cdd6f4;
    font-weight: bold;
    min-height: 25px;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #89b4fa, stop:1 #a6e3a1);
    border-radius: 8px;
}
#DropZone {
    border: 3px dashed #45475a;
    border-radius: 12px;
    background-color: #181825;
}
#DropZone:hover, #DropZone Active {
    border: 3px dashed #89b4fa;
    background-color: #1e1e2e;
}
"""

# --- Dicionários de Qualidade ---
QUALITIES = {
    "MP3": ["128k (Compacto)", "192k (Padrão)", "256k (Alto)", "320k (Máximo)"],
    "WAV": ["CD (16-bit, 44.1kHz)", "Estúdio (24-bit, 48kHz)", "Hi-Res (32-bit, 96kHz)"],
    "FLAC": ["Rápido (Compressão 0)", "Padrão (Compressão 5)", "Máximo (Compressão 8)"]
}

# --- Worker Thread para o FFmpeg ---
class FFmpegWorker(QThread):
    progress_updated = Signal(int, str) # percent, status_text
    conversion_finished = Signal(bool, str) # success, message

    def __init__(self, files, output_dir, format_type, quality):
        super().__init__()
        self.files = files
        self.output_dir = output_dir
        self.format_type = format_type
        self.quality = quality

    def run(self):
        total_files = len(self.files)
        for i, filepath in enumerate(self.files):
            filename = os.path.basename(filepath)
            base_name, _ = os.path.splitext(filename)
            out_path = os.path.join(self.output_dir, f"{base_name}.{self.format_type.lower()}")
            
            status = f"Convertendo ({i+1}/{total_files}): {filename}"
            self.progress_updated.emit(0, status)

            cmd = [FFMPEG_PATH, "-y", "-i", filepath]
            
            # Adiciona parâmetros de acordo com o formato e qualidade
            if self.format_type == "MP3":
                bitrate = self.quality.split(" ")[0]
                cmd.extend(["-c:a", "libmp3lame", "-b:a", bitrate])
            elif self.format_type == "WAV":
                if "16-bit" in self.quality: cmd.extend(["-c:a", "pcm_s16le", "-ar", "44100"])
                elif "24-bit" in self.quality: cmd.extend(["-c:a", "pcm_s24le", "-ar", "48000"])
                elif "32-bit" in self.quality: cmd.extend(["-c:a", "pcm_s32le", "-ar", "96000"])
            elif self.format_type == "FLAC":
                comp = re.search(r'\(Compressão (\d+)\)', self.quality).group(1)
                cmd.extend(["-c:a", "flac", "-compression_level", comp])

            cmd.append(out_path)

            try:
                process = subprocess.Popen(cmd, stderr=subprocess.PIPE, universal_newlines=True, creationflags=subprocess.CREATE_NO_WINDOW)
                total_duration = None

                for line in process.stderr:
                    if total_duration is None:
                        # Pega a duração total do áudio
                        match = re.search(r"Duration: (\d{2}):(\d{2}):(\d{2})\.(\d{2})", line)
                        if match:
                            h, m, s, ms = map(int, match.groups())
                            total_duration = h * 3600 + m * 60 + s + ms / 100
                    else:
                        # Pega o tempo atual da conversão
                        match = re.search(r"time=(\d{2}):(\d{2}):(\d{2})\.(\d{2})", line)
                        if match:
                            h, m, s, ms = map(int, match.groups())
                            current_time = h * 3600 + m * 60 + s + ms / 100
                            if total_duration > 0:
                                percent = int((current_time / total_duration) * 100)
                                # Evita passar de 100% por arredondamento
                                percent = 99 if percent >= 100 else percent 
                                self.progress_updated.emit(percent, status)

                process.wait()
                if process.returncode != 0:
                    self.conversion_finished.emit(False, f"Erro ao converter {filename}")
                    return

            except Exception as e:
                self.conversion_finished.emit(False, f"Exceção: {str(e)}")
                return

        self.progress_updated.emit(100, "Concluído!")
        self.conversion_finished.emit(True, f"Sucesso! {total_files} arquivo(s) convertido(s).")

# --- Widget de Drag and Drop ---
class DropZone(QListWidget):
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setSelectionMode(QListWidget.NoSelection)
        self.setAcceptDrops(True)
        
        # Texto de placeholder inicial
        self.label_placeholder = QLabel("🎵 Arraste arquivos ou pastas de áudio aqui...\n\nMP3, WAV, OGG, M4A, FLAC, etc.")
        self.label_placeholder.setAlignment(Qt.AlignCenter)
        self.label_placeholder.setStyleSheet("color: #6c7086; font-size: 16px; border: none; background: transparent;")
        
        layout = QVBoxLayout(self)
        layout.addWidget(self.label_placeholder)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setProperty("Active", True)
            self.style().unpolish(self)
            self.style().polish(self)

    def dragLeaveEvent(self, event):
        self.setProperty("Active", False)
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("Active", False)
        self.style().unpolish(self)
        self.style().polish(self)
        
        urls = event.mimeData().urls()
        valid_extensions = ('.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac', '.wma', '.opus')
        dropped_files = []

        for url in urls:
            path = url.toLocalFile()
            if os.path.isdir(path):
                # Se for uma pasta, busca recursivamente os áudios
                for root, _, files in os.walk(path):
                    for file in files:
                        if file.lower().endswith(valid_extensions):
                            dropped_files.append(os.path.join(root, file))
            elif os.path.isfile(path) and path.lower().endswith(valid_extensions):
                dropped_files.append(path)

        if dropped_files:
            self.files_dropped.emit(dropped_files)

    def update_list(self, files):
        self.clear()
        if not files:
            layout = QVBoxLayout(self)
            layout.addWidget(self.label_placeholder)
            return
            
        for f in files:
            self.addItem(f"🎵 {os.path.basename(f)}")


# --- Janela Principal ---
class AudioConverter(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🔥 Conversor de Áudio Moderno")
        self.setFixedSize(600, 650)
        self.center_window()

        self.file_list = []

        self.init_ui()
        self.apply_connections()

    def center_window(self):
        qr = self.frameGeometry()
        cp = self.screen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        # Título
        title = QLabel("Conversor de Áudio")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #cdd6f4; margin-bottom: 5px;")
        title.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title)

        # Drop Zone
        self.drop_zone = DropZone()
        self.drop_zone.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        main_layout.addWidget(self.drop_zone, stretch=3)

        # Botões de adicionar
        btn_layout = QHBoxLayout()
        self.btn_file = QPushButton("📄 Adicionar Arquivo")
        self.btn_file.setObjectName("btnFolder")
        self.btn_folder = QPushButton("📁 Adicionar Pasta")
        self.btn_folder.setObjectName("btnFolder")
        self.btn_clear = QPushButton("🗑️ Limpar Lista")
        self.btn_clear.setObjectName("btnClear")
        
        btn_layout.addWidget(self.btn_file)
        btn_layout.addWidget(self.btn_folder)
        btn_layout.addWidget(self.btn_clear)
        main_layout.addLayout(btn_layout)

        # Configurações
        config_layout = QHBoxLayout()
        
        config_layout.addWidget(QLabel("Formato:"))
        self.cmb_format = QComboBox()
        self.cmb_format.addItems(["MP3", "WAV", "FLAC"])
        config_layout.addWidget(self.cmb_format)

        config_layout.addWidget(QLabel("Qualidade:"))
        self.cmb_quality = QComboBox()
        self.update_qualities("MP3")
        config_layout.addWidget(self.cmb_quality)

        main_layout.addLayout(config_layout)

        # Seleção de Pasta de Saída
        out_layout = QHBoxLayout()
        self.lbl_out = QLabel("Salvar em:")
        self.txt_out = QLineEdit()
        self.txt_out.setReadOnly(True)
        self.txt_out.setPlaceholderText("Selecione onde salvar os arquivos convertidos...")
        self.btn_out = QPushButton("📂 Escolher...")
        self.btn_out.setObjectName("btnFolder")
        
        out_layout.addWidget(self.lbl_out)
        out_layout.addWidget(self.txt_out, stretch=1)
        out_layout.addWidget(self.btn_out)
        main_layout.addLayout(out_layout)

        # Progresso e Status
        self.lbl_status = QLabel("Aguardando arquivos...")
        self.lbl_status.setStyleSheet("color: #a6adc8;")
        self.pbar = QProgressBar()
        self.pbar.setValue(0)
        self.pbar.setTextVisible(True)
        
        main_layout.addWidget(self.lbl_status)
        main_layout.addWidget(self.pbar)

        # Botão Converter
        self.btn_convert = QPushButton("🔥 INICIAR CONVERSÃO")
        self.btn_convert.setObjectName("btnConvert")
        self.btn_convert.setEnabled(False)
        main_layout.addWidget(self.btn_convert)

    def apply_connections(self):
        self.drop_zone.files_dropped.connect(self.handle_dropped_files)
        self.btn_file.clicked.connect(self.add_files)
        self.btn_folder.clicked.connect(self.add_folder)
        self.btn_clear.clicked.connect(self.clear_files)
        self.btn_out.clicked.connect(self.select_output_dir)
        self.cmb_format.currentTextChanged.connect(self.update_qualities)
        self.btn_convert.clicked.connect(self.start_conversion)

    def handle_dropped_files(self, files):
        # Evita duplicatas exatas mantendo a ordem
        existing_basenames = {os.path.basename(f) for f in self.file_list}
        new_files = [f for f in files if os.path.basename(f) not in existing_basenames]
        
        self.file_list.extend(new_files)
        self.drop_zone.update_list(self.file_list)
        self.check_ready_state()

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Selecionar Áudios", "", "Áudios (*.mp3 *.wav *.ogg *.m4a *.flac *.aac *.wma *.opus)")
        if files:
            self.handle_dropped_files(files)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Selecionar Pasta com Áudios")
        if folder:
            valid_extensions = ('.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac', '.wma', '.opus')
            files_in_folder = []
            for root, _, files in os.walk(folder):
                for file in files:
                    if file.lower().endswith(valid_extensions):
                        files_in_folder.append(os.path.join(root, file))
            self.handle_dropped_files(files_in_folder)

    def clear_files(self):
        self.file_list.clear()
        self.drop_zone.update_list([])
        self.check_ready_state()
        self.pbar.setValue(0)
        self.lbl_status.setText("Aguardando arquivos...")

    def select_output_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "Escolher Pasta de Destino")
        if folder:
            self.txt_out.setText(folder)
            self.check_ready_state()

    def update_qualities(self, format_type):
        self.cmb_quality.clear()
        self.cmb_quality.addItems(QUALITIES.get(format_type, []))

    def check_ready_state(self):
        has_files = len(self.file_list) > 0
        has_output = len(self.txt_out.text()) > 0
        self.btn_convert.setEnabled(has_files and has_output)

    def start_conversion(self):
        if not os.path.exists(FFMPEG_PATH):
            QMessageBox.critical(self, "Erro Crítico", f"FFmpeg não encontrado em:\n{FFMPEG_PATH}\n\nVerifique a pasta do projeto.")
            return

        self.btn_convert.setEnabled(False)
        self.btn_file.setEnabled(False)
        self.btn_folder.setEnabled(False)
        self.btn_clear.setEnabled(False)

        format_type = self.cmb_format.currentText()
        quality = self.cmb_quality.currentText()
        output_dir = self.txt_out.text()

        self.worker = FFmpegWorker(self.file_list, output_dir, format_type, quality)
        self.worker.progress_updated.connect(self.on_progress_updated)
        self.worker.conversion_finished.connect(self.on_conversion_finished)
        self.worker.start()

    def on_progress_updated(self, percent, status_text):
        self.pbar.setValue(percent)
        self.lbl_status.setText(status_text)

    def on_conversion_finished(self, success, message):
        self.btn_convert.setEnabled(True)
        self.btn_file.setEnabled(True)
        self.btn_folder.setEnabled(True)
        self.btn_clear.setEnabled(True)

        if success:
            self.pbar.setValue(100)
            self.lbl_status.setText(message)
            self.lbl_status.setStyleSheet("color: #a6e3a1; font-weight: bold;")
            QMessageBox.information(self, "Sucesso", message)
        else:
            self.lbl_status.setText(f"Erro: {message}")
            self.lbl_status.setStyleSheet("color: #f38ba8; font-weight: bold;")
            QMessageBox.warning(self, "Erro na Conversão", message)
        
        # Reseta a cor do status após 3 segundos se for sucesso
        if success:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(3000, lambda: self.lbl_status.setStyleSheet("color: #a6adc8; font-weight: normal;"))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_QSS)
    
    # Permite arrastar arquivos do Windows Explorer para dentro do app
    app.setStyle("Fusion") 
    
    window = AudioConverter()
    window.show()
    sys.exit(app.exec())