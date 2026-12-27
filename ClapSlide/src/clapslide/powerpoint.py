"""Thread-safe Microsoft PowerPoint COM automation worker."""
from __future__ import annotations

import logging
import os
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

logger = logging.getLogger("clapslide.powerpoint")


@dataclass
class SlideStatus:
    active: bool
    current_slide: int = 0
    total_slides: int = 0
    presentation_name: str = ""
    error: str | None = None


def detect_powerpoint_path() -> str | None:
    """Check Windows registry App Paths for Microsoft PowerPoint executable."""
    if os.name != "nt":
        return None
    try:
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(
                    root,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\POWERPNT.EXE",
                ) as key:
                    val, _ = winreg.QueryValueEx(key, None)
                    if val and Path(val).exists():
                        return str(val)
            except OSError:
                continue
    except Exception:
        pass
    return None


def _friendly_ppt_error(exc: Exception) -> str:
    msg = str(exc)
    low = msg.lower()
    if "invalid class string" in low or "class not registered" in low or "-2147221005" in low:
        return (
            "Microsoft PowerPoint desktop is not installed or its COM registration is damaged. "
            "Please install or repair Microsoft PowerPoint for Windows."
        )
    if "open" in low and ("corrupt" in low or "cannot" in low or "format" in low):
        return (
            "PowerPoint could not open this file. Verify it is a valid, uncorrupted "
            "presentation (.pptx, .ppt, .pptm, .ppsx, or .ppsm)."
        )
    if "rpc server is unavailable" in low or "object has disconnected" in low or "object does not exist" in low or "-2147023174" in low or "-2147188720" in low:
        return "The slideshow window was closed. Click Start Slideshow to reopen it."
    if "protected view" in low:
        return (
            "This file opened in Protected View. Open it once in PowerPoint to click "
            "'Enable Editing' or unblock it in File Properties, then try again."
        )
    return f"PowerPoint error: {msg}"


