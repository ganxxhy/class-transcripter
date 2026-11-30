"""Render the bundled vector icons with the current semantic foreground color."""
from pathlib import Path
import re

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer


class IconProvider(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.icons = {p.stem: p.read_bytes() for p in (Path(__file__).parent / "icons").glob("*.svg")}

    def requestImage(self, identifier, size, requestedSize):
        name, _, tint = identifier.partition("/")
        width = requestedSize.width() if requestedSize.width() > 0 else 24
        height = requestedSize.height() if requestedSize.height() > 0 else 24
        width, height = min(512, width), min(512, height)
        image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        if size is not None:
            size.setWidth(width)
            size.setHeight(height)
        source = self.icons.get(name)
        if source is not None and re.fullmatch(r"[0-9a-fA-F]{6}", tint):
            # The sun is a brand mark; all monochrome icons share the accent.
            if name != "sun":
                source = source.replace(b"#2563EB", b"#" + tint.encode("ascii"))
            renderer = QSvgRenderer(QByteArray(source))
            painter = QPainter(image)
            renderer.render(painter, QRectF(0, 0, width, height))
            painter.end()
        return image
