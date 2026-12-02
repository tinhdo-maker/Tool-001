import queue

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                               QLineEdit, QListView, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QRadioButton, QTextEdit, QVBoxLayout, QWidget, QFormLayout)

from ..core import assign

COLORS = {"info": "#5B6B80", "ok": "#1B8E3E", "warn": "#E08A00", "err": "#C62828"}


class AssignWorker(QThread):
    log = Signal(str, str)
    ask = Signal(str, object, object)   # kind, prefill, queue trả lời
    finished_ok = Signal()

    def __init__(self, session, req, save_operator):
        super().__init__()
        self.session, self.req, self.save_operator = session, req, save_operator

    def _ask(self, kind, prefill):
        q = queue.Queue()
        self.ask.emit(kind, prefill, q)
        return q.get()

    def run(self):
        try:
            ctx = assign.Ctx(lambda lv, t: self.log.emit(lv, t), self._ask, self.save_operator)
            assign.run_assign(self.session, self.req, ctx)
        except Exception as e:  # noqa: BLE001
            self.log.emit("err", f"LỖI: {type(e).__name__}: {e}")
        self.finished_ok.emit()


class EmailDialog(QDialog):
    def __init__(self, prefill, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Email operator")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Bước sửa Flow Pick cần email operator (người đang thao tác).\nTool sẽ nhớ cho lần sau."))
        self.edit = QLineEdit(prefill or "")
        lay.addWidget(self.edit)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class WaveTypeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Flow Pick Wave Type")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Picker ngoài WHS base — chọn Wave Type để gán Flow Pick:"))
        self.boxes = []
        for k, v in assign.WAVE_TYPES:
            cb = QCheckBox(k); cb.setChecked(True); cb.setProperty("v", v)
            lay.addWidget(cb); self.boxes.append(cb)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self):
        return [b.property("v") for b in self.boxes if b.isChecked()]


class AssignPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host, self.worker = host, None
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        self.zone_lbl = QLabel("Zone (0)")
        lay.addWidget(self.zone_lbl)
        self.zones = QListWidget()
        self.zones.setFlow(QListView.LeftToRight); self.zones.setWrapping(True)
        self.zones.setResizeMode(QListView.Adjust); self.zones.setFixedHeight(150)
        self.zones.itemChanged.connect(self._count)
        lay.addWidget(self.zones)
        hb = QHBoxLayout()
        for text, state in (("Chọn hết", Qt.Checked), ("Bỏ chọn", Qt.Unchecked)):
            b = QPushButton(text); b.clicked.connect(lambda _=False, s=state: self._set_all(s)); hb.addWidget(b)
        lay.addLayout(hb)

        row = QHBoxLayout()
        self.rb = {}
        grp = QButtonGroup(self)
        for key, label in (("both", "Both"), ("dynamic", "Only Dynamic"), ("flow", "Only Flow")):
            r = QRadioButton(label); grp.addButton(r); row.addWidget(r); self.rb[key] = r
        self.rb["both"].setChecked(True)
        lay.addLayout(row)
        f = QFormLayout()
        self.wave = QComboBox()
        f.addRow("Wave (nhóm)", self.wave)
        lay.addLayout(f)
        self.raw = QPlainTextEdit()
        self.raw.setPlaceholderText("Ops ID hoặc Email, mỗi dòng một người (có thể trộn)")
        self.raw.setFixedHeight(110)
        lay.addWidget(self.raw)
        self.btn = QPushButton("Set rule")
        self.btn.clicked.connect(self.run)
        lay.addWidget(self.btn)
        self.out = QTextEdit(); self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)

    # ---- dữ liệu từ cấu hình ----
    def set_config(self, cfg):
        keep = {self.zones.item(i).text() for i in range(self.zones.count()) if self.zones.item(i).checkState() == Qt.Checked}
        zs = cfg["catalog"].get("zones") or []
        self.zones.blockSignals(True)
        self.zones.clear()
        for z in zs:
            it = QListWidgetItem(z); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if z in keep else Qt.Unchecked); self.zones.addItem(it)
        self.zones.blockSignals(False)
        self._count()
        cur = self.wave.currentData()
        self.wave.clear()
        for g in cfg["groups"]:
            if g["kind"] != "total":
                self.wave.addItem(g["name"], g["id"])
        i = self.wave.findData(cur)
        if i >= 0:
            self.wave.setCurrentIndex(i)
        if not zs:
            self.zone_lbl.setText("Zone — chưa có danh sách, vào Setting bấm Sync")

    def _count(self, *_):
        n = sum(self.zones.item(i).checkState() == Qt.Checked for i in range(self.zones.count()))
        if self.zones.count():
            self.zone_lbl.setText(f"Zone ({n} đã chọn)")

    def _set_all(self, state):
        self.zones.blockSignals(True)
        for i in range(self.zones.count()):
            self.zones.item(i).setCheckState(state)
        self.zones.blockSignals(False)
        self._count()

    def _log(self, level, text):
        self.out.append(f'<span style="color:{COLORS.get(level, "#000")}">{text}</span>')

    # ---- chạy ----
    def run(self):
        h = self.host
        if self.worker and self.worker.isRunning():
            return
        if h.session.state != "ready" or not h.whs:
            return self._log("err", "Chưa đăng nhập WMS / chưa chọn kho.")
        g = next((x for x in h.cfg["groups"] if x["id"] == self.wave.currentData()), None)
        if not g:
            return self._log("err", "Chưa có nhóm nào để làm Wave.")
        typ = next(k for k, r in self.rb.items() if r.isChecked())
        zones = [self.zones.item(i).text() for i in range(self.zones.count()) if self.zones.item(i).checkState() == Qt.Checked]
        req = {"zones": zones, "type": typ, "raw": self.raw.toPlainText(),
               "wave": {"name": g["name"], "dyn_ids": g["dyn_groups"], "flow_ids": g["flow_groups"], "channels": g["channels"]},
               "clusters": h.cfg["catalog"].get("clusters", {}), "rule_id": h.cfg["picker_skill_rule_id"],
               "operator_email": h.cfg.get("operator_email", ""), "prefill_email": h.cfg.get("user_email") or h.session.user_email}
        self.out.clear()
        self.btn.setEnabled(False)
        self.worker = AssignWorker(h.session, req, h.save_operator_email)
        self.worker.log.connect(self._log)
        self.worker.ask.connect(self._on_ask)
        self.worker.finished_ok.connect(lambda: self.btn.setEnabled(True))
        self.worker.start()

    def _on_ask(self, kind, prefill, q):
        if kind == "operator_email":
            d = EmailDialog(prefill, self)
            q.put(d.edit.text().strip() if d.exec() and d.edit.text().strip() else None)
        else:
            d = WaveTypeDialog(self)
            q.put(d.values() if d.exec() and d.values() else None)
