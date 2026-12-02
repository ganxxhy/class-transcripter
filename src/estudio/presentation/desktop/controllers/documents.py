"""Document export, clipboard and diagnostics actions.

The controller supplies state and scheduling; operations do not own a QObject.
"""
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QFileDialog
from .. import diagnostics
from estudio.presentation.desktop.models import documents as documents_model


def report_draft(controller, message):
    from PySide6.QtCore import qVersion
    from estudio.version import VERSION
    try:
        return diagnostics.draft(message, VERSION, qVersion(), model=controller._settings.get("model"), device=controller._settings.get("device"))
    except ValueError as exc:
        controller.message.emit(str(exc), True)
        return {}


def open_issue(controller, title, body):
    from PySide6.QtGui import QDesktopServices
    if not QDesktopServices.openUrl(QUrl(diagnostics.issue_url(title, body))):
        controller.message.emit("No se pudo abrir el navegador.", True)


def copy_text(controller, text):
    QApplication.clipboard().setText(text)
    controller.message.emit("Copiado al portapapeles.", False)


def export_text(controller, text, suffix):
    if not text:
        return
    extension = ".md" if suffix == "md" else ".txt"
    path, _ = QFileDialog.getSaveFileName(None, "Guardar clase", "clase" + extension, "Markdown (*.md)" if suffix == "md" else "Texto (*.txt)")
    if path:
        try:
            Path(path).write_text(text, encoding="utf-8")
            controller.message.emit("Archivo guardado.", False)
        except OSError as exc:
            controller.message.emit(str(exc), True)


def export_pdf(controller, text, is_markdown):
    if not text:
        return
    from PySide6.QtGui import QTextDocument, QPageSize, QPageLayout
    from PySide6.QtCore import QMarginsF
    from PySide6.QtPrintSupport import QPrinter
    path, _ = QFileDialog.getSaveFileName(None, "Guardar clase en PDF", "clase.pdf", "PDF (*.pdf)")
    if not path:
        return
    if not path.lower().endswith(".pdf"):
        path += ".pdf"
    try:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageMargins(QMarginsF(18, 18, 18, 18), QPageLayout.Unit.Millimeter)
        document = QTextDocument()
        if is_markdown:
            document.setHtml(documents_model.printable_html(text))
        else:
            document.setPlainText(text)
        document.print_(printer)
        if not Path(path).is_file() or not Path(path).stat().st_size:
            raise OSError("No se pudo escribir el PDF.")
        controller.message.emit("PDF guardado.", False)
    except Exception as exc:
        controller.message.emit(str(exc), True)
