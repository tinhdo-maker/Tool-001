# Tông xanh Man City: sáng = xanh-trắng, tối = xanh-đen
PAL = {
    "light": dict(bg="#F3F7FC", panel="#FFFFFF", text="#10243E", sub="#5B6B80", primary="#6CABDD",
                  navy="#1C2C5B", border="#D5E2F0",
                  green_border="#1B8E3E", green_bg=["#E6F7EA", "#C9EDD4"],
                  red_border="#C62828", red_bg=["#FDEDED", "#F9D2D2", "#F3B3B3"]),
    "dark": dict(bg="#0A1424", panel="#101F36", text="#E6EEF8", sub="#8FA3BD", primary="#6CABDD",
                 navy="#1C2C5B", border="#1F3556",
                 green_border="#3DBE62", green_bg=["#12301F", "#17432A"],
                 red_border="#EF5350", red_bg=["#3A1B1E", "#4E1F23", "#672529"]),
}


def qss(theme):
    p = PAL[theme]
    return f"""
QWidget {{ background: {p['bg']}; color: {p['text']}; font-size: 13px; }}
QTabWidget::pane {{ border: 1px solid {p['border']}; border-radius: 8px; }}
QTabBar::tab {{ background: {p['panel']}; padding: 8px 18px; border: 1px solid {p['border']};
               border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px; }}
QTabBar::tab:selected {{ background: {p['primary']}; color: white; font-weight: bold; }}
QPushButton {{ background: {p['primary']}; color: white; border: none; border-radius: 6px; padding: 6px 14px; font-weight: bold; }}
QPushButton:hover {{ background: {p['navy']}; }}
QPushButton:disabled {{ background: {p['border']}; color: {p['sub']}; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QListWidget, QTableWidget {{
    background: {p['panel']}; border: 1px solid {p['border']}; border-radius: 6px; padding: 3px; }}
QHeaderView::section {{ background: {p['panel']}; border: none; padding: 4px; font-weight: bold; }}
QGroupBox {{ border: 1px solid {p['border']}; border-radius: 8px; margin-top: 12px; padding-top: 10px; font-weight: bold; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {p['primary']}; }}
QScrollArea {{ border: none; }}
"""
