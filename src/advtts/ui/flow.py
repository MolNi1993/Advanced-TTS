"""Umbrechendes Layout für Knopfleisten (schmale/hochkant gestellte Bildschirme)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QTextDocument
from PySide6.QtWidgets import QDialog, QLabel, QLayout, QSizePolicy, QStyle, QWidget, QWidgetItem


class FlowLayout(QLayout):
    """Ordnet Widgets nebeneinander an und bricht in die nächste Zeile um, wenn der Platz fehlt.

    Ein Widget mit ``stretch=True`` füllt den Rest seiner Zeile (z. B. eine Fortschrittsleiste).
    """

    def __init__(self, parent: QWidget | None = None, spacing: int = 6):
        super().__init__(parent)
        self._items: list = []
        self._stretch: set[int] = set()
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    # --- API
    def addWidget(self, w: QWidget, stretch: bool = False) -> None:  # noqa: N802
        self.addChildWidget(w)
        item = QWidgetItem(w)
        self._items.append(item)
        if stretch:
            self._stretch.add(id(item))
        self.invalidate()

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):  # noqa: N802
        if 0 <= i < len(self._items):
            item = self._items.pop(i)
            self._stretch.discard(id(item))
            return item
        return None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._layout(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        w = sum(i.sizeHint().width() for i in self._visible()) + self.spacing() * max(0, len(self._visible()) - 1)
        h = max((i.sizeHint().height() for i in self._visible()), default=0)
        m = self.contentsMargins()
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self) -> QSize:  # noqa: N802
        s = QSize()
        for i in self._visible():
            s = s.expandedTo(i.minimumSize()).expandedTo(QSize(i.sizeHint().width(), 0))
        m = self.contentsMargins()
        return QSize(s.width() + m.left() + m.right(), self.heightForWidth(max(s.width(), 1)) if self._items else 0)

    # --- intern
    def _visible(self):
        return [i for i in self._items if i.widget() is None or not i.widget().isHidden()]

    def _layout(self, rect: QRect, apply: bool) -> int:
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        sp = self.spacing()
        lines: list[list] = []
        line: list = []
        used = 0
        for item in self._visible():
            iw = item.sizeHint().width()
            if id(item) in self._stretch:
                iw = max(item.minimumSize().width(), 120)
            need = iw if not line else used + sp + iw
            if line and need > r.width():
                lines.append(line)
                line, used = [item], iw
            else:
                line.append(item)
                used = need
        if line:
            lines.append(line)
        y = r.y()
        for ln in lines:
            h = max(i.sizeHint().height() for i in ln)
            widths = [i.sizeHint().width() for i in ln]
            stretch_idx = [k for k, i in enumerate(ln) if id(i) in self._stretch]
            free = r.width() - (sum(widths) + sp * (len(ln) - 1))
            if stretch_idx:
                for k in stretch_idx:
                    widths[k] = max(0, widths[k] + free // len(stretch_idx))
            if apply:
                pw = self.parentWidget()
                direction = pw.layoutDirection() if pw is not None else Qt.LeftToRight
                x = r.x()
                for i, w in zip(ln, widths):
                    w = min(w, r.width())
                    g = QRect(QPoint(x, y + (h - i.sizeHint().height()) // 2), QSize(w, i.sizeHint().height()))
                    # Rechts-nach-links-Sprachen (Arabisch, Urdu): Anordnung spiegeln
                    i.setGeometry(QStyle.visualRect(direction, r, g))
                    x += w + sp
            y += h + sp
        return y - sp - r.y() + m.top() + m.bottom() if lines else 0


def flow_widget(*widgets, stretch_last: bool = False, spacing: int = 6) -> QWidget:
    holder = QWidget()
    fl = FlowLayout(holder, spacing)
    for k, w in enumerate(widgets):
        fl.addWidget(w, stretch=stretch_last and k == len(widgets) - 1)
    sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    sp.setHeightForWidth(True)
    holder.setSizePolicy(sp)
    return holder


class DialogFitter(QObject):
    """Hält Dialoge innerhalb des sichtbaren Bildschirmbereichs (z. B. hochkant gestellte Monitore)."""

    def eventFilter(self, obj, ev):  # noqa: N802
        if ev.type() == QEvent.Show and isinstance(obj, QDialog) and obj.isWindow():
            try:
                scr = obj.screen() or QGuiApplication.primaryScreen()
                avail = scr.availableGeometry()
                maxw, maxh = int(avail.width() * 0.96), int(avail.height() * 0.92)
                w = min(obj.width(), maxw)
                h = min(obj.height(), maxh)
                if (w, h) != (obj.width(), obj.height()):
                    obj.resize(w, h)
                fg = obj.frameGeometry()
                x = min(max(fg.x(), avail.left()), avail.right() - fg.width() + 1)
                y = min(max(fg.y(), avail.top()), avail.bottom() - fg.height() + 1)
                if (x, y) != (fg.x(), fg.y()):
                    obj.move(max(x, avail.left()), max(y, avail.top()))
            except Exception:
                pass
        return False


def fit_wrapped_labels(root: QWidget) -> None:
    """Umbrechende Texte vollständig anzeigen: Mindesthöhe aus dem tatsächlichen Textlayout.

    Bei Schriften mit Ersatzschriftart (z. B. Devanagari) unterschätzt QLabel die Zeilenhöhe; die Texte würden
    dann über den Rand hinausragen. Gemessen wird deshalb mit QTextDocument (wie beim Zeichnen).
    """
    for lab in root.findChildren(QLabel):
        try:
            if not lab.wordWrap() or not lab.text():
                continue
            cm = lab.contentsMargins()
            w = lab.width() - 2 * lab.margin() - cm.left() - cm.right()
            if w < 50:
                continue
            doc = QTextDocument()
            doc.setDefaultFont(lab.font())
            if Qt.mightBeRichText(lab.text()):
                doc.setHtml(lab.text())
            else:
                doc.setPlainText(lab.text())
            doc.setTextWidth(w)
            h = int(doc.size().height()) + 2 * lab.margin() + cm.top() + cm.bottom() + 4
            if h != lab.minimumHeight():
                lab.setMinimumHeight(h)
        except Exception:
            pass
