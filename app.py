import sys
import os
import tempfile
import shutil
import zipfile
from pathlib import Path
from PyQt5 import QtWidgets, QtGui

try:
    import patoolib
except Exception:
    patoolib = None

try:
    import py7zr
except Exception:
    py7zr = None


def create_anon_from_zip(zip_path, anon_path):
    with open(zip_path, "rb") as fz, open(anon_path, "wb") as fa:
        fa.write(b"ANONARCHIVE")
        shutil.copyfileobj(fz, fa)


def extract_anon(anon_path, dest):
    with open(anon_path, "rb") as f:
        header = f.read(len(b"ANONARCHIVE"))
        if header != b"ANONARCHIVE":
            raise ValueError("Not a .anon archive")
        tmpzip = tempfile.mktemp(suffix=".zip")
        with open(tmpzip, "wb") as zf:
            shutil.copyfileobj(f, zf)
    with zipfile.ZipFile(tmpzip, "r") as zf:
        zf.extractall(dest)
    os.remove(tmpzip)


class ArchiverApp(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PyArchiver от Кости!")
        self.resize(1000, 700)
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        self.layout = QtWidgets.QVBoxLayout(central)

        self.topLayout = QtWidgets.QHBoxLayout()
        self.btnOpen = QtWidgets.QPushButton("Открыть архив")
        self.btnClose = QtWidgets.QPushButton("Закрыть архив")
        self.btnCreate = QtWidgets.QPushButton("Создать архив")
        self.btnAdd = QtWidgets.QPushButton("Добавить файл")
        self.btnDelete = QtWidgets.QPushButton("Удалить файл")
        self.btnRename = QtWidgets.QPushButton("Переименовать файл")
        self.archiveFormatBox = QtWidgets.QComboBox()
        self.archiveFormatBox.addItems(["zip", "tar.gz", "7z", "rar", "anon"])
        self.compressionLevelBox = QtWidgets.QSpinBox()
        self.compressionLevelBox.setRange(0, 9)
        self.compressionLevelBox.setValue(5)
        self.compressionLevelBox.setPrefix("Сжатие: ")

        self.topLayout.addWidget(self.btnOpen)
        self.topLayout.addWidget(self.btnClose)
        self.topLayout.addWidget(self.btnCreate)
        self.topLayout.addWidget(self.btnAdd)
        self.topLayout.addWidget(self.btnDelete)
        self.topLayout.addWidget(self.btnRename)
        self.topLayout.addWidget(self.archiveFormatBox)
        self.topLayout.addWidget(self.compressionLevelBox)
        self.layout.addLayout(self.topLayout)

        self.fileList = QtWidgets.QListWidget()
        self.layout.addWidget(self.fileList)

        self.textPreview = QtWidgets.QTextEdit()
        self.textPreview.setReadOnly(True)
        self.layout.addWidget(self.textPreview)

        self.btnOpen.clicked.connect(self.open_archive)
        self.btnClose.clicked.connect(self.close_archive)
        self.btnCreate.clicked.connect(self.create_archive)
        self.btnAdd.clicked.connect(self.add_file)
        self.btnDelete.clicked.connect(self.delete_file)
        self.btnRename.clicked.connect(self.rename_file)
        self.fileList.itemDoubleClicked.connect(self.preview_file)

        self.currentArchive = None
        self.tempdir = None

    def open_archive(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Выбрать архив", ".", "Архивы (*.*)")
        if not path:
            return
        self.close_archive()
        self.tempdir = tempfile.mkdtemp()
        if path.endswith(".anon"):
            extract_anon(path, self.tempdir)
        elif zipfile.is_zipfile(path):
            with zipfile.ZipFile(path, "r") as zf:
                zf.extractall(self.tempdir)
        elif patoolib:
            patoolib.extract_archive(path, outdir=self.tempdir, verbosity=-1)
        else:
            QtWidgets.QMessageBox.warning(self, "Ошибка", "Неизвестный формат и нет patool")
            return
        self.currentArchive = path
        self.refresh_file_list()

    def close_archive(self):
        self.fileList.clear()
        self.textPreview.clear()
        if self.tempdir and os.path.exists(self.tempdir):
            shutil.rmtree(self.tempdir)
        self.tempdir = None
        self.currentArchive = None

    def refresh_file_list(self):
        self.fileList.clear()
        for root, dirs, files in os.walk(self.tempdir):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), self.tempdir)
                self.fileList.addItem(rel)

    def preview_file(self, item):
        path = os.path.join(self.tempdir, item.text())
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.textPreview.setText(f.read())
        except Exception:
            self.textPreview.setText("[Невозможно отобразить]")

    def create_archive(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "Выберите файлы", ".")
        if not paths:
            return
        fmt = self.archiveFormatBox.currentText()
        level = self.compressionLevelBox.value()
        dest, _ = QtWidgets.QFileDialog.getSaveFileName(self, f"Сохранить как .{fmt}", f"archive.{fmt}", f"{fmt} (*.{fmt})")
        if not dest:
            return
        if fmt == "zip":
            with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as zf:
                for p in paths:
                    zf.write(p, os.path.basename(p))
        elif fmt == "anon":
            tmpzip = tempfile.mktemp(suffix=".zip")
            with zipfile.ZipFile(tmpzip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as zf:
                for p in paths:
                    zf.write(p, os.path.basename(p))
            create_anon_from_zip(tmpzip, dest)
            os.remove(tmpzip)
        else:
            if patoolib is None:
                QtWidgets.QMessageBox.warning(self, "Ошибка", "Установите patool для этого формата")
                return
            curdir = os.getcwd()
            try:
                tmpdir = tempfile.mkdtemp()
                for p in paths:
                    shutil.copy2(p, tmpdir)
                os.chdir(tmpdir)
                files = os.listdir(tmpdir)
                patoolib.create_archive(dest, files, verbosity=-1)
            finally:
                os.chdir(curdir)
                shutil.rmtree(tmpdir)
        QtWidgets.QMessageBox.information(self, "Готово", f"Архив создан: {dest}")

    def add_file(self):
        if not self.tempdir:
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Выбрать файл", ".")
        if not path:
            return
        shutil.copy2(path, self.tempdir)
        self.refresh_file_list()

    def delete_file(self):
        if not self.tempdir:
            return
        item = self.fileList.currentItem()
        if not item:
            return
        path = os.path.join(self.tempdir, item.text())
        if os.path.exists(path):
            os.remove(path)
        self.refresh_file_list()

    def rename_file(self):
        if not self.tempdir:
            return
        item = self.fileList.currentItem()
        if not item:
            return
        old_path = os.path.join(self.tempdir, item.text())
        new_name, ok = QtWidgets.QInputDialog.getText(self, "Переименовать", "Новое имя:", text=item.text())
        if ok and new_name:
            new_path = os.path.join(self.tempdir, new_name)
            os.rename(old_path, new_path)
        self.refresh_file_list()


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = ArchiverApp()
    window.show()
    sys.exit(app.exec_())
