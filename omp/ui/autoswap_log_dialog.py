from datetime import datetime

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QDateEdit, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from ..core import autoswap


class AutoSwapLogDialog(QDialog):
    """Cửa sổ chỉ xem log Auto Swap; cài đặt vẫn nằm trong bánh răng."""

    HEADERS = ["Thời gian", "Picker", "Nhóm", "Từ zone", "Sang zone", "Kết quả", "Máy"]

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setWindowTitle("Log Auto Swap")
        self.resize(980, 560)
        root = QVBoxLayout(self)

        title = QLabel("Lịch sử Auto Swap")
        title.setStyleSheet("font-size:18px;font-weight:800;background:transparent;")
        subtitle = QLabel("Các lượt chuyển picker và lượt quét không có picker cần swap.")
        subtitle.setStyleSheet("background:transparent;")
        root.addWidget(title)
        root.addWidget(subtitle)

        tools = QHBoxLayout()
        self.day = QDateEdit(QDate.currentDate())
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.dateChanged.connect(self.load_log)
        tools.addWidget(QLabel("Ngày"))
        tools.addWidget(self.day)
        refresh = QPushButton("Làm mới")
        refresh.clicked.connect(self.load_log)
        today = QPushButton("Mở CSV ngày này")
        today.clicked.connect(self.open_csv)
        folder = QPushButton("Mở thư mục log")
        folder.clicked.connect(self.open_folder)
        tools.addWidget(refresh)
        tools.addStretch()
        tools.addWidget(today)
        tools.addWidget(folder)
        root.addLayout(tools)

        self.summary = QLabel()
        self.summary.setStyleSheet("font-weight:bold;background:transparent;")
        root.addWidget(self.summary)

        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table, 1)
        self.load_log()

    def load_log(self, *_):
        whs = self.host.whs
        if not whs:
            self.table.setRowCount(0)
            self.summary.setText("Chưa đăng nhập WMS hoặc chưa chọn kho.")
            return
        qd = self.day.date()
        day = datetime(qd.year(), qd.month(), qd.day())
        rows = autoswap.read_log(whs, day)
        self.table.setRowCount(len(rows))
        scans = 0
        for i, raw in enumerate(rows):
            raw = (raw + [""] * len(self.HEADERS))[:len(self.HEADERS)]
            if not any(raw[1:5]):
                raw[1:5] = ["—", "—", "—", "—"]
                if raw[5].startswith("Đã quét"):
                    scans += 1
            for j, value in enumerate(raw):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignVCenter | (Qt.AlignLeft if j else Qt.AlignCenter))
                self.table.setItem(i, j, item)
        pickers, moved = autoswap.summary(whs, day)
        self.summary.setText(f"Kho {whs} · {len(rows)} bản ghi · {moved} lượt chuyển thành công · "
                             f"{pickers} picker · {scans} lượt quét không cần swap")

    def open_csv(self):
        if not self.host.whs:
            return
        qd = self.day.date()
        day = datetime(qd.year(), qd.month(), qd.day())
        path = autoswap.log_path(self.host.whs, day)
        if not path.exists():
            return QMessageBox.information(self, "Log Auto Swap", "Ngày này chưa có log.")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_folder(self):
        autoswap.LOG_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(autoswap.LOG_DIR)))

    def open_log(self):
        self.load_log()
        self.show()
        self.raise_()
        self.activateWindow()
