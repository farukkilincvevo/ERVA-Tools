"""Frozen application entry point and conversion smoke test."""
import os
import sys
import tempfile
from xml.sax.saxutils import escape
from pathlib import Path

_DLL_DIR = None
_FONT_CONFIG = None
if sys.platform == "win32":
    if getattr(sys, "frozen", False):
        native = Path(sys._MEIPASS) / "pango"
        os.environ["WEASYPRINT_DLL_DIRECTORIES"] = str(native)
        # Fontconfig uses Windows fonts without an MSYS2 installation.
        _FONT_CONFIG = tempfile.TemporaryDirectory(prefix="ervabelge-fonts-")
        config = Path(_FONT_CONFIG.name) / "fonts.conf"
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        config.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd"><fontconfig><dir>' +
                          escape(fonts.as_posix()) + '</dir><cachedir>' +
                          escape(Path(_FONT_CONFIG.name).as_posix()) +
                          '</cachedir></fontconfig>', encoding="utf-8")
        os.environ["FONTCONFIG_FILE"] = str(config)
        os.environ["FONTCONFIG_PATH"] = str(config.parent)
    else:
        native = Path(os.environ.get("WEASYPRINT_DLL_DIRECTORIES", r"C:\msys64\mingw64\bin"))
    if native.is_dir():
        _DLL_DIR = os.add_dll_directory(str(native))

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
        # Confirm the packaged desktop GUI can actually initialize.
        if sys.platform == "win32":
            app = ervabelge.App()
            app.update_idletasks()
            app.update()
            app.destroy()
    else:
        ervabelge.run_app(ervabelge.App,"ErvaBelge",ervabelge.VERSION)
