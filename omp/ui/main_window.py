import time

from PySide6.QtCore import QThread, QTimer, Signal, Qt
from PySide6.QtWidgets import QApplication, QDockWidget, QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from .. import updater
from ..core import api, assign, settings
from ..core.fetcher import Cache, run_refresh
from ..core.session import WmsSession
from ..version import APP_NAME, CURRENT_VERSION
from .assign_panel import AssignPanel
from .picker_tab import PickerTab
from .setting_tab import SettingTab
from .theme import qss


class Job(QThread):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(self.progress.emit))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{CURRENT_VERSION}")
        self.resize(1280, 780)
        self.whs, self.snap, self.job, self.sync_job = None, None, None, None
        self.cfg = settings.load(None)
        self.cache = Cache()
        self.countdown, self.busy_text = 0, ""
        self.session = WmsSession(settings.APP_DIR / "chrome_profile")
        settings.APP_DIR.mkdir(parents=True, exist_ok=True)
        self.session.start()

        self.tabs = QTabWidget()
        self.picker = PickerTab()
        self.setting = SettingTab()
        self.tabs.addTab(self.picker, "Picker Manager")
        self.tabs.addTab(self.setting, "Setting")
        self.setCentralWidget(self.tabs)

        # Panel Assign (ẩn/hiện bên phải) — phần duy nhất ghi lên WMS
        self.assign = AssignPanel(self)
        self.dock = QDockWidget("Assign (ghi lên WMS)", self)
        self.dock.setWidget(self.assign)
        self.dock.setFeatures(QDockWidget.NoDockWidgetFeatures)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock)
        self.dock.hide()

        self.picker.refresh_requested.connect(self.refresh)
        self.picker.toggle_assign.connect(lambda: self.dock.setVisible(not self.dock.isVisible()))
        self.setting.saved.connect(self.on_saved)
        self.setting.sync_requested.connect(self.sync)
        self.apply_cfg()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        QTimer.singleShot(4000, lambda: updater.check(self))

    # ---------- cấu hình ----------
    def apply_cfg(self):
        QApplication.instance().setStyleSheet(qss(self.cfg["theme"]))
        self.picker.set_config(self.cfg)
        self.setting.set_config(self.cfg)
        self.assign.set_config(self.cfg)

    def save_operator_email(self, email):
        self.cfg["operator_email"] = email
        settings.save(self.whs, self.cfg)

    def on_saved(self, cfg):
        old = settings.structure_signature(self.cfg)
        self.cfg = cfg
        settings.save(self.whs, cfg)
        QApplication.instance().setStyleSheet(qss(cfg["theme"]))
        self.picker.set_config(cfg)
        self.assign.set_config(cfg)
        if settings.structure_signature(cfg) != old:
            self.refresh()

    # ---------- vòng lặp ----------
    def tick(self):
        s = self.session
        if s.state != "ready":
            msg = {"starting": "Đang mở Chrome...", "login": "Đăng nhập WMS trong cửa sổ Chrome vừa mở",
                   "need_whs": "Hãy chọn kho trên WMS", "closed": f"Chrome đã đóng — mở lại app. {s.error}"}
            self.picker.set_status(msg.get(s.state, s.state))
            return
        if s.whs and s.whs != self.whs:
            self.on_whs(s.whs)
            return
        if self.job and self.job.isRunning():
            self.picker.set_status(f"Kho {self.whs} · đang lấy dữ liệu: {self.busy_text}")
            return
        self.countdown -= 1
        if self.countdown <= 0:
            self.refresh()
            return
        up = f"cập nhật {self.picker.stamp(self.snap['ts'])}" if self.snap else "chưa có dữ liệu"
        self.picker.set_status(f"Kho {self.whs} · {up} · làm mới sau {self.countdown}s")

    def on_whs(self, whs):
        self.whs = whs
        self.cfg = settings.load(whs)
        self.cache = Cache(settings.load_json(whs, "opsid", {}))
        self.snap = None
        self.apply_cfg()
        if not (self.cfg["catalog"]["flow"] and self.cfg["catalog"]["zones"]):
            self.sync(then_refresh=True)
        else:
            self.refresh()

    def refresh(self):
        if not self.whs or (self.job and self.job.isRunning()):
            return
        whs, cfg = self.whs, self.cfg
        self.job = Job(lambda prog: run_refresh(self.session, whs, cfg, self.cache, prog,
                                                save_ops=lambda d: settings.save_json(whs, "opsid", d)))
        self.job.progress.connect(lambda t: setattr(self, "busy_text", t))
        self.job.done.connect(self._refreshed)
        self.job.failed.connect(self._refresh_failed)
        self.job.start()

    def _refreshed(self, snap):
        if snap["whs"] != self.whs:
            return
        self.snap = snap
        self.countdown = self.cfg["refresh_min"] * 60
        self.picker.set_snapshot(snap)

    def _refresh_failed(self, msg):
        self.countdown = self.cfg["refresh_min"] * 60
        self.picker.set_status(f"Kho {self.whs} · LỖI: {msg}")

    def sync(self, then_refresh=False):
        if not self.whs or (self.sync_job and self.sync_job.isRunning()):
            return
        whs = self.whs

        def work(prog):
            prog("Sync rule...")
            zones, clusters = assign.zone_dropdown(self.session)
            return {"flow": api.list_flow_groups(self.session), "dyn": api.list_dyn_groups(self.session, whs),
                    "zones": zones, "clusters": clusters}

        self.sync_job = Job(work)
        self.sync_job.done.connect(lambda cat: self._synced(whs, cat, then_refresh))
        self.sync_job.failed.connect(self._refresh_failed)
        self.sync_job.start()

    def _synced(self, whs, cat, then_refresh):
        if whs != self.whs:
            return
        self.cfg["catalog"] = cat
        settings.save(whs, self.cfg)
        self.setting.set_config(self.cfg)
        self.assign.set_config(self.cfg)
        if then_refresh:
            self.refresh()

    def closeEvent(self, e):
        self.session.stop()
        super().closeEvent(e)
