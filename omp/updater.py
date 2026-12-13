"""Auto-update kiểu IntraCity: đọc version.json (repo GitHub công khai) -> hỏi -> tải .exe từ Releases -> apply_update.bat."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QLabel, QMessageBox,
                               QProgressDialog, QVBoxLayout)

from .version import CURRENT_VERSION

REPO = "tinhdo-maker/Tool-001"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/main/version.json"
ALLOWED_PREFIX = f"https://github.com/{REPO}/releases/download/"
UA = {"User-Agent": "OutboundMasterPicking-Updater", "Cache-Control": "no-cache"}


def parse_version(v):
    """So theo số (tuple), không so chuỗi: '0.10.0' > '0.9.0'."""
    nums = [int(x) for x in re.findall(r"\d+", str(v))[:4]]
    return tuple(nums + [0] * (3 - len(nums)))


def is_newer(remote, local=CURRENT_VERSION):
    return parse_version(remote) > parse_version(local)


def compact_changelog(changelog, max_items=2, max_chars=105):
    """Lấy tối đa 2 ý đầu của phiên bản mới, bỏ toàn bộ lịch sử cũ."""
    header = re.compile(r"^v?\d+(?:\.\d+){1,3}(?:\s*:\s*(.*))?$", re.IGNORECASE)
    items = []
    in_first_section = False
    for raw in str(changelog or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        match = header.match(line)
        if match:
            if in_first_section:
                break
            in_first_section = True
            line = (match.group(1) or "").strip()
            if not line:
                continue
        elif not in_first_section:
            in_first_section = True
        line = re.sub(r"^[-•]\s*", "", line).strip()
        if line:
            items.append(line[:max_chars - 1].rstrip() + "…" if len(line) > max_chars else line)
        if len(items) >= max_items:
            break
    if not items:
        return "Bản cập nhật có một số cải tiến mới."
    return "\n".join(f"• {item}" for item in items)


class CheckThread(QThread):
    found = Signal(dict)

    def run(self):
        try:   # ?t= để vượt cache vài phút của raw.githubusercontent.com
            req = urllib.request.Request(f"{VERSION_URL}?t={int(time.time())}", headers=UA)
            with urllib.request.urlopen(req, timeout=10) as r:
                info = json.loads(r.read().decode("utf-8"))
            if is_newer(info["version"]) and str(info.get("download_url", "")).startswith(ALLOWED_PREFIX):
                self.found.emit(info)
        except Exception:  # noqa: BLE001  — im lặng: không có mạng/GitHub thì bỏ qua
            pass


class DownloadThread(QThread):
    progress = Signal(int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, url, sha256=""):
        super().__init__()
        self.url, self.sha = url, (sha256 or "").lower()
        self.cancel = False

    def run(self):
        dest = os.path.join(tempfile.gettempdir(), "OutboundMasterPicking_update.exe")
        try:
            h = hashlib.sha256()
            with urllib.request.urlopen(urllib.request.Request(self.url, headers=UA), timeout=30) as r, open(dest, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while not self.cancel:
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk); h.update(chunk); got += len(chunk)
                    if total:
                        self.progress.emit(int(got * 100 / total))
            if self.cancel:
                return
            if got < 1_000_000:
                raise ValueError("File tải về quá nhỏ — link Release sai?")
            if self.sha and h.hexdigest() != self.sha:
                raise ValueError("Sai mã SHA-256 — file tải về không khớp bản phát hành, đã hủy cập nhật")
            self.done.emit(dest)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


BAT = r'''@echo off
setlocal
set "TARGET=%~1"
set "NEW=%~2"
set /a n=0
:retry
set /a n+=1
timeout /t 1 /nobreak >nul
move /Y "%NEW%" "%TARGET%" >nul 2>&1
if errorlevel 1 (
  if %n% lss 90 goto retry
  exit /b 1
)
start "" "%TARGET%"
(goto) 2>nul & del "%~f0"
'''


def apply_and_restart(new_exe):
    bat = os.path.join(tempfile.gettempdir(), "apply_update.bat")
    with open(bat, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(BAT)
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(["cmd", "/c", bat, sys.executable, new_exe], creationflags=flags, close_fds=True)
    QApplication.instance().quit()


def check(parent):
    """Gọi 1 lần khi mở app. Giữ tham chiếu thread trên parent để không bị GC."""
    parent._upd = CheckThread()
    parent._upd.found.connect(lambda info: _ask(parent, info))
    parent._upd.start()


def _ask(parent, info):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Có bản cập nhật")
    dialog.setModal(True)
    dialog.setFixedSize(520, 290)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(22, 20, 22, 16)
    layout.setSpacing(12)

    version_label = QLabel(f"Bản mới {info['version']} (đang dùng {CURRENT_VERSION})")
    version_label.setStyleSheet("font-size: 15px; font-weight: 600;")
    layout.addWidget(version_label)

    notes_label = QLabel(compact_changelog(info.get("changelog")))
    notes_label.setWordWrap(True)
    notes_label.setMaximumHeight(120)
    layout.addWidget(notes_label)

    layout.addStretch(1)
    layout.addWidget(QLabel("Cập nhật phiên bản mới ngay?"))
    buttons = QDialogButtonBox()
    update_button = buttons.addButton("Cập nhật ngay", QDialogButtonBox.AcceptRole)
    later_button = buttons.addButton("Để sau", QDialogButtonBox.RejectRole)
    update_button.setDefault(True)
    update_button.clicked.connect(dialog.accept)
    later_button.clicked.connect(dialog.reject)
    layout.addWidget(buttons)

    if dialog.exec() != QDialog.Accepted:
        return
    if not getattr(sys, "frozen", False):
        QMessageBox.information(parent, "Cập nhật", f"Đang chạy từ mã nguồn — tự tải bản mới ở:\n{info['download_url']}")
        return
    dlg = QProgressDialog("Đang tải bản cập nhật...", "Hủy", 0, 100, parent)
    dlg.setWindowTitle("Cập nhật")
    t = DownloadThread(info["download_url"], info.get("sha256", ""))
    parent._dl = t
    t.progress.connect(dlg.setValue)
    dlg.canceled.connect(lambda: setattr(t, "cancel", True))
    t.failed.connect(lambda m: (dlg.close(), QMessageBox.warning(parent, "Cập nhật lỗi", m)))
    t.done.connect(lambda p: (dlg.close(), apply_and_restart(p)))
    t.start()
    dlg.show()
