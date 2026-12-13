"""Tab ⚡ COT (port từ IntraCity): chọn nhà vận chuyển + ngày + khung COT -> Tải dữ liệu từ WMS -> KPI, đếm theo
trạng thái, lọc Wave/tìm kiếm, bảng đơn, Copy OBVN, lưu Excel gốc. Chỉ ĐỌC WMS (tạo Export report của chính user)."""
from PySide6.QtCore import QAbstractTableModel, QDate, QModelIndex, Qt, QThread, Signal
from PySide6.QtGui import QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDateEdit, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QProgressBar, QPushButton, QSizePolicy, QTableView,
                               QVBoxLayout, QWidget)

from ..core import cot_report as cr
from .cot_style import CARDS, dashboard_colors, dashboard_qss
from .line_icons import line_icon, line_pixmap
from .theme import get_pal

COLS = ["OBVN", "Order SN", "Trạng thái", "Mã rổ / BSK", "Picking ID", "SKU Name", "Create Time", "Cut off Time"]
MAX_ROWS = 5000   # bảng chỉ vẽ tối đa số dòng này (KPI/đếm vẫn tính đủ); Copy OBVN copy đủ danh sách đang lọc


class FetchJob(QThread):
    progress = Signal(str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, session, key, body):
        super().__init__()
        self.session, self.key, self.body = session, key, body

    def run(self):
        try:
            data, name = cr.fetch_report(self.session, self.body, self.progress.emit)
            self.progress.emit("Đang đọc Excel và gom theo OBVN…")
            res = cr.parse_report(data, name, self.key)
            res["bytes"], res["name"] = data, name
            self.done.emit(res)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


class OrdersModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows[:MAX_ROWS]
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(COLS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return COLS[section]

    def data(self, index, role=Qt.DisplayRole):
        if role not in (Qt.DisplayRole, Qt.ToolTipRole) or not index.isValid():
            return None
        o, c = self.rows[index.row()], index.column()
        return (o["order_number"], ", ".join(sorted(o["sns"])), cr.status_name(o["order_status"]),
                ", ".join(sorted(o["bsks"])), ", ".join(sorted(o["picking"])), ", ".join(sorted(o["sku_names"])),
                o["ctime_text"], o["cutoff_text"])[c]


def _label(name, text=""):
    label = QLabel(text)
    label.setObjectName(name)
    label.setTextFormat(Qt.PlainText)
    return label


def _button(name, text="", height=30):
    button = QPushButton(text)
    button.setObjectName(name)
    button.setFixedHeight(height)
    button.setCursor(Qt.PointingHandCursor)
    return button


def _dropdown_arrow(field):
    """Giữ vùng bấm của Qt, vẽ cùng một dấu mở danh sách ở mọi DPI."""
    arrow = QLabel(field)
    arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
    arrow.setStyleSheet("background:transparent; border:0; padding:0;")
    slot = QHBoxLayout(field)
    slot.setContentsMargins(0, 0, 3, 0)
    slot.addWidget(arrow, 0, Qt.AlignRight | Qt.AlignVCenter)
    return arrow


class StatusButton(QPushButton):
    """Một vùng bấm duy nhất, số lượng và tên dùng hai cỡ chữ khác nhau."""
    def __init__(self, label):
        super().__init__()
        self.label = label
        self.setObjectName("icStage")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setMinimumHeight(41)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignCenter)
        self.number = _label("icStageValue")
        self.caption = _label("icStageName", label)
        for child in (self.number, self.caption):
            child.setAlignment(Qt.AlignCenter)
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
            layout.addWidget(child)
        self.set_count(0)

    def set_count(self, n):
        self.number.setText(f"{n:,}")
        self.setAccessibleName(f"{self.label} · {n:,} đơn")


