"""Frozen application entry point and conversion smoke test."""
import os
import sys
from pathlib import Path

_DLL_DIR = None
if sys.platform == "win32" and getattr(sys, "frozen", False):
    _DLL_DIR = os.add_dll_directory(str(Path(sys._MEIPASS)))
elif sys.platform == "win32":
    os.environ.setdefault("WEASYPRINT_DLL_DIRECTORIES", r"C:\msys64\mingw64\bin")

import ervabelge

if __name__ == "__main__":
    if "--smoke" in sys.argv:
        pdf, _, _ = ervabelge.xml_pdf(b"<Invoice><ID>DEMO-001</ID></Invoice>")
        assert pdf.startswith(b"%PDF")
        doc = ervabelge.pdfium.PdfDocument(pdf)
        assert len(doc) > 0
        bitmap = doc[0].render(scale=1)
        assert bitmap.width > 0
        bitmap.close()
        doc.close()
    else:
        ervabelge.App().mainloop()
