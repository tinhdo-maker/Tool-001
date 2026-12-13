"""Kiểu hiển thị riêng cho IC, giới hạn ở các widget của dashboard."""
from PySide6.QtGui import QColor

DARK = dict(
    bg="#0F162A", panel="#121C31", side="#121E35", tile="#15203A",
    control="#1C2A45", border="#2D405F", edge="#394F70", hover="#233653",
    text="#DFE9FC", sub="#A8BAD6", title="#CBDBF8", value="#F6FAFF",
    accent="#81C9FF", selected="#19466B", amber="#F7A641", gold="#FFC35E",
    warm1="#684916", warm2="#3D3426", warmText="#FFF1C4", field="#111B2F",
    stripe="#142138", thumb="#425879", excel="#49D6A2", load="#FEAE4D",
    loadHover="#FFC176", loadText="#2C1B03", disabled="#768AA8",
)
LIGHT = dict(
    bg="#F1F5FB", panel="#FFFFFF", side="#FFFFFF", tile="#F6F9FE",
    control="#EDF3FB", border="#D3DEED", edge="#BECFE5", hover="#E3EDFB",
    text="#172D4D", sub="#4D6483", title="#163054", value="#132D52",
    accent="#1469AD", selected="#E0F1FF", amber="#D3780D", gold="#D48918",
    warm1="#FFF3CE", warm2="#FFE4A1", warmText="#6A4100", field="#FAFCFF",
    stripe="#F6F9FD", thumb="#98AFCE", excel="#13825D", load="#FFAD43",
    loadHover="#FFC370", loadText="#2C1B03", disabled="#8092AA",
)

# Mỗi thẻ dùng hai màu nền, một màu viền, màu đĩa tròn và màu nét biểu tượng.
CARDS = {
    "box":     ("#1354B5", "#0B2955", "#37B7F5", "#165AB5", "#58D1FF"),
    "truck":   ("#08795A", "#103C39", "#37C6A0", "#0B805F", "#58E9BA"),
    "percent": ("#7826BA", "#3B1C69", "#C678F3", "#812EB8", "#E599FF"),
}


def dashboard_colors(pal):
    return DARK if QColor(pal["bg"]).lightness() < 128 else LIGHT


