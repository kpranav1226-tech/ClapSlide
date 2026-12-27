"""Offline streaming keyword spotter with word-level confidence gating & training (Vosk)."""
from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .constants import get_assets_dir

logger = logging.getLogger("clapslide.voice")

VOICE_SAMPLE_RATE = 16000
VOICE_BLOCK_SIZE = 2000  # 125 ms chunks

DEFAULT_NEXT_WORDS = "next, advance"
DEFAULT_PREV_WORDS = "back, previous, return"
DEFAULT_FIRST_WORDS = "first, reset"
DEFAULT_MIN_CONF = 0.78
TRAIN_VOICE_SAMPLES = 3

_UNITS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_NUMBER_WORDS = list(_UNITS.keys()) + list(_TENS.keys())


def parse_spoken_number(tokens: list[str]) -> int | None:
    """Parse spoken English numbers 1..99 from tokens following 'slide'."""
    if not tokens:
        return None
    if tokens[0].isdigit():
        val = int(tokens[0])
        return val if 1 <= val <= 99 else None
    first = tokens[0]
    if first in _UNITS:
        return _UNITS[first]
    if first in _TENS:
        val = _TENS[first]
        if len(tokens) >= 2 and tokens[1] in _UNITS and _UNITS[tokens[1]] < 10:
            val += _UNITS[tokens[1]]
        return val
    return None


def parse_trigger_words(raw: str) -> list[str]:
    """Parse comma/newline separated trigger words into clean lowercase tokens."""
    parts = re.split(r"[,;\n]+", raw or "")
    words: list[str] = []
    seen: set[str] = set()
    for p in parts:
        cleaned = re.sub(r"[^a-z0-9\s'-]", "", p.strip().lower())
        cleaned = " ".join(cleaned.split())
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            words.append(cleaned)
    return words


def build_grammar_json(
    next_words: list[str],
    prev_words: list[str],
    first_words: list[str],
) -> str:
    """Build a compact Vosk grammar JSON list including slide numbers and [unk]."""
    vocab: list[str] = []
    seen: set[str] = set()
    for w in (*next_words, *prev_words, *first_words, "slide", *_NUMBER_WORDS):
        if w and w not in seen:
            seen.add(w)
            vocab.append(w)
    vocab.append("[unk]")
    return json.dumps(vocab)


def match_trigger_action(
    text: str,
    next_words: list[str],
    prev_words: list[str],
    first_words: list[str],
) -> tuple[str | None, str | None, int | None]:
    """
    Match a recognized transcript string against configured trigger word lists
    and spoken 'slide <number>' jumps (1..99).
    Returns (action, matched_word, slide_number).
    """
    cleaned = " ".join((text or "").strip().lower().split())
    if not cleaned or cleaned == "[unk]":
        return None, None, None
    tokens = [t for t in cleaned.split() if t != "[unk]"]
    if not tokens:
        return None, None, None
    normalized = " ".join(tokens)

    # Check spoken "slide <number>" jump first
    if "slide" in tokens:
        idx = tokens.index("slide")
        num = parse_spoken_number(tokens[idx + 1:])
        if num is not None:
            return "goto", f"slide {num}", num

    for action, words in (
        ("next", next_words),
        ("previous", prev_words),
        ("first", first_words),
    ):
        for w in words:
            if " " in w and w in normalized:
                return action, w, None

    for tok in reversed(tokens):
        if tok in next_words:
            return "next", tok, None
        if tok in prev_words:
            return "previous", tok, None
        if tok in first_words:
            return "first", tok, None

    return None, None, None


def extract_word_confidence(result_dict: dict, matched_word: str) -> float:
    """
    Extract Vosk's per-word confidence score (0.0..1.0) for a matched trigger word/phrase.
    When SetWords(True) is enabled, result_dict['result'] contains items like:
      {"conf": 0.96, "start": 0.12, "end": 0.45, "word": "next"}
    """
    entries = result_dict.get("result")
    if not isinstance(entries, list) or not entries:
        return 0.0
    target_tokens = matched_word.lower().split()
    confs: list[float] = []
    for item in entries:
        w = str(item.get("word", "")).lower().strip()
        if w in target_tokens:
            try:
                confs.append(float(item.get("conf", 0.0)))
            except Exception:
                continue
    if not confs:
        return 0.0
    return float(min(confs))


def compute_trained_min_conf(sample_confs: list[float]) -> float:
    """
    Compute a personal confidence gate from 3+ real training utterances.
    Always stays strict enough (>= 0.68) to reject unrelated words.
    """
    if not sample_confs:
        return DEFAULT_MIN_CONF
    arr = np.asarray(sample_confs, dtype=np.float32)
    min_c = float(np.min(arr))
    med_c = float(np.median(arr))
    # Give a modest margin below the user's real utterance confidence, never below 0.68
    gate = min(min_c * 0.90, med_c * 0.88)
    return round(max(0.68, min(0.95, gate)), 2)


