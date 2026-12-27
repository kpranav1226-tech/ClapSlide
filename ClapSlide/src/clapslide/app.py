"""ClapSlide application entry point."""
from __future__ import annotations

import ctypes
import os
import sys
import traceback

from .constants import APP_ID, APP_NAME, get_log_file
from .logging_setup import setup_logging


def _set_windows_app_id() -> None:
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


def main() -> int:
    logger = setup_logging()
    logger.info("Starting %s", APP_NAME)
    _set_windows_app_id()

    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from .main_window import ClapSlideMainWindow

        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        app = QApplication(sys.argv)
        app.setApplicationName(APP_NAME)
        app.setStyle("Fusion")

        win = ClapSlideMainWindow()
        win.show()
        code = app.exec()
        logger.info("%s exited cleanly (code=%d)", APP_NAME, code)
        return int(code)
    except Exception as exc:
        tb = traceback.format_exc()
        logger.critical("Fatal startup error:\n%s", tb)
        try:
            if os.name == "nt":
                ctypes.windll.user32.MessageBoxW(
                    0,
                    f"ClapSlide failed to start:\n\n{exc}\n\nLog file:\n{get_log_file()}",
                    "ClapSlide Startup Error",
                    0x10,
                )
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