def dashboard_qss(colors):
    return """
    QWidget#icPage { background:%(bg)s; }
    QFrame#icSummary, QFrame#icStages {
        background:%(panel)s; border:1px solid %(border)s; border-radius:11px;
    }
    QFrame#icStages { background:%(side)s; }
    QFrame#icLine { background:%(border)s; border:0; }
    QLabel#icTitle, QLabel#icSubtitle, QLabel#icLegend, QLabel#icCount,
    QLabel#icRange, QLabel#icText, QLabel#icStageValue, QLabel#icStageName,
    QLabel#icStageIcon, QLabel#icContext {
        background:transparent; border:0; padding:0; color:%(sub)s; font-size:12px;
    }
    QLabel#icTitle { font-size:21px; font-weight:bold; color:%(title)s; }
    QLabel#icLegend { font-size:11px; font-weight:bold; color:%(title)s; }
    QLabel#icRange, QLabel#icText { color:%(title)s; }
    QLabel#icStageValue { font-size:17px; font-weight:bold; color:%(value)s; }
    QLabel#icStageName { font-size:11px; color:%(title)s; }
    QLabel#icFooter {
        background:%(panel)s; color:%(sub)s; border:1px solid %(border)s;
        border-radius:7px; padding:5px 10px; font-size:12px;
    }
    QPushButton#icAction, QPushButton#icFold, QPushButton#icLoad,
    QPushButton#icChip, QPushButton#icPeriod, QPushButton#icStage {
        background:%(control)s; border:1px solid %(edge)s; color:%(text)s;
        padding:3px 9px; font-size:12px; border-radius:6px; font-weight:normal;
    }
    QPushButton#icAction:hover, QPushButton#icFold:hover, QPushButton#icStage:hover,
    QPushButton#icPeriod:hover, QPushButton#icChip:hover {
        background:%(hover)s; border-color:%(accent)s;
    }
    QPushButton#icAction:focus, QPushButton#icPeriod:focus, QPushButton#icStage:focus,
    QPushButton#icFold:focus { border-color:%(accent)s; }
    QPushButton#icPeriod { padding:1px; border-radius:9px; }
    QPushButton#icPeriod:checked {
        background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 %(warm1)s,stop:1 %(warm2)s);
        color:%(warmText)s; border:2px solid %(gold)s; padding:0; font-weight:bold;
    }
    QPushButton#icStage {
        padding:0; background:%(tile)s; border:1px solid %(border)s; border-radius:7px;
    }
    QPushButton#icStage:hover { background:%(hover)s; border-color:%(accent)s; }
    QPushButton#icStage:checked { background:%(tile)s; border:2px solid %(amber)s; }
    QPushButton#icLoad { background:%(load)s; color:%(loadText)s; border-color:%(load)s; font-weight:bold; }
    QPushButton#icLoad:hover { background:%(loadHover)s; border-color:%(loadHover)s; }
    QPushButton#icLoad:disabled, QPushButton#icAction:disabled {
        color:%(disabled)s; background:%(tile)s; border-color:%(border)s;
    }
    QPushButton#icChip { background:%(selected)s; color:%(accent)s; border-color:%(accent)s; font-weight:bold; }
    QPushButton#icChip:hover { border-color:%(text)s; }
    QPushButton#icFold { color:%(title)s; padding:1px 8px; font-size:11px; }
    QComboBox#icChoice, QDateEdit#icDate, QLineEdit#icSearch {
        background:%(field)s; color:%(text)s; border:1px solid %(edge)s;
        border-radius:6px; padding:3px 7px; font-size:12px; selection-background-color:#215B90;
        selection-color:white;
    }
    QDateEdit#icDate QLineEdit { background:transparent; border:0; padding:0; color:%(text)s; }
    QComboBox#icChoice::drop-down, QDateEdit#icDate::drop-down {
        background:transparent; border:0; width:21px;
    }
    QComboBox#icChoice::down-arrow, QDateEdit#icDate::down-arrow {
        image:none; width:0; height:0;
    }
    QLineEdit#icSearch { background:%(panel)s; border-radius:17px; padding:4px 10px; }
    QComboBox#icChoice:focus, QDateEdit#icDate:focus, QLineEdit#icSearch:focus { border-color:%(accent)s; }
    QComboBox#icChoice QAbstractItemView {
        background:%(panel)s; color:%(text)s; border:1px solid %(edge)s;
        selection-background-color:%(selected)s; selection-color:%(text)s;
    }
    QTableView#icOrders {
        background:%(panel)s; alternate-background-color:%(stripe)s; color:%(text)s;
        border:1px solid %(border)s; border-radius:8px; gridline-color:%(border)s;
        selection-background-color:%(selected)s; selection-color:%(value)s; font-size:12px;
    }
    QTableView#icOrders::item { padding:0 7px; border:0; border-bottom:1px solid %(border)s; }
    QTableView#icOrders::item:hover:!selected { background:%(hover)s; }
    QTableView#icOrders QScrollBar { background:%(panel)s; border:0; margin:0; }
    QTableView#icOrders QScrollBar:horizontal { height:10px; }
    QTableView#icOrders QScrollBar:vertical { width:10px; }
    QTableView#icOrders QScrollBar::handle {
        background:%(thumb)s; min-width:27px; min-height:27px; border-radius:4px;
    }
    QTableView#icOrders QScrollBar::add-line, QTableView#icOrders QScrollBar::sub-line {
        width:0; height:0; border:none;
    }
    QTableView#icOrders QScrollBar::add-page, QTableView#icOrders QScrollBar::sub-page {
        background:transparent;
    }
    """ % colors