class KpiCard(QFrame):
    def __init__(self, name, title, caption):
        super().__init__()
        start, end, border, disc, ink = CARDS[name]
        self.setObjectName("icKpi")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumHeight(94)
        self.setStyleSheet(f"""
            QFrame#icKpi {{
                background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {start},stop:1 {end});
                border:1px solid {border}; border-radius:13px;
            }}
            QLabel {{ background:transparent; border:none; padding:0; color:white; }}
            QLabel#icBadge {{ background:{disc}; border-radius:18px; }}
            QLabel#icKpiTitle {{ font-weight:bold; font-size:11px; }}
            QLabel#icKpiValue {{ font-size:27px; font-weight:bold; }}
            QLabel#icCaption {{ color:#E1EDFF; font-size:11px; }}
            QProgressBar {{ background:#281845; border:0; border-radius:3px; }}
            QProgressBar::chunk {{ background:#E09EFF; border-radius:3px; }}
        """)
        layout = QGridLayout(self)
        layout.setContentsMargins(10, 9, 10, 8)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(1)
        layout.setColumnStretch(1, 1)
        badge = _label("icBadge")
        badge.setFixedSize(36, 36)
        badge.setAlignment(Qt.AlignCenter)
        badge.setPixmap(line_pixmap(name, ink, 23))
        self.badge = badge
        self.value = _label("icKpiValue", "0")
        self.value.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.caption = _label("icCaption", caption)
        self.caption.setWordWrap(True)
        layout.addWidget(badge, 0, 0, 2, 1, Qt.AlignVCenter)
        layout.addWidget(_label("icKpiTitle", title), 0, 1)
        layout.addWidget(self.value, 1, 1)
        layout.setRowStretch(2, 1)
        layout.addWidget(self.caption, 3, 0, 1, 2)
        if name == "percent":
            self.bar = QProgressBar()
            self.bar.setTextVisible(False)
            self.bar.setFixedHeight(6)
            layout.addWidget(self.bar, 4, 0, 1, 2)

    def set_value(self, text):
        self.value.setText(text)
        self.value.setToolTip(text)
        self._fit_value()

    def _fit_value(self):
        font = self.value.font()
        font.setBold(True)
        for size in range(27, 11, -1):
            font.setPixelSize(size)
            if QFontMetrics(font).horizontalAdvance(self.value.text()) <= self.value.width():
                break
        if self.value.font().pixelSize() != size:
            self.value.setStyleSheet(f"font-size:{size}px;")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.badge.setVisible(self.width() >= 173)
        self._fit_value()


