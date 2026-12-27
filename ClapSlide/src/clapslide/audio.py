"""Thread-safe microphone enumeration, live monitoring, and ambient calibration."""
from __future__ import annotations

import logging
import queue
import time
from dataclasses import dataclass

from .constants import BLOCK_SIZE, SAMPLE_RATE, TRAIN_SNAP_SAMPLES
from .detector import (
    ClapDetector,
    FrameAnalysis,
    SnapProfile,
    SnapSignature,
    build_snap_profile,
    recommend_threshold_from_samples,
)

logger = logging.getLogger("clapslide.audio")


@dataclass
class AudioDeviceInfo:
    index: int
    name: str
    max_input_channels: int
    default_samplerate: float
    is_default: bool = False

    @property
    def label(self) -> str:
        suffix = " (Default)" if self.is_default else ""
        return f"{self.name}{suffix}"


def _import_sounddevice():
    import sounddevice as sd
    return sd


def list_input_devices() -> tuple[list[AudioDeviceInfo], str | None]:
    """
    Safely enumerate real, usable microphone input devices on Windows.
    Prefers WASAPI / DirectSound / MME over raw WDM-KS endpoints (which often
    fail to open or emit non-finite loopback garbage).
    Returns (devices, error_message). Never raises.
    """
    try:
        sd = _import_sounddevice()
        raw_devices = sd.query_devices()
        try:
            hostapis = sd.query_hostapis()
        except Exception:
            hostapis = []

        def api_name(idx: int) -> str:
            try:
                hi = int(raw_devices[idx].get("hostapi", -1))
                if 0 <= hi < len(hostapis):
                    return str(hostapis[hi].get("name", ""))
            except Exception:
                pass
            return ""

        def api_rank(name: str) -> int:
            low = name.lower()
            if "directsound" in low:
                return 0  # Very reliable on Windows for both 44.1kHz and 48kHz
            if "mme" in low:
                return 1  # Universal fallback
            if "wasapi" in low:
                return 2  # Good, sometimes stricter sample rate
            if "wdm-ks" in low:
                return 9  # Raw kernel streaming — frequently broken/garbage on laptops
            return 5

        def is_virtual_or_loopback(dev_name: str) -> bool:
            low = dev_name.lower()
            return any(
                tok in low
                for tok in (
                    "pc speaker",
                    "stereo mix",
                    "sound mapper",
                    "primary sound capture",
                    "wave out",
                    "loopback",
                )
            )

        default_idx = None
        try:
            default_dev = sd.default.device
            if isinstance(default_dev, (list, tuple)) and len(default_dev) >= 1:
                default_idx = int(default_dev[0]) if default_dev[0] is not None and default_dev[0] >= 0 else None
        except Exception:
            default_idx = None

        candidates: list[tuple[int, int, AudioDeviceInfo]] = []
        for idx, dev in enumerate(raw_devices):
            ch = int(dev.get("max_input_channels", 0) or 0)
            if ch <= 0:
                continue
            name = str(dev.get("name", f"Input {idx}")).strip()
            api = api_name(idx)
            rank = api_rank(api)
            # Skip raw WDM-KS and virtual loopback devices when gathering real mics
            if rank >= 9 or is_virtual_or_loopback(name):
                continue
            is_def = (idx == default_idx)
            candidates.append(
                (
                    rank,
                    0 if is_def else 1,
                    AudioDeviceInfo(
                        index=idx,
                        name=name,
                        max_input_channels=ch,
                        default_samplerate=float(dev.get("default_samplerate", SAMPLE_RATE) or SAMPLE_RATE),
                        is_default=is_def,
                    ),
                )
            )

        # Fallback: if filtering removed everything, include non-WDM-KS devices
        if not candidates:
            for idx, dev in enumerate(raw_devices):
                ch = int(dev.get("max_input_channels", 0) or 0)
                if ch <= 0:
                    continue
                api = api_name(idx)
                rank = api_rank(api)
                if rank >= 9:
                    continue
                name = str(dev.get("name", f"Input {idx}")).strip()
                is_def = (idx == default_idx)
                candidates.append(
                    (
                        rank,
                        0 if is_def else 1,
                        AudioDeviceInfo(
                            index=idx,
                            name=name,
                            max_input_channels=ch,
                            default_samplerate=float(dev.get("default_samplerate", SAMPLE_RATE) or SAMPLE_RATE),
                            is_default=is_def,
                        ),
                    )
                )

        # Sort by best host API first (DirectSound -> MME -> WASAPI), then default
        candidates.sort(key=lambda item: (item[0], item[1], item[2].name.lower()))

        # Deduplicate truncated MME names vs full DirectSound names (keep best rank)
        inputs: list[AudioDeviceInfo] = []
        seen_prefixes: list[str] = []
        for _rank, _def, info in candidates:
            low = info.name.lower()
            prefix = low[:24]
            if any(p == prefix or low.startswith(p) or p.startswith(prefix) for p in seen_prefixes):
                continue
            seen_prefixes.append(prefix)
            inputs.append(info)

        # Mark the top preferred real microphone as Default if none matched default_idx
        if inputs and not any(d.is_default for d in inputs):
            inputs[0].is_default = True

        return inputs, None
    except Exception as exc:
        logger.exception("Microphone enumeration failed")
        return [], _friendly_audio_error(exc)