@dataclass
class VoiceCommandEvent:
    action: str  # "next" | "previous" | "first" | "goto"
    word: str
    transcript: str
    confidence: float
    timestamp: float
    slide_number: int | None = None


def get_vosk_model_dir() -> Path:
    return get_assets_dir() / "vosk-model"


def is_vosk_available() -> tuple[bool, str | None]:
    try:
        import vosk  # noqa: F401
    except Exception as exc:
        return False, f"Vosk package not installed: {exc}"
    model_dir = get_vosk_model_dir()
    if not (model_dir / "conf" / "model.conf").exists():
        return False, f"Offline voice model missing at: {model_dir}"
    return True, None


class VoiceCommandEngine:
    """
    Streams 16 kHz mono PCM from the selected microphone into a background
    Vosk offline recognizer thread. Uses FINALIZED word-level confidence scores
    (SetWords=True) so unrelated words never trigger false slide changes, and
    each utterance triggers at most once.
    """

    def __init__(self, cooldown_sec: float = 0.85, min_confidence: float = DEFAULT_MIN_CONF):
        self.cooldown_sec = max(0.35, float(cooldown_sec))
        self.min_confidence = max(0.45, min(0.98, float(min_confidence)))
        self._model = None
        self._stream = None
        self._worker: threading.Thread | None = None
        self._running = False
        self._raw_audio: queue.Queue[bytes] = queue.Queue(maxsize=40)

        self.next_words: list[str] = parse_trigger_words(DEFAULT_NEXT_WORDS)
        self.prev_words: list[str] = parse_trigger_words(DEFAULT_PREV_WORDS)
        self.first_words: list[str] = parse_trigger_words(DEFAULT_FIRST_WORDS)
        self._grammar_dirty = True

        self.command_queue: queue.Queue[VoiceCommandEvent] = queue.Queue()
        self.transcript_queue: queue.Queue[str] = queue.Queue(maxsize=10)
        self.level_queue: queue.Queue[float] = queue.Queue(maxsize=16)

        # Voice training state
        self._training = False
        self._train_target = TRAIN_VOICE_SAMPLES
        self._train_confs: list[float] = []
        self.train_progress_queue: queue.Queue[tuple[int, int, str, float]] = queue.Queue()
        self.train_done_queue: queue.Queue[tuple[float, int]] = queue.Queue()

        self._last_trigger_time = -1e9
        self._utterance_triggered = False

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_training(self) -> bool:
        return self._training

    def set_words(self, next_raw: str, prev_raw: str, first_raw: str) -> None:
        self.next_words = parse_trigger_words(next_raw)
        self.prev_words = parse_trigger_words(prev_raw)
        self.first_words = parse_trigger_words(first_raw)
        self._grammar_dirty = True

    def set_min_confidence(self, value: float) -> None:
        self.min_confidence = max(0.45, min(0.98, float(value)))

    def start_training(self, target_samples: int = TRAIN_VOICE_SAMPLES) -> None:
        self._train_target = max(2, int(target_samples))
        self._train_confs.clear()
        self._training = True
        self.train_progress_queue.put((0, self._train_target, "", 0.0))

    def cancel_training(self) -> None:
        self._training = False
        self._train_confs.clear()

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        import vosk
        vosk.SetLogLevel(-1)
        model_dir = get_vosk_model_dir()
        if not (model_dir / "conf" / "model.conf").exists():
            raise FileNotFoundError(f"Offline Vosk model not found at {model_dir}")
        self._model = vosk.Model(str(model_dir))
        logger.info("Loaded offline Vosk model from %s", model_dir)
        return self._model

    def start(self, device_index: int | None = None) -> tuple[bool, str | None]:
        if self._running:
            return True, None
        try:
            import sounddevice as sd
            self._ensure_model()
            self._clear_queues()
            self._last_trigger_time = -1e9
            self._utterance_triggered = False
            self._grammar_dirty = True

            input_rate = VOICE_SAMPLE_RATE
            try:
                self._stream = sd.InputStream(
                    device=device_index,
                    samplerate=VOICE_SAMPLE_RATE,
                    blocksize=VOICE_BLOCK_SIZE,
                    channels=1,
                    dtype="int16",
                    callback=lambda indata, frames, ti, st: self._audio_cb(indata, VOICE_SAMPLE_RATE),
                )
                self._stream.start()
            except Exception:
                self._close_stream()
                dev_sr = 44100
                if device_index is not None:
                    try:
                        info = sd.query_devices(device_index)
                        dev_sr = int(info.get("default_samplerate", 44100) or 44100)
                    except Exception:
                        dev_sr = 44100
                input_rate = dev_sr
                block = int(dev_sr * 0.125)
                self._stream = sd.InputStream(
                    device=device_index,
                    samplerate=dev_sr,
                    blocksize=block,
                    channels=1,
                    dtype="int16",
                    callback=lambda indata, frames, ti, st, sr=dev_sr: self._audio_cb(indata, sr),
                )
                self._stream.start()

            self._running = True
            self._worker = threading.Thread(target=self._recognize_loop, name="VoskVoiceWorker", daemon=True)
            self._worker.start()
            logger.info(
                "Voice engine started (device=%s, in_rate=%d, min_conf=%.2f, next=%s, prev=%s, first=%s)",
                device_index,
                input_rate,
                self.min_confidence,
                self.next_words,
                self.prev_words,
                self.first_words,
            )
            return True, None
        except Exception as exc:
            self._close_stream()
            self._running = False
            logger.exception("Failed to start voice engine")
            return False, f"Voice engine error: {exc}"

    def stop(self) -> None:
        self._running = False
        self._training = False
        self._close_stream()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=1.5)
        self._worker = None
        logger.info("Voice engine stopped.")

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
            self._raw_audio,
            self.command_queue,
            self.transcript_queue,
            self.level_queue,
            self.train_progress_queue,
            self.train_done_queue,
        ):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

    def _audio_cb(self, indata, in_rate: int) -> None:
        if not self._running:
            return
        mono = indata[:, 0]
        peak = float(np.max(np.abs(mono))) / 32768.0 if mono.size else 0.0
        try:
            self.level_queue.put_nowait(min(1.0, peak))
        except queue.Full:
            pass

        if in_rate != VOICE_SAMPLE_RATE and mono.size > 1:
            new_len = max(1, int(round(mono.size * VOICE_SAMPLE_RATE / float(in_rate))))
            idx = np.linspace(0, mono.size - 1, new_len)
            pcm = np.interp(idx, np.arange(mono.size), mono.astype(np.float32)).astype(np.int16)
        else:
            pcm = np.ascontiguousarray(mono, dtype=np.int16)

        try:
            self._raw_audio.put_nowait(pcm.tobytes())
        except queue.Full:
            try:
                self._raw_audio.get_nowait()
                self._raw_audio.put_nowait(pcm.tobytes())
            except Exception:
                pass

    def _handle_final_result(self, res_dict: dict) -> bool:
        """Process a finalized Vosk utterance with word-level confidence gating."""
        text = str(res_dict.get("text", "")).strip()
        if not text or text == "[unk]":
            return False

        action, word, slide_num = match_trigger_action(text, self.next_words, self.prev_words, self.first_words)
        if not action or not word:
            return False

        conf = extract_word_confidence(res_dict, "slide" if action == "goto" else word)

        # Training mode: capture real trigger word samples without advancing slides
        if self._training:
            if conf >= 0.45:
                self._train_confs.append(conf)
                done_n = len(self._train_confs)
                logger.info("Voice training %d/%d: word='%s' conf=%.3f", done_n, self._train_target, word, conf)
                self.train_progress_queue.put((done_n, self._train_target, word, conf))
                if done_n >= self._train_target:
                    self._training = False
                    gate = compute_trained_min_conf(self._train_confs)
                    self.set_min_confidence(gate)
                    self.train_done_queue.put((gate, done_n))
            return False

        # Live mode: enforce confidence gate + single-fire cooldown
        if conf < self.min_confidence:
            logger.info("Voice rejected (low conf): '%s' conf=%.3f < %.2f", word, conf, self.min_confidence)
            try:
                self.transcript_queue.put_nowait(f"Ignored '{word}' ({int(conf * 100)}% match)")
            except queue.Full:
                pass
            return False

        now = time.monotonic()
        if (now - self._last_trigger_time) < self.cooldown_sec:
            return False

        self._last_trigger_time = now
        ev = VoiceCommandEvent(
            action=action,
            word=word,
            transcript=text,
            confidence=conf,
            timestamp=now,
            slide_number=slide_num,
        )
        logger.info("Voice trigger: '%s' -> %s (conf=%.3f, min=%.2f)", word, action, conf, self.min_confidence)
        self.command_queue.put(ev)
        return True

    def _recognize_loop(self) -> None:
        import vosk

        recognizer = None
        while self._running:
            if recognizer is None or self._grammar_dirty:
                grammar = build_grammar_json(self.next_words, self.prev_words, self.first_words)
                recognizer = vosk.KaldiRecognizer(self._model, VOICE_SAMPLE_RATE, grammar)
                recognizer.SetWords(True)
                self._grammar_dirty = False
                self._utterance_triggered = False

            try:
                chunk = self._raw_audio.get(timeout=0.2)
            except queue.Empty:
                continue

            try:
                if recognizer.AcceptWaveform(chunk):
                    res = json.loads(recognizer.Result() or "{}")
                    self._handle_final_result(res)
                else:
                    pres = json.loads(recognizer.PartialResult() or "{}")
                    ptext = str(pres.get("partial", "")).strip()
                    if ptext and ptext != "[unk]":
                        try:
                            self.transcript_queue.put_nowait(f"Listening: \"{ptext}\"")
                        except queue.Full:
                            pass
            except Exception as exc:
                logger.warning("Vosk recognize error: %s", exc)
