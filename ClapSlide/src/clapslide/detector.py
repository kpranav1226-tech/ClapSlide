"""Pure, unit-testable clap detection and pattern grouping engine."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from .constants import (
    DEFAULT_CENTROID_MIN_HZ,
    DEFAULT_CLAP_GAP_SEC,
    DEFAULT_CREST_MIN,
    DEFAULT_HF_RATIO_MIN,
    DEFAULT_MAX_CLAPS,
    DEFAULT_REFRACTORY_SEC,
    DEFAULT_THRESHOLD,
    DEFAULT_TRANSIENT_MIN,
    SAMPLE_RATE,
)

SlideAction = Literal["next", "previous", "first", "none"]


def action_for_clap_count(count: int) -> SlideAction:
    if count == 1:
        return "next"
    if count == 2:
        return "previous"
    if count == 3:
        return "first"
    return "none"


def action_label(count: int) -> str:
    if count == 1:
        return "Next slide"
    if count == 2:
        return "Previous slide"
    if count == 3:
        return "First slide"
    if count > 3:
        return f"{count} snaps — ignored"
    return "Ready"


@dataclass
class SnapSignature:
    """Acoustic fingerprint captured from a single finger snap sample."""
    peak: float
    crest: float
    transient_score: float
    hf_ratio: float
    centroid_hz: float


@dataclass
class SnapProfile:
    """Trained personal finger-snap thresholds derived from sample snaps."""
    threshold: float
    crest_min: float
    transient_min: float
    hf_ratio_min: float
    centroid_min_hz: float
    sample_count: int


def build_snap_profile(samples: list[SnapSignature], noise_floor: float = 0.015) -> SnapProfile:
    """
    Build adaptive personal finger-snap gates from 3+ recorded snap signatures.
    Uses conservative lower quantiles so natural snaps pass reliably while
    voice, coughs, and low-frequency desk thumps stay rejected.
    """
    if not samples:
        return SnapProfile(
            threshold=DEFAULT_THRESHOLD,
            crest_min=DEFAULT_CREST_MIN,
            transient_min=DEFAULT_TRANSIENT_MIN,
            hf_ratio_min=DEFAULT_HF_RATIO_MIN,
            centroid_min_hz=DEFAULT_CENTROID_MIN_HZ,
            sample_count=0,
        )

    peaks = np.asarray([s.peak for s in samples], dtype=np.float32)
    crests = np.asarray([s.crest for s in samples], dtype=np.float32)
    trans = np.asarray([s.transient_score for s in samples], dtype=np.float32)
    hfs = np.asarray([s.hf_ratio for s in samples], dtype=np.float32)
    cents = np.asarray([s.centroid_hz for s in samples], dtype=np.float32)

    min_peak = float(np.min(peaks))
    med_peak = float(np.median(peaks))
    threshold = max(0.04, noise_floor * 3.5, min(min_peak * 0.58, med_peak * 0.52))
    threshold = min(0.75, round(threshold, 2))

    crest_min = max(2.0, min(5.5, round(float(np.min(crests)) * 0.72, 2)))
    transient_min = max(0.42, min(1.20, round(float(np.min(trans)) * 0.68, 2)))
    hf_ratio_min = max(0.50, min(0.88, round(float(np.min(hfs)) * 0.75, 2)))
    centroid_min_hz = max(2200.0, min(5500.0, round(float(np.min(cents)) * 0.65, 0)))

    return SnapProfile(
        threshold=threshold,
        crest_min=crest_min,
        transient_min=transient_min,
        hf_ratio_min=hf_ratio_min,
        centroid_min_hz=centroid_min_hz,
        sample_count=len(samples),
    )


@dataclass
class ClapDetectorConfig:
    threshold: float = DEFAULT_THRESHOLD
    crest_min: float = DEFAULT_CREST_MIN
    refractory_sec: float = DEFAULT_REFRACTORY_SEC
    transient_min: float = DEFAULT_TRANSIENT_MIN
    hf_ratio_min: float = DEFAULT_HF_RATIO_MIN
    centroid_min_hz: float = DEFAULT_CENTROID_MIN_HZ
    sample_rate: int = SAMPLE_RATE
    noise_floor: float = 0.015
    noise_margin_factor: float = 3.2
    decay_rearm_ratio: float = 0.55


@dataclass
class FrameAnalysis:
    peak: float
    rms: float
    crest: float
    transient_score: float
    hf_ratio: float
    centroid_hz: float
    effective_threshold: float
    is_clap: bool
    timestamp: float


class ClapDetector:
    """
    Transient-aware hand-clap detector.

    Rejects steady speech, music, and low-frequency desk thumps by combining:
      1. Peak amplitude above max(user_threshold, noise_floor * margin)
      2. Crest factor (peak / rms) — claps are spiky, not sustained
      3. High-frequency/sharpness transient score via normalized first difference
      4. Refractory debounce + envelope re-arming so one loud clap never double-triggers
    """

    def __init__(self, config: ClapDetectorConfig | None = None):
        self.config = config or ClapDetectorConfig()
        self._last_clap_time: float = -1e9
        self._armed: bool = True

    def reset(self) -> None:
        self._last_clap_time = -1e9
        self._armed = True

    def update_config(
        self,
        *,
        threshold: float | None = None,
        crest_min: float | None = None,
        refractory_sec: float | None = None,
        transient_min: float | None = None,
        hf_ratio_min: float | None = None,
        centroid_min_hz: float | None = None,
        sample_rate: int | None = None,
        noise_floor: float | None = None,
    ) -> None:
        if threshold is not None:
            self.config.threshold = max(0.04, min(0.95, float(threshold)))
        if crest_min is not None:
            self.config.crest_min = max(1.4, min(8.0, float(crest_min)))
        if refractory_sec is not None:
            self.config.refractory_sec = max(0.08, min(0.60, float(refractory_sec)))
        if transient_min is not None:
            self.config.transient_min = max(0.05, min(1.50, float(transient_min)))
        if hf_ratio_min is not None:
            self.config.hf_ratio_min = max(0.0, min(0.95, float(hf_ratio_min)))
        if centroid_min_hz is not None:
            self.config.centroid_min_hz = max(0.0, min(8000.0, float(centroid_min_hz)))
        if sample_rate is not None and sample_rate >= 8000:
            self.config.sample_rate = int(sample_rate)
        if noise_floor is not None:
            self.config.noise_floor = max(0.001, min(0.40, float(noise_floor)))

    def apply_profile(self, profile: SnapProfile) -> None:
        self.update_config(
            threshold=profile.threshold,
            crest_min=profile.crest_min,
            transient_min=profile.transient_min,
            hf_ratio_min=profile.hf_ratio_min,
            centroid_min_hz=profile.centroid_min_hz,
        )

    def effective_threshold(self) -> float:
        floor_gate = self.config.noise_floor * self.config.noise_margin_factor
        return max(self.config.threshold, min(0.90, floor_gate))

    @staticmethod
    def compute_transient_score(samples: np.ndarray) -> float:
        """
        Compute normalized sharpness (0..~2) from first-order difference.
        Steady low-frequency sounds score very low; finger snaps score very high.
        """
        if samples.size < 2:
            return 0.0
        diff = np.abs(np.diff(samples))
        denom = float(np.mean(np.abs(samples))) + 1e-6
        return float(np.mean(diff) / denom)

    @staticmethod
    def compute_spectral_features(samples: np.ndarray, sample_rate: int) -> tuple[float, float]:
        """
        Returns (hf_ratio, centroid_hz) using a fast Hann-windowed real FFT.
        hf_ratio is the fraction of spectral energy at >= 2000 Hz.
        Finger snaps concentrate heavily above 2 kHz; speech stays mostly below 1.2 kHz.
        """
        n = samples.size
        if n < 16 or sample_rate <= 0:
            return 0.0, 0.0
        window = np.hanning(n).astype(np.float32)
        spec = np.abs(np.fft.rfft(samples * window))
        power = spec * spec
        total = float(np.sum(power))
        if total <= 1e-12:
            return 0.0, 0.0
        freqs = np.fft.rfftfreq(n, d=1.0 / float(sample_rate))
        hf_mask = freqs >= 2000.0
        hf_ratio = float(np.sum(power[hf_mask]) / total)
        centroid_hz = float(np.sum(freqs * power) / total)
        return hf_ratio, centroid_hz

    def analyze(self, samples: np.ndarray, timestamp: float) -> FrameAnalysis:
        if samples.size == 0:
            return FrameAnalysis(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, self.effective_threshold(), False, timestamp)

        mono = np.asarray(samples, dtype=np.float32).reshape(-1)
        if not np.all(np.isfinite(mono)):
            mono = np.nan_to_num(mono, nan=0.0, posinf=0.0, neginf=0.0)
        mono = np.clip(mono, -1.0, 1.0)
        peak = float(np.max(np.abs(mono)))
        rms = float(np.sqrt(np.mean(mono * mono)))
        crest = peak / max(rms, 1e-6)
        transient = self.compute_transient_score(mono)
        hf_ratio, centroid_hz = self.compute_spectral_features(mono, self.config.sample_rate)
        eff_thresh = self.effective_threshold()

        # Re-arm once energy drops below the re-arm ratio of the effective threshold
        if not self._armed and peak < eff_thresh * self.config.decay_rearm_ratio:
            self._armed = True

        time_ok = (timestamp - self._last_clap_time) >= self.config.refractory_sec
        amp_ok = peak >= eff_thresh
        crest_ok = crest >= self.config.crest_min
        sharp_ok = transient >= self.config.transient_min
        hf_ok = hf_ratio >= self.config.hf_ratio_min
        centroid_ok = centroid_hz >= self.config.centroid_min_hz

        is_snap = bool(self._armed and time_ok and amp_ok and crest_ok and sharp_ok and hf_ok and centroid_ok)
        if is_snap:
            self._last_clap_time = timestamp
            self._armed = False

        return FrameAnalysis(
            peak=peak,
            rms=rms,
            crest=crest,
            transient_score=transient,
            hf_ratio=hf_ratio,
            centroid_hz=centroid_hz,
            effective_threshold=eff_thresh,
            is_clap=is_snap,
            timestamp=timestamp,
        )


def recommend_threshold_from_samples(
    peak_samples: list[float],
    rms_samples: list[float],
) -> tuple[float, float]:
    """
    Estimate (noise_floor, recommended_threshold) from ambient room calibration samples.
    """
    if not rms_samples:
        return 0.015, DEFAULT_THRESHOLD
    rms_arr = np.asarray(rms_samples, dtype=np.float32)
    peak_arr = np.asarray(peak_samples, dtype=np.float32) if peak_samples else rms_arr

    # Use 75th percentile of RMS for robust ambient floor estimate
    noise_floor = float(np.percentile(rms_arr, 75))
    peak_95 = float(np.percentile(peak_arr, 95))
    recommended = max(0.08, peak_95 * 2.0, noise_floor * 4.0)
    recommended = min(0.75, recommended)
    return round(max(0.001, noise_floor), 4), round(recommended, 2)


@dataclass
class PatternEvent:
    count: int
    action: SlideAction
    label: str
    timestamp: float


class ClapPatternGrouper:
    """Groups individual clap timestamps into 1 / 2 / 3 clap commands."""

    def __init__(
        self,
        clap_gap_sec: float = DEFAULT_CLAP_GAP_SEC,
        max_claps: int = DEFAULT_MAX_CLAPS,
    ):
        self.clap_gap_sec = max(0.25, min(1.50, float(clap_gap_sec)))
        self.max_claps = max(1, int(max_claps))
        self._pending: list[float] = []

    def reset(self) -> None:
        self._pending.clear()

    def set_gap(self, clap_gap_sec: float) -> None:
        self.clap_gap_sec = max(0.25, min(1.50, float(clap_gap_sec)))

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def progress(self, now: float) -> float:
        """Returns 0.0..1.0 countdown fraction since the last clap, or 0.0 if idle."""
        if not self._pending:
            return 0.0
        elapsed = max(0.0, now - self._pending[-1])
        return min(1.0, elapsed / self.clap_gap_sec)

    def register_clap(self, timestamp: float) -> PatternEvent | None:
        """
        Record a clap. If the gap since the previous clap already exceeded clap_gap_sec,
        flush the previous group first and return its PatternEvent.
        """
        flushed: PatternEvent | None = None
        if self._pending and (timestamp - self._pending[-1]) >= self.clap_gap_sec:
            flushed = self._emit(timestamp)
        self._pending.append(timestamp)
        return flushed

    def poll(self, now: float) -> PatternEvent | None:
        """Emit the pending pattern if the grouping window has elapsed."""
        if self._pending and (now - self._pending[-1]) >= self.clap_gap_sec:
            return self._emit(now)
        return None

    def _emit(self, timestamp: float) -> PatternEvent:
        count = len(self._pending)
        self._pending.clear()
        return PatternEvent(
            count=count,
            action=action_for_clap_count(count),
            label=action_label(count),
            timestamp=timestamp,
        )
