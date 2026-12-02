from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView)

from ..core.calc import compute_zones
from .theme import PAL

CARD_W = 178


def fmt_p(p):
    return ("%.2f" % p).rstrip("0").rstrip(".") if p else "0"


class PickersDialog(QDialog):
    def __init__(self, title, rows, headers, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 380)
        t = QTableWidget(len(rows), len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                t.setItem(r, c, QTableWidgetItem(str(v)))
        lay = QVBoxLayout(self)
        lay.addWidget(t)


class ZoneCard(QFrame):
    def __init__(self, zv, pal, on_pickers):
        super().__init__()
        self.setFixedWidth(CARD_W)
        if zv.state == "green":
            border, bg = pal["green_border"], pal["green_bg"][zv.level - 1]
        else:
            border, bg = pal["red_border"], pal["red_bg"][zv.level - 1]
        self.setStyleSheet(f"ZoneCard{{background:{bg};border:2px solid {border};border-radius:10px;}}"
                           f"QLabel{{background:transparent;}}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(2)
        head = QHBoxLayout()
        name = QLabel(zv.zone)
        name.setStyleSheet("font-size:16px;font-weight:bold;")
        head.addWidget(name)
        head.addStretch()
        if zv.state == "no_picker":
            tag = QLabel("No Picker")
            tag.setStyleSheet(f"background:{border};color:white;border-radius:6px;padding:1px 6px;font-weight:bold;font-size:11px;")
            head.addWidget(tag)
        lay.addLayout(head)
        lay.addWidget(QLabel(f"Flow: {zv.flow} đơn"))
        lay.addWidget(QLabel(f"Dyn: {zv.dyn} task"))
        btn = QPushButton(f"Picker: {fmt_p(zv.pickers)}")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(f"QPushButton{{background:transparent;color:{border};text-align:left;padding:0;"
                          "text-decoration:underline;font-weight:bold;}")
        btn.clicked.connect(lambda: on_pickers(zv))
        lay.addWidget(btn)
        if zv.score is not None:
            tip = f"Điểm = (Flow/hệ số + Dyn)/Picker = {zv.score:.2f}"
        else:
            tip = "Zone có việc nhưng chưa có picker"
        self.setToolTip(tip)


class GroupButton(QFrame):
    clicked = Signal(str)

    def __init__(self, gid, name, color, pal):
        super().__init__()
        self.gid, self.color, self.pal = gid, color, pal
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        self.btn = QPushButton(name)
        self.btn.clicked.connect(lambda: self.clicked.emit(self.gid))
        self.badge = QLabel()
        self.badge.setWordWrap(True)
        self.badge.setStyleSheet("background:white;color:#C62828;border:1px solid #C62828;border-radius:8px;"
                                 "padding:2px 6px;font-size:11px;font-weight:bold;")
        self.badge.hide()
        lay.addWidget(self.btn)
        lay.addWidget(self.badge)
        self.set_selected(False)

    def set_selected(self, sel):
        border = f"3px solid {self.pal['text']}" if sel else "3px solid transparent"
        self.btn.setStyleSheet(f"QPushButton{{background:{self.color};color:white;border:{border};border-radius:8px;"
                               "padding:10px;font-size:14px;font-weight:bold;text-align:left;}")

    def set_badge(self, text):
        self.badge.setText(text or "")
        self.badge.setVisible(bool(text))


class PickerTab(QWidget):
    refresh_requested = Signal()
    toggle_assign = Signal()

    def __init__(self):
        super().__init__()
        self.cfg, self.snap, self.theme, self.sel = None, None, "light", "total"
        self.cards, self.gbtns = [], {}
        root = QHBoxLayout(self)
        self.side = QVBoxLayout()
        self.side.setSpacing(8)
        side_w = QWidget()
        side_w.setFixedWidth(200)
        side_w.setLayout(self.side)
        root.addWidget(side_w)

        right = QVBoxLayout()
        root.addLayout(right, 1)
        bar = QHBoxLayout()
        self.status = QLabel("Đang khởi động...")
        bar.addWidget(self.status, 1)
        b_multi = QPushButton("Picker nhiều zone")
        b_multi.clicked.connect(self._show_multi)
        b_ref = QPushButton("Làm mới ngay")
        b_ref.clicked.connect(self.refresh_requested.emit)
        b_asg = QPushButton("Assign ▸")
        b_asg.clicked.connect(self.toggle_assign.emit)
        for b in (b_multi, b_ref, b_asg):
            bar.addWidget(b)
        right.addLayout(bar)
        self.cot_line = QLabel()
        self.cot_line.setWordWrap(True)
        right.addWidget(self.cot_line)
        self.warn = QLabel()
        self.warn.setWordWrap(True)
        self.warn.setStyleSheet("color:#C62828;")
        right.addWidget(self.warn)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.holder = QWidget()
        self.grid = QGridLayout(self.holder)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.area.setWidget(self.holder)
        right.addWidget(self.area, 1)

    # ---------- dữ liệu vào ----------
    def set_config(self, cfg):
        self.cfg, self.theme = cfg, cfg["theme"]
        ids = [g["id"] for g in cfg["groups"]]
        if self.sel not in ids:
            self.sel = ids[0] if ids else None
        while self.side.count():
            w = self.side.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.gbtns = {}
        for g in cfg["groups"]:
            gb = GroupButton(g["id"], g["name"], g["color"], PAL[self.theme])
            gb.clicked.connect(self._select)
            self.side.addWidget(gb)
            self.gbtns[g["id"]] = gb
        self.side.addStretch()
        self.render()

    def set_snapshot(self, snap):
        self.snap = snap
        self.render()

    def set_status(self, text):
        self.status.setText(text)

    def _select(self, gid):
        self.sel = gid
        self.render()

    # ---------- hiển thị ----------
    def _group_inputs(self, g):
        raw = (self.snap or {}).get("raw", {})
        if g["kind"] == "total":
            flow, dyn = {}, {}
            for v in raw.values():
                for z, n in v["flow"].items():
                    flow[z] = flow.get(z, 0) + n
                for z, n in v["dyn"].items():
                    dyn[z] = dyn.get(z, 0) + n
            return flow, dyn
        v = raw.get(g["id"], {"flow": {}, "dyn": {}})
        return v["flow"], v["dyn"]

    @staticmethod
    def _cot_badge(info):
        if not info:
            return ""
        late = " (trễ)" if info["late"] else ""
        return f"COT: {info['time'][:5]}{late} pending {info['pending']} Orders"

    def render(self):
        if not self.cfg:
            return
        pal = PAL[self.theme]
        for gid, gb in self.gbtns.items():
            gb.set_selected(gid == self.sel)
            gb.set_badge(self._cot_badge((self.snap or {}).get("cot", {}).get(gid)))
        g = next((x for x in self.cfg["groups"] if x["id"] == self.sel), None)
        for c in self.cards:
            c.hide()
            c.setParent(None)
            c.deleteLater()
        self.cards = []
        self.warn.setText(" · ".join((self.snap or {}).get("warnings", [])[:3]))
        if not g or not self.snap:
            self.cot_line.setText("")
            return
        info = self.snap["cot"].get(g["id"])
        if info and info["top"]:
            tops = " · ".join(f"{t['zone']} ({t['flow']}đ/{t['dyn']}t)" for t in info["top"])
            self.cot_line.setText(f"<b>COT {info['time'][:5]} pending tại zone — Top {len(info['top'])}:</b> {tops}")
        else:
            self.cot_line.setText(f"<b>COT {info['time'][:5]}:</b> chưa có đơn pending theo zone" if info else "")
        flow, dyn = self._group_inputs(g)
        zones = compute_zones(flow, dyn, self.snap["pickers"], g["thr_flow"], g["thr_dyn"],
                              self.cfg["factor"] or 20, self.cfg["mode"])
        for zv in zones:
            self.cards.append(ZoneCard(zv, pal, self._show_pickers))
        self._reflow()

    def _reflow(self):
        while self.grid.count():
            self.grid.takeAt(0)
        cols = max(1, (self.area.viewport().width() - 10) // (CARD_W + 10))
        for i, c in enumerate(self.cards):
            self.grid.addWidget(c, i // cols, i % cols)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._reflow()

    # ---------- dialog ----------
    def _show_pickers(self, zv):
        rows = [(p["email"], p["name"], p["n"], f"1/{p['n']}") for p in zv.people]
        PickersDialog(f"Picker zone {zv.zone}", rows, ["Email", "Tên", "Số zone được gán", "Tính"], self).exec()

    def _show_multi(self):
        multi = (self.snap or {}).get("multi", [])
        rows = [(m["email"], m["name"], len(m["zones"]), ", ".join(m["zones"])) for m in multi]
        PickersDialog("Picker được gán nhiều zone", rows, ["Email", "Tên", "Số zone", "Zone"], self).exec()

    @staticmethod
    def stamp(ts):
        return datetime.fromtimestamp(ts).strftime("%H:%M:%S")
