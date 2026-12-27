"""Automated unit tests for ClapSlide's DSP detector and pattern grouper."""
from __future__ import annotations

import numpy as np
import pytest

from clapslide.detector import (
    ClapDetector,
    ClapDetectorConfig,
    ClapPatternGrouper,
    SnapSignature,
    action_for_clap_count,
    build_snap_profile,
    recommend_threshold_from_samples,
)


def _make_clap_frame(n: int = 512, amp: float = 0.72) -> np.ndarray:
    """Synthetic sharp broadband transient simulating a hand clap."""
    rng = np.random.default_rng(42)
    env = np.zeros(n, dtype=np.float32)
    env[40:90] = np.exp(-np.linspace(0, 4.5, 50))
    noise = rng.uniform(-1.0, 1.0, n).astype(np.float32)
    return noise * env * amp


def _make_speech_or_hum(n: int = 512, amp: float = 0.45) -> np.ndarray:
    """Steady low-frequency sine wave simulating loud vowel / room hum."""
    t = np.linspace(0, 0.012, n, dtype=np.float32)
    return np.sin(2 * np.pi * 180.0 * t) * amp


def _make_silence(n: int = 512, amp: float = 0.004) -> np.ndarray:
    rng = np.random.default_rng(7)
    return rng.normal(0.0, amp, n).astype(np.float32)


def test_action_mapping():
    assert action_for_clap_count(1) == "next"
    assert action_for_clap_count(2) == "previous"
    assert action_for_clap_count(3) == "first"
    assert action_for_clap_count(4) == "none"
    assert action_for_clap_count(0) == "none"


def test_detector_triggers_on_sharp_clap():
    det = ClapDetector(ClapDetectorConfig(threshold=0.06))
    frame = _make_clap_frame(amp=0.75)
    result = det.analyze(frame, timestamp=1.0)
    assert result.is_clap is True
    assert result.peak >= 0.06
    assert result.crest >= 2.4
    assert result.hf_ratio >= 0.65
    assert result.centroid_hz >= 2800.0


def test_build_snap_profile_and_apply():
    samples = [
        SnapSignature(peak=0.097, crest=3.39, transient_score=0.902, hf_ratio=1.00, centroid_hz=6473.0),
        SnapSignature(peak=0.110, crest=3.55, transient_score=0.940, hf_ratio=0.98, centroid_hz=6100.0),
        SnapSignature(peak=0.088, crest=3.20, transient_score=0.880, hf_ratio=0.96, centroid_hz=5900.0),
    ]
    profile = build_snap_profile(samples, noise_floor=0.001)
    assert profile.sample_count == 3
    assert 0.04 <= profile.threshold <= 0.10
    assert profile.hf_ratio_min >= 0.65
    assert profile.centroid_min_hz >= 2800.0

    det = ClapDetector()
    det.apply_profile(profile)
    # Normal low-frequency speech must be rejected
    assert det.analyze(_make_speech_or_hum(amp=0.85), timestamp=1.0).is_clap is False
    # Soft real-world finger snap transient must trigger
    assert det.analyze(_make_clap_frame(amp=0.11), timestamp=2.0).is_clap is True


def test_detector_rejects_silence_and_steady_hum():
    det = ClapDetector(ClapDetectorConfig(threshold=0.25))
    assert det.analyze(_make_silence(), timestamp=1.0).is_clap is False
    assert det.analyze(_make_speech_or_hum(amp=0.55), timestamp=2.0).is_clap is False


def test_detector_refractory_and_rearm():
    det = ClapDetector(ClapDetectorConfig(threshold=0.25, refractory_sec=0.20))
    clap = _make_clap_frame(amp=0.75)

    assert det.analyze(clap, timestamp=1.00).is_clap is True
    # Too soon (within refractory)
    assert det.analyze(clap, timestamp=1.08).is_clap is False
    # Past refractory, but never dropped below decay threshold -> still disarmed
    assert det.analyze(clap, timestamp=1.30).is_clap is False
    # Quiet frame re-arms detector
    assert det.analyze(_make_silence(), timestamp=1.35).is_clap is False
    # Next clap triggers cleanly
    assert det.analyze(clap, timestamp=1.40).is_clap is True


def test_grouper_single_clap():
    g = ClapPatternGrouper(clap_gap_sec=0.50)
    assert g.register_clap(1.0) is None
    assert g.pending_count == 1
    assert g.poll(1.25) is None
    ev = g.poll(1.55)
    assert ev is not None
    assert ev.count == 1
    assert ev.action == "next"
    assert g.pending_count == 0


def test_grouper_double_clap():
    g = ClapPatternGrouper(clap_gap_sec=0.50)
    assert g.register_clap(1.0) is None
    assert g.register_clap(1.28) is None
    assert g.pending_count == 2
    ev = g.poll(1.85)
    assert ev is not None
    assert ev.count == 2
    assert ev.action == "previous"


def test_grouper_triple_clap():
    g = ClapPatternGrouper(clap_gap_sec=0.50)
    assert g.register_clap(1.0) is None
    assert g.register_clap(1.22) is None
    assert g.register_clap(1.44) is None
    assert g.pending_count == 3
    ev = g.poll(2.00)
    assert ev is not None
    assert ev.count == 3
    assert ev.action == "first"


def test_grouper_flushes_previous_group_on_late_clap():
    g = ClapPatternGrouper(clap_gap_sec=0.50)
    assert g.register_clap(1.0) is None
    flushed = g.register_clap(2.0)
    assert flushed is not None
    assert flushed.count == 1
    assert flushed.action == "next"
    assert g.pending_count == 1


def test_grouper_progress_fraction():
    g = ClapPatternGrouper(clap_gap_sec=0.50)
    assert g.progress(1.0) == 0.0
    g.register_clap(1.0)
    assert pytest.approx(g.progress(1.25), 0.01) == 0.5
    assert g.progress(2.0) == 1.0


def test_recommend_threshold_from_ambient():
    floor, rec = recommend_threshold_from_samples(
        peak_samples=[0.02, 0.03, 0.04, 0.025],
        rms_samples=[0.008, 0.01, 0.012, 0.009],
    )
    assert 0.005 <= floor <= 0.03
    assert 0.08 <= rec <= 0.75

    # Loud room should recommend a higher threshold
    loud_floor, loud_rec = recommend_threshold_from_samples(
        peak_samples=[0.18, 0.22, 0.20, 0.21],
        rms_samples=[0.08, 0.09, 0.10, 0.085],
    )
    assert loud_floor > floor
    assert loud_rec > rec