class CotTab(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.orders, self.report, self.job, self.rng = [], None, None, None
        self.visible_count = 0
        self.loaded_range = None
        self.status_sel = None
        self.setObjectName("icPage")
        self.setAttribute(Qt.WA_StyledBackground)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 9, 14, 9)
        lay.setSpacing(7)
        heading = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title_box.addWidget(_label("icTitle", "Quản lý đơn hàng · COT"))
        title_box.addWidget(_label("icSubtitle", "Dashboard vận hành kho · IntraCity"))
        heading.addLayout(title_box, 3)
        self.search = QLineEdit()
        self.search.setObjectName("icSearch")
        self.search.setFixedHeight(35)
        self.search.setPlaceholderText("Tìm đơn · OBVN, SN, Picking ID, mã rổ…")
        self.search.setToolTip("Tìm theo mã đơn, mã rổ, Picking ID, SKU hoặc trạng thái. Có thể nhập nhiều từ không dấu.")
        self.search.setClearButtonEnabled(True)
        self.search_icon = self.search.addAction(line_icon("search", "#78ABDB"), QLineEdit.LeadingPosition)
        heading.addWidget(self.search, 2)
        lay.addLayout(heading)
        rule = QFrame()
        rule.setObjectName("icLine")
        rule.setFixedHeight(1)
        lay.addWidget(rule)

        self.overview = QHBoxLayout()
        self.overview.setSpacing(10)
        self.summary_panel = QFrame()
        self.summary_panel.setObjectName("icSummary")
        left = QVBoxLayout(self.summary_panel)
        left.setContentsMargins(10, 9, 10, 8)
        left.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.carrier = QComboBox()
        self.carrier.setObjectName("icChoice")
        for key, config in self.carriers().items():
            self.carrier.addItem(config["name"], key)
        self.carrier.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.carrier.setMinimumWidth(93)
        self.carrier.setMaximumWidth(207)
        self.carrier.setFixedHeight(30)
        self.day = QDateEdit(QDate.currentDate())
        self.day.setObjectName("icDate")
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setFixedSize(116, 30)
        self.btn_load = _button("icLoad", "Tải dữ liệu")
        self.btn_save = _button("icAction", "Lưu Excel gốc")
        self.btn_save.setEnabled(False)
        self.btn_more = _button("icAction")
        self.btn_more.setFixedWidth(32)
        self.btn_more.setToolTip("Chỉnh khung giờ COT và ExHT")
        self.btn_more.setAccessibleName(self.btn_more.toolTip())
        top.addWidget(self.carrier, 3)
        top.addWidget(self.day)
        top.addWidget(self.btn_load)
        top.addWidget(self.btn_save)
        top.addWidget(self.btn_more)
        top.addStretch(1)
        left.addLayout(top)
        self.cot_row = QHBoxLayout()
        self.cot_row.setSpacing(6)
        self.cot_btns, self.cot_id = [], None
        left.addLayout(self.cot_row)
        self.range_lbl = _label("icRange")
        self.range_lbl.setWordWrap(True)
        self.range_lbl.setMinimumWidth(0)
        left.addWidget(self.range_lbl)
        kpi = QHBoxLayout()
        kpi.setSpacing(8)
        self.k_total = KpiCard("box", "TỔNG ĐƠN", "Đơn hợp lệ · đã loại Cancel")
        self.k_out = KpiCard("truck", "ĐƠN OUTBOUND", "Đã hoàn thành Outbound")
        self.k_rate = KpiCard("percent", "TỶ LỆ OUTBOUND", "0 / 0 đơn")
        for card in (self.k_total, self.k_out, self.k_rate):
            kpi.addWidget(card, 1)
        left.addLayout(kpi)
        self.out_lbl = _label("icSubtitle")
        left.addWidget(self.out_lbl)
        self.overview.addWidget(self.summary_panel, 3)

        self.stage_panel = QFrame()
        self.stage_panel.setObjectName("icStages")
        stages = QVBoxLayout(self.stage_panel)
        stages.setContentsMargins(10, 9, 10, 10)
        stages.setSpacing(6)
        legend = QHBoxLayout()
        legend.setSpacing(5)
        self.grid_icon = _label("icStageIcon")
        legend.addWidget(self.grid_icon)
        legend.addWidget(_label("icLegend", "TRẠNG THÁI · BẤM ĐỂ XEM ĐƠN"), 1)
        stages.addLayout(legend)
        grid = QGridLayout()
        grid.setSpacing(5)
        self.sbtn = {}
        for i, code in enumerate(cr.STATUS_BUTTONS):
            b = StatusButton("Tổng" if code is None else cr.STATUSES[code])
            b.clicked.connect(lambda _=False, c=code: self.select_status(c))
            self.sbtn[code] = b
            grid.addWidget(b, i // 4, i % 4)
            grid.setColumnStretch(i % 4, 1)
            grid.setRowStretch(i // 4, 1)
        stages.addLayout(grid, 1)
        self.overview.addWidget(self.stage_panel, 2)
        lay.addLayout(self.overview)
        controls = QHBoxLayout()
        controls.setSpacing(6)
        self.context = _label("icContext")
        self.context.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.context.setMinimumWidth(1)
        divider = QFrame()
        divider.setObjectName("icLine")
        divider.setFixedHeight(1)
        self.fold = _button("icFold", "Thu gọn thống kê", 23)
        self.fold.setCheckable(True)
        self.fold.toggled.connect(self._toggle_stats)
        controls.addWidget(self.context)
        controls.addWidget(divider, 1)
        controls.addWidget(self.fold)
        lay.addLayout(controls)
        filters = QHBoxLayout()
        filters.setSpacing(8)
        filters.addWidget(_label("icText", "Wave Type"))
        self.wave = QComboBox()
        self.wave.setObjectName("icChoice")
        self.wave.setFixedHeight(30)
        self.wave.setMinimumWidth(128)
        self.wave.setMaximumWidth(215)
        self.wave.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.arrows = [_dropdown_arrow(field) for field in (self.carrier, self.day, self.wave)]
        filters.addWidget(self.wave, 1)
        self.status_chip = _button("icChip")
        self.status_chip.setToolTip("Xem tất cả trạng thái")
        self.status_chip.clicked.connect(lambda: self.select_status(None))
        filters.addWidget(self.status_chip)
        filters.addStretch(2)
        self.count_lbl = _label("icCount")
        filters.addWidget(self.count_lbl)
        self.btn_copy = _button("icAction", "Copy OBVN")
        self.btn_copy.setToolTip("Sao chép mã các dòng đã chọn hoặc toàn bộ kết quả đang lọc")
        filters.addWidget(self.btn_copy)
        lay.addLayout(filters)

        self.model = OrdersModel()
        self.table = QTableView()
        self.table.setObjectName("icOrders")
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setEditTriggers(QTableView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setMinimumHeight(78)
        header = self.table.horizontalHeader()
        header.setFixedHeight(40)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.setStretchLastSection(True)
        for i, w in enumerate((155, 158, 110, 125, 125, 190, 146, 146)):
            self.table.setColumnWidth(i, w)
        lay.addWidget(self.table, 1)
        self.status = _label("icFooter", "Chọn COT và bấm Tải dữ liệu.")
        self.status.setWordWrap(True)
        self.status.setMinimumWidth(0)
        self.status.setMaximumHeight(55)
        lay.addWidget(self.status)

        self.btn_more.clicked.connect(self.edit_windows)
        self.carrier.currentIndexChanged.connect(self.fill_cots)
        self.day.dateChanged.connect(self.update_range)
        self.btn_load.clicked.connect(self.load)
        self.btn_save.clicked.connect(self.save_report)
        self.btn_copy.clicked.connect(self.copy_obvn)
        self.wave.currentIndexChanged.connect(self.refresh_view)
        self.search.textChanged.connect(self.refresh_view)
        self.table.selectionModel().selectionChanged.connect(self._update_count)
        cfg = getattr(self.host, "cfg", None) or {}
        self.set_palette(get_pal(cfg.get("theme", "light"), cfg.get("theme_color")))
        self.fill_cots()
        self.set_orders([])

    def set_palette(self, pal):
        self.colors = dashboard_colors(pal)
        self.setStyleSheet(dashboard_qss(self.colors))
        self.table.horizontalHeader().setStyleSheet("""
            QHeaderView { background:%(control)s; border:0; }
            QHeaderView::section {
                background:%(control)s; color:%(sub)s; font-size:12px; font-weight:bold;
                padding:0 7px; border:none; border-bottom:1px solid %(edge)s;
            }
        """ % self.colors)
        self.search_icon.setIcon(line_icon("search", self.colors["accent"]))
        self.btn_more.setIcon(line_icon("more", self.colors["text"]))
        self.btn_more.setStyleSheet("QPushButton#icAction {padding:0;}")
        self.btn_load.setIcon(line_icon("chart", self.colors["loadText"]))
        self.btn_save.setIcon(line_icon("sheet", self.colors["excel"]))
        self.btn_copy.setIcon(line_icon("copy", self.colors["accent"]))
        for arrow in self.arrows:
            arrow.setPixmap(line_pixmap("down", self.colors["sub"], 14))
        self.grid_icon.setPixmap(line_pixmap("grid", self.colors["sub"], 12))
        self._fold_icon()
        if self.cot_id is not None:
            self._show_context()

    def _fold_icon(self):
        icon = "down" if self.fold.isChecked() else "up"
        self.fold.setIcon(line_icon(icon, self.colors["sub"], 14))

    def _toggle_stats(self, folded):
        self.summary_panel.setVisible(not folded)
        self.stage_panel.setVisible(not folded)
        self.fold.setText("Hiện thống kê" if folded else "Thu gọn thống kê")
        self._fold_icon()
        self._show_context()

    def _show_context(self):
        # Phân biệt khoảng người dùng vừa chọn với khoảng thực sự của dữ liệu trong bảng.
        if self.loaded_range is None:
            message = self.range_lbl.text() if self.fold.isChecked() else ""
            outdated = False
        else:
            key, beg, end, exht = self.loaded_range
            outdated = self.loaded_range != (self.carrier.currentData(), *self.current_range(), self.current_exht())
            prefix = "Đang hiển thị dữ liệu lần tải trước" if outdated else "Dữ liệu"
            message = f"{prefix} · {self.carriers()[key]['name']} · {beg:%d/%m/%Y %H:%M} → {end:%d/%m/%Y %H:%M}"
            if exht:
                message += f" · ExHT {exht[0]:%d/%m %H:%M} → {exht[1]:%d/%m %H:%M}"
        self.context.setText(message)
        self.context.setVisible(bool(message))
        self.context.setToolTip(message)
        self.context.setStyleSheet("color:" + self.colors["gold" if outdated else "sub"] + ";")

    def _update_count(self, *_):
        chosen = len(self.table.selectionModel().selectedRows())
        limit = f" · Bảng hiển thị {MAX_ROWS:,} dòng đầu" if self.visible_count > MAX_ROWS else ""
        self.count_lbl.setText(f"Hiện {self.visible_count:,} đơn · Chọn {chosen:,}{limit}")

    def carriers(self):
        """Khung giờ COT đang dùng: mặc định + phần đã sửa trong cài đặt."""
        return cr.carriers((getattr(self.host, "cfg", None) or {}).get("cot_windows"))

    def carrier_cfg(self):
        return self.carrier.currentData(), self.carriers()[self.carrier.currentData()]

    def reload_windows(self):
        """Cài đặt đổi (đổi kho, import...) -> nạp lại khung giờ COT, giữ COT đang chọn nếu còn."""
        keep = self.cot_id
        self.fill_cots()
        if any(i == keep for i, _ in self.cot_btns):
            self.select_cot(keep)

    def edit_windows(self):
        from .cot_windows_dialog import CotWindowsDialog
        dlg = CotWindowsDialog(self, self.carriers())
        if dlg.exec():
            self.host.save_cot_windows(dlg.result_windows())
            keep = self.cot_id
            self.fill_cots()
            if any(i == keep for i, _ in self.cot_btns):
                self.select_cot(keep)

    def fill_cots(self):
        while self.cot_row.count():
            w = self.cot_row.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self.cot_btns = []
        _, c = self.carrier_cfg()
        for cot in c["cots"]:
            if c.get("previous"):
                rng = f"{cot['start']} hôm trước → {cot['end']}"
            else:
                rng = f"{cot['start']}–{cot['end']}" + (" (+1)" if cot["end"] <= cot["start"] else "")
            b = _button("icPeriod", f"{cot['name']}\n{rng}", 44)
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, i=cot["id"]: self.select_cot(i))
            self.cot_row.addWidget(b, 1)
            self.cot_btns.append((cot["id"], b))
        self.select_cot(c["cots"][0]["id"])

    def select_cot(self, cid):
        self.cot_id = cid
        for i, b in self.cot_btns:
            b.setChecked(i == cid)
        self.update_range()

    def current_range(self):
        _, c = self.carrier_cfg()
        cot = next(x for x in c["cots"] if x["id"] == self.cot_id)
        return cr.time_range(self.day.date().toString("yyyy-MM-dd"), c, cot)

    def current_exht(self):
        key, c = self.carrier_cfg()
        cot = next(x for x in c["cots"] if x["id"] == self.cot_id)
        return cr.exht_range(self.day.date().toString("yyyy-MM-dd"), key, c, cot)

    def update_range(self):
        beg, end = self.current_range()
        txt = f"{self.carrier.currentText()} · Create Time · {beg:%d/%m/%Y %H:%M} → {end:%d/%m/%Y %H:%M}"
        ex = self.current_exht()
        if ex:
            txt += f" · ExHT {ex[0]:%d/%m/%Y %H:%M} → {ex[1]:%d/%m/%Y %H:%M}"
        self.range_lbl.setText(txt)
        self._show_context()

    # ---------- tải dữ liệu ----------
    def load(self):
        if self.job and self.job.isRunning():
            return
        s = self.host.session
        if s.state != "ready":
            return self.status.setText("Chưa đăng nhập WMS / chưa chọn kho trong cửa sổ Chrome.")
        key, c = self.carrier_cfg()
        beg, end = self.current_range()
        try:
            body = cr.export_body(beg, end, c["channels"], self.current_exht())
        except ValueError as e:
            return self.status.setText(str(e))
        self.btn_load.setEnabled(False)
        self.btn_load.setText("Đang tải…")
        self.rng = (key, beg, end, self.current_exht())
        self.job = FetchJob(s, key, body)
        self.job.progress.connect(self.status.setText)
        self.job.done.connect(self.loaded)
        self.job.failed.connect(self.load_failed)
        self.job.start()

    def load_failed(self, msg):
        self.btn_load.setEnabled(True)
        self.btn_load.setText("Tải dữ liệu")
        self.status.setText(f"LỖI: {msg}")

    def loaded(self, res):
        self.btn_load.setEnabled(True)
        self.btn_load.setText("Tải dữ liệu")
        self.loaded_range = self.rng
        self._show_context()
        self.report = (res.pop("bytes"), res.pop("name"))
        self.btn_save.setEnabled(True)
        self.set_orders(res["orders"])
        self.status.setText(f"✓ {self.report[1]} · {res['reportFiles']} file / {res['reportSheets']} sheet · "
                            f"{res['rawRows']} dòng · lọc {res['filteredRows']} dòng · {len(res['orders'])} đơn hợp lệ (đã loại Cancel)")

    def set_orders(self, orders):
        self.orders = orders
        self.wave.blockSignals(True)
        self.wave.clear()
        waves = sorted({o["wave_type"] for o in orders if o["wave_type"]})
        self.wave.addItem(f"Tất cả ({len(orders)})", None)
        for w in waves:
            self.wave.addItem(f"{w} ({sum(1 for o in orders if o['wave_type'] == w)})", w)
        self.wave.blockSignals(False)
        done, total, pct = cr.progress(orders)
        self.k_total.set_value(f"{total:,}")
        self.k_out.set_value(f"{done:,}")
        self.k_rate.set_value(f"{pct:.1f}%")
        self.k_rate.caption.setText(f"{done:,} / {total:,} đơn")
        self.out_lbl.setText(f"Outbound {done:,} / {total:,} đơn hợp lệ · đã loại Cancel")
        self.k_rate.bar.setValue(int(pct))
        self.refresh_view()

    # ---------- lọc ----------
    def base_orders(self):
        """Lọc theo Wave + ô tìm kiếm (chưa lọc trạng thái) — dùng để đếm số trên các nút trạng thái."""
        w = self.wave.currentData()
        toks = cr.fold(self.search.text()).split()
        out = []
        for o in self.orders:
            if w and o["wave_type"] != w:
                continue
            if toks:
                blob = cr.fold(" ".join([o["order_number"], o["status_text"], *o["sns"], *o["picking"], *o["bsks"], *o["sku_names"], *o["search_values"]]))
                if not all(t in blob for t in toks):
                    continue
            out.append(o)
        return out

    def update_counts(self, base):
        cnt = {}
        for o in base:
            cnt[o["order_status"]] = cnt.get(o["order_status"], 0) + 1
        for code, b in self.sbtn.items():
            b.set_count(len(base) if code is None else cnt.get(code, 0))
            b.setChecked(code == self.status_sel)

    def select_status(self, code):
        self.status_sel = code
        self.refresh_view()

    def refresh_view(self, *_):
        self.update_counts(self.base_orders())
        self.render_table()

    def visible_orders(self):
        base = self.base_orders()
        return base if self.status_sel is None else [o for o in base if o["order_status"] == self.status_sel]

    def render_table(self, *_):
        vis = self.visible_orders()
        self.visible_count = len(vis)
        self.model.set_rows(vis)
        label = "Tất cả" if self.status_sel is None else cr.status_name(self.status_sel)
        self.status_chip.setText(f"{label} · {len(vis):,}" + ("   ×" if self.status_sel is not None else ""))
        self.status_chip.setEnabled(self.status_sel is not None)
        self._update_count()

    # ---------- thao tác ----------
    def copy_obvn(self):
        sel = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        rows = [self.model.rows[i] for i in sel] if sel else self.visible_orders()
        QGuiApplication.clipboard().setText("\n".join(o["order_number"] for o in rows))
        self.status.setText(f"✓ Đã copy {len(rows):,} OBVN")

    def save_report(self):
        if not self.report:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Lưu Excel gốc", self.report[1], "Excel/ZIP (*.xlsx *.zip)")
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(self.report[0])
            except OSError as e:
                QMessageBox.critical(self, "Lưu file", f"Không ghi được file: {e}")