def _friendly_audio_error(exc: Exception) -> str:
    msg = str(exc)
    low = msg.lower()
    if "permission" in low or "access denied" in low or "privacy" in low:
        return (
            "Microphone access is blocked by Windows privacy settings. "
            "Open Settings → Privacy & security → Microphone and enable desktop app access."
        )
    if "no input device" in low or "invalid device" in low or "device unavailable" in low:
        return (
            "No usable microphone was found. Connect a microphone or headset, "
            "then click Refresh."
        )
    if "in use" in low or "busy" in low or "exclusive" in low:
        return (
            "The selected microphone is busy or held exclusively by another app. "
            "Close other conferencing/recording apps and try again."
        )
    if "no module named" in low:
        return f"Audio dependency missing: {msg}"
    return f"Microphone error: {msg}"


class AudioCaptureEngine:
    """
    Captures mono float32 audio on a background PortAudio thread and posts
    FrameAnalysis objects and clap timestamps into thread-safe queues.
    """

    def __init__(self, detector: ClapDetector):
        self.detector = detector
        self._stream = None
        self._running = False
        self._sample_rate = SAMPLE_RATE

        self.clap_queue: queue.Queue[float] = queue.Queue()
        self.level_queue: queue.Queue[FrameAnalysis] = queue.Queue(maxsize=12)

        # Ambient calibration state
        self._calibrating = False
        self._calib_end_time = 0.0
        self._calib_peaks: list[float] = []
        self._calib_rms: list[float] = []
        self.calibration_done_queue: queue.Queue[tuple[float, float]] = queue.Queue()

        # Personal finger-snap training state
        self._training = False
        self._train_target = TRAIN_SNAP_SAMPLES
        self._train_samples: list[SnapSignature] = []
        self._train_last_time = -1e9
        self._train_armed = True
        self.train_progress_queue: queue.Queue[tuple[int, int]] = queue.Queue()
        self.train_done_queue: queue.Queue[SnapProfile] = queue.Queue()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_calibrating(self) -> bool:
        return self._calibrating

    @property
    def is_training(self) -> bool:
        return self._training

    def start(self, device_index: int | None = None) -> tuple[bool, str | None]:
        if self._running:
            return True, None
        try:
            sd = _import_sounddevice()
            self.detector.reset()
            self._clear_queues()

            # Prefer the device's native rate if 44100 fails
            rates = [SAMPLE_RATE]
            if device_index is not None:
                try:
                    info = sd.query_devices(device_index)
                    native = int(info.get("default_samplerate", SAMPLE_RATE) or SAMPLE_RATE)
                    if native not in rates and native >= 8000:
                        rates.append(native)
                except Exception:
                    pass

            last_exc: Exception | None = None
            for rate in rates:
                try:
                    self._sample_rate = rate
                    self.detector.update_config(sample_rate=rate)
                    self._stream = sd.InputStream(
                        device=device_index,
                        samplerate=rate,
                        blocksize=BLOCK_SIZE,
                        channels=1,
                        dtype="float32",
                        callback=self._callback,
                    )
                    self._stream.start()
                    self._running = True
                    logger.info("Audio stream started (device=%s, rate=%d)", device_index, rate)
                    return True, None
                except Exception as exc:
                    last_exc = exc
                    self._close_stream()

            err = _friendly_audio_error(last_exc or RuntimeError("Unable to open audio stream"))
            logger.error("Failed to start audio stream: %s", err)
            return False, err
        except Exception as exc:
            err = _friendly_audio_error(exc)
            logger.exception("Unexpected audio start error")
            return False, err

    def start_calibration(self, duration_sec: float = 1.6) -> None:
        self._training = False
        self._calib_peaks.clear()
        self._calib_rms.clear()
        self._calib_end_time = time.monotonic() + max(0.8, duration_sec)
        self._calibrating = True

    def start_snap_training(self, target_samples: int = TRAIN_SNAP_SAMPLES) -> None:
        self._calibrating = False
        self._train_target = max(2, int(target_samples))
        self._train_samples.clear()
        self._train_last_time = -1e9
        self._train_armed = True
        self._training = True
        self.train_progress_queue.put((0, self._train_target))

    def cancel_snap_training(self) -> None:
        self._training = False
        self._train_samples.clear()

    def stop(self) -> None:
        self._running = False
        self._calibrating = False
        self._training = False
        self._close_stream()
        logger.info("Audio stream stopped.")

    def _close_stream(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
            except Exception:
                pass
            try:
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _clear_queues(self) -> None:
        for q in (
            self.clap_queue,
            self.level_queue,
            self.calibration_done_queue,
            self.train_progress_queue,
            self.train_done_queue,
        ):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

    def _callback(self, indata, frames, time_info, status) -> None:
        if not self._running:
            return
        now = time.monotonic()
        mono = indata[:, 0]
        analysis = self.detector.analyze(mono, now)

        if self._calibrating:
            self._calib_peaks.append(analysis.peak)
            self._calib_rms.append(analysis.rms)
            if now >= self._calib_end_time:
                self._calibrating = False
                floor, recommended = recommend_threshold_from_samples(
                    self._calib_peaks, self._calib_rms
                )
                self.calibration_done_queue.put((floor, recommended))
        elif self._training:
            # Re-arm once frame energy settles back down
            if not self._train_armed and analysis.peak < 0.025:
                self._train_armed = True
            # Capture a clean, high-frequency finger-snap transient for training.
            # Uses spectral purity (HF >= 2 kHz & centroid >= 2.2 kHz) to reject voice
            # while accepting softer laptop-mic finger snaps down to peak 0.035.
            is_candidate = (
                self._train_armed
                and (now - self._train_last_time) >= 0.42
                and analysis.peak >= max(0.035, self.detector.config.noise_floor * 3.0)
                and analysis.crest >= 2.1
                and analysis.transient_score >= 0.45
                and analysis.hf_ratio >= 0.50
                and analysis.centroid_hz >= 2200.0
            )
            if is_candidate:
                self._train_last_time = now
                self._train_armed = False
                sig = SnapSignature(
                    peak=analysis.peak,
                    crest=analysis.crest,
                    transient_score=analysis.transient_score,
                    hf_ratio=analysis.hf_ratio,
                    centroid_hz=analysis.centroid_hz,
                )
                self._train_samples.append(sig)
                logger.info(
                    "Trained snap sample %d/%d (peak=%.3f, crest=%.2f, trans=%.3f, hf=%.2f, cent=%.0fHz)",
                    len(self._train_samples),
                    self._train_target,
                    sig.peak,
                    sig.crest,
                    sig.transient_score,
                    sig.hf_ratio,
                    sig.centroid_hz,
                )
                self.train_progress_queue.put((len(self._train_samples), self._train_target))
                if len(self._train_samples) >= self._train_target:
                    self._training = False
                    profile = build_snap_profile(
                        self._train_samples,
                        noise_floor=self.detector.config.noise_floor,
                    )
                    self.train_done_queue.put(profile)
        elif analysis.is_clap:
            logger.info(
                "Snap detected (peak=%.3f, eff_thresh=%.3f, crest=%.2f, trans=%.3f, hf=%.2f, cent=%.0fHz)",
                analysis.peak,
                analysis.effective_threshold,
                analysis.crest,
                analysis.transient_score,
                analysis.hf_ratio,
                analysis.centroid_hz,
            )
            self.clap_queue.put(now)

        try:
            self.level_queue.put_nowait(analysis)
        except queue.Full:
            try:
                self.level_queue.get_nowait()
                self.level_queue.put_nowait(analysis)
            except Exception:
                pass
