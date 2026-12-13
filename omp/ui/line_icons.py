"""Biểu tượng nét đơn trên lưới 24 px. Không phụ thuộc font emoji của Windows."""
from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def line_icon(name, color, size=16):
    return QIcon(line_pixmap(name, color, size))


def line_pixmap(name, color, size):
    pixmap = QPixmap(size * 3, size * 3)
    pixmap.setDevicePixelRatio(3)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    p.setPen(QPen(QColor(color), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)

    def stroke(*points, closed=False):
        path = QPainterPath(QPointF(*points[0]))
        for xy in points[1:]:
            path.lineTo(*xy)
        if closed:
            path.closeSubpath()
        p.drawPath(path)

    def circle(x, y, r):
        p.drawEllipse(QPointF(x, y), r, r)

    try:
        if name == "gear":
            rim = []
            for tooth in range(8):
                for offset, radius in ((-15, 7.8), (-9, 10.2), (9, 10.2), (15, 7.8)):
                    a = (45 * tooth + offset) * pi / 180
                    rim.append((12 + radius * cos(a), 12 + radius * sin(a)))
            stroke(*rim, closed=True)
            circle(12, 12, 3.4)
        elif name == "box":
            stroke((12, 2), (21, 7), (21, 17), (12, 22), (3, 17), (3, 7), closed=True)
            stroke((3, 7), (12, 12), (21, 7))
            stroke((12, 12), (12, 22))
            stroke((7.5, 4.5), (16.5, 9.5))
        elif name == "truck":
            stroke((4, 17), (2, 17), (2, 5), (14, 5), (14, 17), (8, 17))
            stroke((14, 9), (18, 9), (22, 14), (22, 17), (20, 17))
            stroke((14, 17), (16, 17))
            circle(6, 17.5, 2)
            circle(18, 17.5, 2)
        elif name == "percent":
            circle(6.5, 6.5, 3)
            circle(17.5, 17.5, 3)
            stroke((4, 20), (20, 4))
        elif name == "search":
            circle(10.5, 10.5, 7)
            stroke((16, 16), (21, 21))
        elif name == "sheet":
            p.drawRoundedRect(QRectF(3, 2, 18, 20), 2, 2)
            stroke((3, 9), (21, 9))
            stroke((3, 15), (21, 15))
            stroke((10, 2), (10, 22))
        elif name == "copy":
            p.drawRoundedRect(QRectF(8, 8, 13, 13), 2, 2)
            stroke((4, 16), (3, 16), (3, 3), (16, 3), (16, 4))
        elif name == "chart":
            for x, h in ((3, 6), (10, 11), (17, 17)):
                p.drawRoundedRect(QRectF(x, 21 - h, 4, h), 1, 1)
        elif name == "grid":
            for x in (3, 14):
                for y in (3, 14):
                    p.drawRoundedRect(QRectF(x, y, 7, 7), 1, 1)
        elif name == "more":
            p.setBrush(QColor(color))
            p.setPen(Qt.NoPen)
            for x in (5, 12, 19):
                circle(x, 12, 1.8)
        elif name in ("up", "down"):
            a, b = (15, 9) if name == "up" else (9, 15)
            stroke((5, a), (12, b), (19, a))
        else:
            raise ValueError(name)
    finally:
        p.end()
    return pixmap