class PowerPointController:
    """
    Owns a dedicated STA COM worker thread so all pythoncom / win32com calls
    happen on the exact thread that called CoInitialize().
    """

    def __init__(self, on_status: Callable[[SlideStatus], None] | None = None):
        self._on_status = on_status
        self._cmd_queue: queue.Queue[tuple[str, dict, threading.Event, list]] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop_flag = threading.Event()
        self._active = False
        self._lock = threading.Lock()

    @property
    def is_active(self) -> bool:
        return self._active

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_flag.clear()
            self._thread = threading.Thread(target=self._worker_loop, name="PowerPointCOM", daemon=True)
            self._thread.start()

    def _call(self, cmd: str, timeout: float = 20.0, **kwargs):
        self._ensure_worker()
        done = threading.Event()
        result: list = [None, None]  # [value, error]
        self._cmd_queue.put((cmd, kwargs, done, result))
        finished = done.wait(timeout=timeout)
        if not finished:
            return None, "PowerPoint did not respond in time."
        return result[0], result[1]

    def open_and_start(self, file_path: Path) -> tuple[SlideStatus | None, str | None]:
        path = Path(file_path).resolve()
        if not path.exists():
            return None, f"Presentation file not found:\n{path}"
        if detect_powerpoint_path() is None:
            return None, (
                "Microsoft PowerPoint desktop was not detected on this PC. "
                "PowerPoint for the web is not supported."
            )
        val, err = self._call("open", timeout=30.0, path=str(path))
        if err:
            return None, err
        return val, None

    def navigate(self, action: str, slide_number: int | None = None) -> tuple[SlideStatus | None, str | None]:
        if not self._active:
            return None, "No slideshow is currently running."
        return self._call("nav", timeout=8.0, action=action, slide_number=slide_number)

    def query_status(self) -> SlideStatus:
        if not self._active:
            return SlideStatus(active=False)
        val, err = self._call("status", timeout=5.0)
        if err or not isinstance(val, SlideStatus):
            return SlideStatus(active=False, error=err)
        return val

    def stop(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._active = False
            return
        self._call("close", timeout=10.0)

    def shutdown(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._call("shutdown", timeout=8.0)
            self._stop_flag.set()
            self._thread.join(timeout=2.0)
        self._active = False

    def _emit_status(self, status: SlideStatus) -> None:
        if self._on_status:
            try:
                self._on_status(status)
            except Exception:
                pass

    def _worker_loop(self) -> None:
        pythoncom = None
        win32_client = None
        app = None
        presentation = None
        slideshow = None
        owned_name = ""

        try:
            import pythoncom as _pythoncom
            import win32com.client as _win32_client
            pythoncom = _pythoncom
            win32_client = _win32_client
            pythoncom.CoInitialize()
        except Exception as exc:
            err_msg = _friendly_ppt_error(exc)
            logger.exception("COM initialization failed")
            while not self._stop_flag.is_set():
                try:
                    cmd, kwargs, done, result = self._cmd_queue.get(timeout=0.2)
                    result[1] = err_msg
                    done.set()
                    if cmd == "shutdown":
                        break
                except queue.Empty:
                    continue
            return

        def read_status() -> SlideStatus:
            nonlocal slideshow, presentation, owned_name
            if presentation is None or slideshow is None:
                return SlideStatus(active=False)
            try:
                view = slideshow.View
                current = int(view.CurrentShowPosition)
                total = int(presentation.Slides.Count)
                return SlideStatus(
                    active=True,
                    current_slide=current,
                    total_slides=total,
                    presentation_name=owned_name,
                )
            except Exception as exc:
                self._active = False
                return SlideStatus(active=False, error=_friendly_ppt_error(exc))

        def close_owned() -> None:
            nonlocal app, presentation, slideshow, owned_name
            try:
                if slideshow is not None:
                    try:
                        slideshow.View.Exit()
                    except Exception:
                        pass
            finally:
                slideshow = None
            try:
                if presentation is not None:
                    try:
                        # Saved=True ensures PowerPoint never prompts to save read-only view
                        presentation.Saved = True
                    except Exception:
                        pass
                    try:
                        presentation.Close()
                    except Exception:
                        pass
            finally:
                presentation = None
            app = None
            owned_name = ""
            self._active = False

        try:
            while not self._stop_flag.is_set():
                try:
                    cmd, kwargs, done, result = self._cmd_queue.get(timeout=0.25)
                except queue.Empty:
                    continue

                try:
                    if cmd == "open":
                        # Close any previously owned presentation before opening a new one
                        if presentation is not None or slideshow is not None:
                            close_owned()

                        path = kwargs["path"]
                        owned_name = Path(path).name
                        try:
                            app = win32_client.GetActiveObject("PowerPoint.Application")
                        except Exception:
                            app = win32_client.Dispatch("PowerPoint.Application")
                        app.Visible = True

                        # Open strictly ReadOnly so user's original file is never modified
                        presentation = app.Presentations.Open(
                            path,
                            ReadOnly=True,
                            Untitled=False,
                            WithWindow=True,
                        )
                        settings = presentation.SlideShowSettings
                        slideshow = settings.Run()
                        time.sleep(0.45)

                        self._active = True
                        status = read_status()
                        result[0] = status
                        self._emit_status(status)
                        logger.info("Opened slideshow: %s (%d slides)", owned_name, status.total_slides)

                    elif cmd == "nav":
                        action = kwargs["action"]
                        if slideshow is None:
                            result[1] = "No slideshow is running."
                        else:
                            view = slideshow.View
                            if action == "next":
                                view.Next()
                            elif action == "previous":
                                view.Previous()
                            elif action == "first":
                                view.GotoSlide(1)
                            elif action == "goto" and kwargs.get("slide_number"):
                                total = int(presentation.Slides.Count)
                                target = max(1, min(total, int(kwargs["slide_number"])))
                                view.GotoSlide(target)
                            elif action == "blackout":
                                # PowerPoint ppSlideShowBlackScreen = 3, ppSlideShowRunning = 1
                                view.State = 1 if int(view.State) == 3 else 3
                            status = read_status()
                            result[0] = status
                            self._emit_status(status)

                    elif cmd == "status":
                        status = read_status()
                        result[0] = status

                    elif cmd == "close":
                        close_owned()
                        status = SlideStatus(active=False)
                        result[0] = status
                        self._emit_status(status)

                    elif cmd == "shutdown":
                        close_owned()
                        result[0] = True
                        done.set()
                        break

                except Exception as exc:
                    logger.exception("PowerPoint COM command '%s' failed", cmd)
                    if cmd == "open":
                        close_owned()
                    result[1] = _friendly_ppt_error(exc)
                finally:
                    if not done.is_set():
                        done.set()
        finally:
            close_owned()
            if pythoncom is not None:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass
