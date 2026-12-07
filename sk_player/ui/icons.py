"""Vector icon helper rendered directly via QPainter for crisp DPI-aware UI icons."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def draw_icon(name: str, color: str = "#2C2C2C", size: int = 18) -> QIcon:
    """Create a crisp QIcon painted at 2x resolution for the given icon name."""
    scale = 2
    px = size * scale
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.scale(scale, scale)

    c = QColor(color)
    pen = QPen(c, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(c)

    s = float(size)
    m = s * 0.22

    if name == "play":
        path = QPainterPath()
        path.moveTo(m + 2, m - 0.5)
        path.lineTo(s - m + 1.5, s / 2.0)
        path.lineTo(m + 2, s - m + 0.5)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "pause":
        w = s * 0.16
        painter.drawRoundedRect(QRectF(m + 1, m, w, s - 2 * m), 1.0, 1.0)
        painter.drawRoundedRect(QRectF(s - m - w - 1, m, w, s - 2 * m), 1.0, 1.0)
    elif name == "stop":
        painter.drawRoundedRect(QRectF(m + 0.5, m + 0.5, s - 2 * m - 1, s - 2 * m - 1), 1.5, 1.5)
    elif name in ("prev", "skip_back"):
        painter.drawRect(QRectF(m, m + 0.5, 2.0, s - 2 * m - 1))
        for offset in (0.0, s * 0.28):
            path = QPainterPath()
            x_tip = m + 2.2 + offset
            x_base = min(s - m, x_tip + s * 0.28)
            path.moveTo(x_tip, s / 2.0)
            path.lineTo(x_base, m + 0.8)
            path.lineTo(x_base, s - m - 0.8)
            path.closeSubpath()
            painter.drawPath(path)
    elif name in ("next", "skip_forward"):
        painter.drawRect(QRectF(s - m - 2.0, m + 0.5, 2.0, s - 2 * m - 1))
        for offset in (0.0, s * 0.28):
            path = QPainterPath()
            x_tip = s - m - 2.2 - offset
            x_base = max(m, x_tip - s * 0.28)
            path.moveTo(x_tip, s / 2.0)
            path.lineTo(x_base, m + 0.8)
            path.lineTo(x_base, s - m - 0.8)
            path.closeSubpath()
            painter.drawPath(path)
    elif name == "fullscreen":
        painter.setBrush(Qt.NoBrush)
        b = 4.2
        l, t, r, bot = m, m, s - m, s - m
        # Top-left
        painter.drawLine(QPointF(l, t + b), QPointF(l, t))
        painter.drawLine(QPointF(l, t), QPointF(l + b, t))
        # Top-right
        painter.drawLine(QPointF(r - b, t), QPointF(r, t))
        painter.drawLine(QPointF(r, t), QPointF(r, t + b))
        # Bottom-left
        painter.drawLine(QPointF(l, bot - b), QPointF(l, bot))
        painter.drawLine(QPointF(l, bot), QPointF(l + b, bot))
        # Bottom-right
        painter.drawLine(QPointF(r - b, bot), QPointF(r, bot))
        painter.drawLine(QPointF(r, bot), QPointF(r, bot - b))
    elif name == "effects":
        painter.setBrush(c)
        for idx, frac in enumerate((0.28, 0.5, 0.72)):
            x = s * frac
            painter.drawLine(QPointF(x, m), QPointF(x, s - m))
            ky = m + (s - 2 * m) * (0.3 if idx != 1 else 0.68)
            painter.drawEllipse(QPointF(x, ky), 2.1, 2.1)
    elif name == "playlist":
        painter.setBrush(Qt.NoBrush)
        for y in (s * 0.30, s * 0.50, s * 0.70):
            painter.drawLine(QPointF(m, y), QPointF(s - m, y))
    elif name == "loop":
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(m, m + 1.5, s - 2 * m, s - 2 * m - 3), 3.0, 3.0)
        path = QPainterPath()
        path.moveTo(s - m - 3.5, m + 1.5)
        path.lineTo(s - m + 0.5, m + 1.5)
        path.lineTo(s - m - 1.5, m - 1.2)
        painter.drawPath(path)
    elif name == "shuffle":
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(QPointF(m, m + 1), QPointF(s - m, s - m - 1))
        painter.drawLine(QPointF(m, s - m - 1), QPointF(s - m, m + 1))
    elif name in ("volume", "mute"):
        cone = QPainterPath()
        cy = s / 2.0
        cone.moveTo(m, cy - 2.2)
        cone.lineTo(m + 3.2, cy - 2.2)
        cone.lineTo(m + 6.5, cy - 5.0)
        cone.lineTo(m + 6.5, cy + 5.0)
        cone.lineTo(m + 3.2, cy + 2.2)
        cone.lineTo(m, cy + 2.2)
        cone.closeSubpath()
        painter.drawPath(cone)
        painter.setBrush(Qt.NoBrush)
        if name == "mute":
            painter.setPen(QPen(QColor("#C42B1C"), 1.8, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(s - m - 3.5, cy - 3.0), QPointF(s - m + 0.5, cy + 3.0))
            painter.drawLine(QPointF(s - m + 0.5, cy - 3.0), QPointF(s - m - 3.5, cy + 3.0))
        else:
            painter.drawArc(QRectF(m + 6.2, cy - 3.2, 4.2, 6.4), -60 * 16, 120 * 16)
            painter.drawArc(QRectF(m + 7.2, cy - 5.2, 6.6, 10.4), -60 * 16, 120 * 16)
    elif name == "open_file":
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(m, m + 1.5, s - 2 * m, s - 2 * m - 1.5), 1.5, 1.5)
        painter.drawLine(QPointF(m, m + 3.5), QPointF(s * 0.45, m + 3.5))
    elif name == "snapshot":
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(m, m + 1.5, s - 2 * m, s - 2 * m - 2), 2.0, 2.0)
        painter.drawEllipse(QPointF(s / 2.0, s / 2.0 + 0.5), 2.6, 2.6)
    else:
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(s / 2.0, s / 2.0), s * 0.28, s * 0.28)

    painter.end()
    return QIcon(pixmap)
