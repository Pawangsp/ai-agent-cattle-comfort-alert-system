"""
AI Agent – Cattle Comfort Alert System
========================================
Clean, minimal, responsive Tkinter GUI layout.
Optimized for 14-inch (16:10) screens | Default: 1100x700
Features: Live ESP32 serial reading + combined matplotlib graph.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import ctypes
import importlib.util
import re
import random
import math
import json
import csv
import os
import warnings
import urllib.request
import urllib.parse
from collections import deque
from datetime import datetime
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent


def resolve_project_file(filename):
    """Resolve a project file safely, even when the app is launched elsewhere."""
    return PROJECT_DIR / filename


def get_default_export_directory():
    """Prefer Documents for CSV export, then fall back to the Desktop project copy."""
    documents_dir = Path.home() / "Documents"
    if documents_dir.is_dir():
        return documents_dir
    return PROJECT_DIR

# ─── Matplotlib (embedded in Tkinter) ─────────────────────────────────────────
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import MaxNLocator

# ─── Serial import (graceful if missing) ──────────────────────────────────────
try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

# ─── Voice import (graceful if missing) ───────────────────────────────────────
try:
    import pyttsx3
    VOICE_AVAILABLE = True
except ImportError:
    VOICE_AVAILABLE = False
import time

# ─── ML model import (graceful if missing) ────────────────────────────────────
# joblib loads the trained Decision Tree saved by ml_pipeline/train_model.py.
SKLEARN_AVAILABLE = importlib.util.find_spec("sklearn") is not None
try:
    import joblib
    JOBLIB_AVAILABLE = True
except ImportError:
    JOBLIB_AVAILABLE = False
ML_MODEL_AVAILABLE = JOBLIB_AVAILABLE and SKLEARN_AVAILABLE


# ─── CONSTANTS / THEME SYSTEM ────────────────────────────────────────────────
THEMES = {
    "light": {
        "BG":           "#F5F6FA",
        "CARD_BG":      "#FFFFFF",
        "HEADER_BG":    "#1B2A4A",
        "HEADER_FG":    "#FFFFFF",
        "ACCENT":       "#2E86DE",
        "TEXT_PRIMARY":  "#2C3E50",
        "TEXT_SECONDARY": "#7F8C8D",
        "BORDER_COLOR": "#E0E4EC",
        "STATUS_BG":    "#F0F4F8",
        "CONTROL_BG":   "#E8ECF1",
        "GRAPH_GRID":   "#BDC3C7",
    },
    "dark": {
        "BG":           "#1A1A2E",
        "CARD_BG":      "#16213E",
        "HEADER_BG":    "#0F3460",
        "HEADER_FG":    "#E8E8E8",
        "ACCENT":       "#4FC3F7",
        "TEXT_PRIMARY":  "#E0E0E0",
        "TEXT_SECONDARY": "#90A4AE",
        "BORDER_COLOR": "#2A2A4A",
        "STATUS_BG":    "#1A1A2E",
        "CONTROL_BG":   "#0F0F23",
        "GRAPH_GRID":   "#2A2A4A",
    },
}

# Current theme (start with light)
current_theme = "light"
T = THEMES["light"]  # shorthand reference

# Active color variables (updated by apply_theme)
BG             = T["BG"]
CARD_BG        = T["CARD_BG"]
HEADER_BG      = T["HEADER_BG"]
HEADER_FG      = T["HEADER_FG"]
ACCENT         = T["ACCENT"]
TEXT_PRIMARY   = T["TEXT_PRIMARY"]
TEXT_SECONDARY = T["TEXT_SECONDARY"]
BORDER_COLOR   = T["BORDER_COLOR"]
STATUS_BG      = T["STATUS_BG"]
CONTROL_BG     = T["CONTROL_BG"]
GREEN          = "#27AE60"
RED            = "#E74C3C"
ORANGE         = "#F39C12"

# Graph line colors (constant across themes)
COLOR_TEMP = "#E74C3C"   # warm red
COLOR_HUM  = "#4FC3F7"   # sky blue (better contrast in dark)
COLOR_CO2  = "#BB86FC"   # soft purple


def get_graph_theme_style():
    """Return small theme-specific graph colors for clean readability."""
    if current_theme == "dark":
        return {
            "legend_bg": "#13213A",
            "legend_edge": "#7F95B1",
            "legend_text": "#FFFFFF",
            "axis_text": "#EAF2FF",
            "grid_color": "#4C5F7A",
            "tick_right": "#D8C4FF",
            "spine_color": "#5E718D",
        }
    return {
        "legend_bg": "#F3F7FC",
        "legend_edge": "#9AA8B8",
        "legend_text": "#1B2A4A",
        "axis_text": TEXT_PRIMARY,
        "grid_color": T["GRAPH_GRID"],
        "tick_right": COLOR_CO2,
        "spine_color": BORDER_COLOR,
    }


# ─── FONTS ────────────────────────────────────────────────────────────────────
FONT_TITLE       = ("Segoe UI", 17, "bold")
FONT_SUBTITLE    = ("Segoe UI", 9)
FONT_CARD_VALUE  = ("Segoe UI", 22, "bold")  # compact enough for 14" screens
FONT_CARD_LABEL  = ("Segoe UI", 9, "bold")
FONT_CARD_UNIT   = ("Segoe UI", 10, "bold")   # compact status line under card value
FONT_BUTTON      = ("Segoe UI", 9)
FONT_CONTROL     = ("Segoe UI", 9)


# ─── DATA BUFFERS ─────────────────────────────────────────────────────────────
MAX_POINTS = 60  # rolling window: last 60 readings
data_temp  = deque(maxlen=MAX_POINTS)
data_hum   = deque(maxlen=MAX_POINTS)
data_co2  = deque(maxlen=MAX_POINTS)
data_time = deque(maxlen=MAX_POINTS)
data_thi  = deque(maxlen=MAX_POINTS)
reading_count = 0    # global counter for x-axis
demo_timer_id = None # stores root.after() ID for demo loop
voice_enabled = VOICE_AVAILABLE # voice alerts ON only when the backend is available
connection_status_level = "warning"
startup_greeting_done = False
autocomplete_after_id = None
autocomplete_request_id = 0
autocomplete_results = []
suggestions_visible = False
DEFAULT_LOCATION = "Lincoln, NE, USA"
NO_MATCH_TEXT = "No matches found - keep typing"
COM_PLACEHOLDERS = [f"COM{i}" for i in range(1, 6)]

# Weather data cache (used by demo mode when weather is fetched)
weather_cache = {
    "temp": None,
    "hum": None,
    "wind": None,
    "condition": "",
    "location_name": DEFAULT_LOCATION,
    "last_updated": "",
    "available": False,
}
weather_fetch_in_progress = False
weather_request_id = 0

# CSV data log (full history, not limited like deque buffers)
csv_log = []       # list of dicts: [{timestamp, temp, hum, co2, thi, comfort, alert}, ...]
csv_saved = True   # tracks if data has been saved since last change

# Previous readings used only for clean trend arrows in the dashboard.
previous_temp_value = None
previous_hum_value = None
previous_co2_value = None
previous_thi_value = None
previous_comfort_status = None


# ═══════════════════════════════════════════════════════════════════════════════
#  SENSOR / SERIAL FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════════
class SerialManager:
    """Handles serial port communication in a background thread."""

    def __init__(self):
        self.ser = None
        self.connected = False
        self.read_thread = None
        self.stop_event = threading.Event()
        number = r"[-+]?\d+(?:\.\d+)?"
        self.value_patterns = {
            "temp": re.compile(
                rf"\btemp(?:erature)?\b\s*[:=]\s*({number})\s*(?:°?\s*c)?",
                re.IGNORECASE
            ),
            "hum": re.compile(
                rf"\b(?:hum(?:idity)?|rh)\b\s*[:=]\s*({number})\s*%?",
                re.IGNORECASE
            ),
            "co2": re.compile(
                rf"\bco2\b\s*[:=]\s*({number})\s*(?:ppm)?",
                re.IGNORECASE
            ),
        }
        self.number_pattern = re.compile(number)

    def parse_line(self, raw):
        """
        Parse one ESP32 line.
        Accepts labelled data in any order, plus simple CSV: 25.5,65,800.
        """
        values = {}
        for key, pattern in self.value_patterns.items():
            match = pattern.search(raw)
            if match:
                values[key] = float(match.group(1))

        if all(key in values for key in ("temp", "hum", "co2")):
            return values["temp"], values["hum"], values["co2"]

        if not values:
            numbers = self.number_pattern.findall(raw)
            if len(numbers) == 3:
                temp, hum, co2 = (float(value) for value in numbers)
                return temp, hum, co2

        return None

    # ── Port scanning ─────────────────────────────────────────────────────
    @staticmethod
    def list_ports():
        """Return real pyserial COM port names detected from the OS."""
        if not SERIAL_AVAILABLE:
            return []
        try:
            ports = serial.tools.list_ports.comports()
            # pyserial gives real USB serial ports such as COM3/COM7.
            return sorted([p.device for p in ports], key=SerialManager._port_sort_key)
        except Exception:
            return []

    @staticmethod
    def _port_sort_key(port_name):
        """Sort COM ports numerically where possible: COM2 before COM10."""
        match = re.search(r"COM(\d+)$", str(port_name), re.IGNORECASE)
        if match:
            return (0, int(match.group(1)))
        return (1, str(port_name))

    # ── Connect ───────────────────────────────────────────────────────────
    def connect(self, port, baudrate=9600, timeout=1):
        """Open serial connection. Returns (success: bool, message: str)."""
        if not SERIAL_AVAILABLE:
            return False, "pyserial is not installed.\nRun: pip install pyserial"

        if self.connected:
            return False, "Already connected."

        try:
            self.ser = serial.Serial(port, baudrate, timeout=timeout)
            self.connected = True
            self.stop_event.clear()
            return True, f"Connected to {port} @ {baudrate} baud"
        except serial.SerialException as e:
            self.ser = None
            self.connected = False
            return False, f"Cannot open {port}:\n{e}"
        except Exception as e:
            self.ser = None
            self.connected = False
            return False, f"Unexpected error:\n{e}"

    # ── Disconnect ────────────────────────────────────────────────────────
    def disconnect(self):
        """Close serial connection gracefully."""
        self.stop_event.set()
        self.connected = False
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    # ── Read loop (runs in thread) ────────────────────────────────────────
    def start_reading(self, callback):
        """Start background thread that reads serial and calls callback(temp, hum, co2)."""
        self.stop_event.clear()
        self.read_thread = threading.Thread(
            target=self._read_loop, args=(callback,), daemon=True
        )
        self.read_thread.start()

    def _read_loop(self, callback):
        """Continuous read loop – parses incoming lines."""
        while not self.stop_event.is_set():
            try:
                if self.ser and self.ser.is_open and self.ser.in_waiting > 0:
                    raw = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if raw:
                        parsed = self.parse_line(raw)
                        if parsed:
                            callback(*parsed)
                elif self.ser and self.ser.is_open:
                    # No data waiting – brief sleep to avoid busy loop
                    self.stop_event.wait(0.1)
                else:
                    # Port closed unexpectedly; notify the GUI like a cable pull.
                    if not self.stop_event.is_set():
                        callback(None, None, None)
                    break
            except (serial.SerialException, OSError):
                # Port disconnected / cable pulled
                callback(None, None, None)  # signal error
                break
            except Exception:
                self.stop_event.wait(0.2)

    # ── Cleanup ───────────────────────────────────────────────────────────
    def cleanup(self):
        """Full shutdown."""
        self.disconnect()


# ═══════════════════════════════════════════════════════════════════════════════
#  ALERTS / TTS
# ═══════════════════════════════════════════════════════════════════════════════
class VoiceAlertManager:
    """
    Non-blocking text-to-speech alerts using pyttsx3.
    - Runs speech in a dedicated daemon thread (never blocks GUI)
    - Discovers voices once and alternates when two are available
    - Uses a cooldown so alerts do not repeat continuously
    - Tracks active alert signatures instead of raw text changes
    """

    LEVEL_COOLDOWNS = {
        "safe": 90,
        "warning": 45,
        "danger": 25,
    }
    DEFAULT_COOLDOWN = 45
    LEVEL_RANK = {
        "safe": 0,
        "warning": 1,
        "danger": 2,
    }

    def __init__(self):
        self.voice_ids = []
        self.engine_ready = False
        self.last_message = ""
        self.last_speak_time = 0
        self.current_signature = ()
        self.last_announced_signature = None
        self.last_announced_level = None
        self.pending_signature = ()
        self.pending_message = ""
        self.voice_index = 0
        self._lock = threading.Lock()
        self._engine_lock = threading.Lock()
        self.active_engines = set()
        self.speech_generation = 0
        self._discover_voices()

    def _discover_voices(self):
        """Load up to two voices once so later speech stays simple."""
        if not VOICE_AVAILABLE:
            return
        try:
            engine = pyttsx3.init()
            voices = engine.getProperty("voices") or []
            self.voice_ids = self._select_preferred_voices(voices)
            self.engine_ready = True
            engine.stop()
        except Exception:
            self.voice_ids = []
            self.engine_ready = False

    @staticmethod
    def _voice_descriptor(voice):
        """Combine voice metadata into one lowercase string for matching."""
        parts = [
            str(getattr(voice, "id", "")),
            str(getattr(voice, "name", "")),
            str(getattr(voice, "gender", "")),
        ]
        try:
            parts.extend(str(lang) for lang in getattr(voice, "languages", []))
        except Exception:
            pass
        return " ".join(parts).lower()

    def _select_preferred_voices(self, voices):
        """
        Try to find one female-style and one male-style voice.
        If that is not possible, fall back to the first one or two unique voices.
        """
        if not voices:
            return []

        female_keywords = (
            "female", "zira", "hazel", "susan", "aria", "samantha", "victoria"
        )
        male_keywords = (
            "male", "david", "mark", "james", "george", "daniel"
        )

        female_id = None
        male_id = None
        unique_ids = []

        for voice in voices:
            voice_id = getattr(voice, "id", None)
            if not voice_id:
                continue
            if voice_id not in unique_ids:
                unique_ids.append(voice_id)

            descriptor = self._voice_descriptor(voice)
            if female_id is None and any(key in descriptor for key in female_keywords):
                female_id = voice_id
            if male_id is None and any(key in descriptor for key in male_keywords):
                male_id = voice_id

        selected = []
        for voice_id in (female_id, male_id):
            if voice_id and voice_id not in selected:
                selected.append(voice_id)

        if len(selected) < 2:
            for voice_id in unique_ids:
                if voice_id not in selected:
                    selected.append(voice_id)
                if len(selected) == 2:
                    break

        return selected[:2]

    def _next_voice_id(self):
        """Alternate between cached voices when more than one is available."""
        if not self.voice_ids:
            return None
        voice_id = self.voice_ids[self.voice_index % len(self.voice_ids)]
        self.voice_index = (self.voice_index + 1) % len(self.voice_ids)
        return voice_id

    def _signature_level(self, signature):
        """Voice signatures start with safe/warning/danger from the AI engine."""
        if signature and signature[0] in self.LEVEL_COOLDOWNS:
            return signature[0]
        return "warning"

    def _cooldown_for(self, level):
        return self.LEVEL_COOLDOWNS.get(level, self.DEFAULT_COOLDOWN)

    def _is_escalation(self, current_level):
        if self.last_announced_level is None:
            return False
        return (
            self.LEVEL_RANK.get(current_level, 0)
            > self.LEVEL_RANK.get(self.last_announced_level, 0)
        )

    def speak(self, message, signature=()):
        """
        Speak a message when the active alert signature changes.
        If a new alert appears during cooldown, keep it pending and speak it
        once the cooldown has passed and the alert is still active. Critical
        escalation can break through a warning cooldown.
        """
        if not VOICE_AVAILABLE or not self.engine_ready or not voice_enabled:
            return False

        signature = tuple(signature or ())
        current_level = self._signature_level(signature)

        with self._lock:
            if signature != self.current_signature:
                self.current_signature = signature
                if not signature:
                    self.pending_signature = ()
                    self.pending_message = ""
                    self.last_announced_signature = None
                    self.last_announced_level = None
                    return False
                self.pending_signature = signature
                self.pending_message = message
            elif not signature:
                return False

            if not self.pending_message:
                self.pending_message = message

            if signature == self.last_announced_signature:
                return False

            now = time.time()
            cooldown = self._cooldown_for(current_level)
            if (
                (now - self.last_speak_time) < cooldown
                and not self._is_escalation(current_level)
            ):
                return False

            voice_id = self._next_voice_id()
            message_to_speak = self.pending_message
            self.last_message = message_to_speak
            self.last_speak_time = now
            self.last_announced_signature = signature
            self.last_announced_level = current_level
            self.pending_signature = ()
            self.pending_message = ""

        t = threading.Thread(
            target=self._speak_thread,
            args=(message_to_speak, voice_id, self.speech_generation),
            daemon=True
        )
        t.start()
        return True

    def speak_immediate(self, message):
        """
        Speak a one-time non-blocking message immediately.
        Used for startup greeting so it does not interfere with alert cooldowns.
        """
        if not VOICE_AVAILABLE or not self.engine_ready or not voice_enabled or not message:
            return False

        voice_id = self._next_voice_id()
        t = threading.Thread(
            target=self._speak_thread,
            args=(message, voice_id, self.speech_generation),
            daemon=True
        )
        t.start()
        return True

    def _register_engine(self, engine):
        """Track active engines so Voice OFF can stop them."""
        with self._engine_lock:
            self.active_engines.add(engine)

    def _unregister_engine(self, engine):
        """Remove an engine after speech finishes or is stopped."""
        with self._engine_lock:
            self.active_engines.discard(engine)

    def stop_all_async(self):
        """Stop any current speech without blocking the Tkinter GUI."""
        threading.Thread(target=self._stop_all_engines, daemon=True).start()

    def _stop_all_engines(self):
        """Best-effort stop for all active pyttsx3 engines."""
        with self._engine_lock:
            engines = list(self.active_engines)
        for engine in engines:
            try:
                engine.stop()
            except Exception:
                pass

    def _speak_thread(self, message, voice_id=None, generation=None):
        """Isolated thread: creates its own engine, speaks, then exits."""
        engine = None
        try:
            engine = pyttsx3.init()
            self._register_engine(engine)

            if generation is not None and generation != self.speech_generation:
                return
            if not voice_enabled:
                return

            if voice_id:
                try:
                    engine.setProperty("voice", voice_id)
                except Exception:
                    pass
            engine.setProperty("rate", 150)   # clear, moderate speed
            engine.setProperty("volume", 0.9)
            engine.say(message)
            engine.runAndWait()
        except Exception:
            pass  # never crash the app over voice
        finally:
            if engine is not None:
                try:
                    engine.stop()
                except Exception:
                    pass
                self._unregister_engine(engine)

    def disable_voice(self):
        """Turn voice off immediately and stop any speech already in progress."""
        with self._lock:
            self.speech_generation += 1
            self.current_signature = ()
            self.last_announced_signature = None
            self.last_announced_level = None
            self.last_speak_time = 0
            self.pending_signature = ()
            self.pending_message = ""
        self.stop_all_async()

    def interrupt_current_speech(self):
        """Stop any in-flight speech without turning voice off."""
        with self._lock:
            self.speech_generation += 1
        self.stop_all_async()

    def reset(self):
        """Clear state (e.g. on disconnect)."""
        with self._lock:
            self.last_message = ""
            self.last_speak_time = 0
            self.current_signature = ()
            self.last_announced_signature = None
            self.last_announced_level = None
            self.pending_signature = ()
            self.pending_message = ""


# Create global voice manager instance
voice_mgr = VoiceAlertManager()
if not voice_mgr.engine_ready:
    voice_enabled = False


def is_voice_backend_available():
    """Return True only when text-to-speech can actually start."""
    return VOICE_AVAILABLE and voice_mgr.engine_ready


class KeepAwakeManager:
    """
    Prevent Windows from sleeping while monitoring is active.
    Uses SetThreadExecutionState and restores normal behavior when disabled.
    Safe fallback: if the Windows API is unavailable, it quietly does nothing.
    """

    ES_CONTINUOUS = 0x80000000
    ES_SYSTEM_REQUIRED = 0x00000001
    ES_DISPLAY_REQUIRED = 0x00000002

    def __init__(self):
        self.active = False
        try:
            self._set_state = ctypes.windll.kernel32.SetThreadExecutionState
            self.available = True
        except Exception:
            self._set_state = None
            self.available = False

    def enable(self):
        """
        Keep the screen and system awake while monitoring is running.
        Call repeatedly without harm; the active flag avoids unnecessary calls.
        """
        if not self.available or self.active:
            return
        try:
            result = self._set_state(
                self.ES_CONTINUOUS |
                self.ES_SYSTEM_REQUIRED |
                self.ES_DISPLAY_REQUIRED
            )
            if result:
                self.active = True
        except Exception:
            self.active = False

    def disable(self):
        """Restore normal Windows sleep behavior."""
        if not self.available:
            return
        try:
            self._set_state(self.ES_CONTINUOUS)
        except Exception:
            pass
        self.active = False


keep_awake_mgr = KeepAwakeManager()


class MLComfortModel:
    """
    Loads the trained Decision Tree model for live comfort prediction.

    Features are Temperature, Humidity, CO2, and THI.
    The prediction is the Comfort_Status label.

    The model is trained separately in ml_pipeline/train_model.py and saved as a
    joblib file. The GUI only loads the saved model so startup stays quick and
    live monitoring stays responsive.
    """

    MODEL_FILE = "cattle_comfort_decision_tree.joblib"
    EXPECTED_FEATURE_COLUMNS = [
        "Temperature_C",
        "Humidity_Percent",
        "CO2_ppm",
        "THI",
    ]
    EXPECTED_TARGET_COLUMN = "Comfort_Status"

    def __init__(self):
        self.model = None
        self.feature_columns = []
        self.target_column = self.EXPECTED_TARGET_COLUMN
        self.ready = False
        self.status_message = "ML model not loaded"
        self.load_model()

    def _resolve_model_path(self):
        """
        Look for the saved model beside this script.
        If the expected filename is missing but there is exactly one .joblib
        file in the project root, use it as a safe fallback.
        """
        preferred_path = resolve_project_file(self.MODEL_FILE)
        if preferred_path.is_file():
            return preferred_path, False

        joblib_candidates = sorted(PROJECT_DIR.glob("*.joblib"))
        if len(joblib_candidates) == 1:
            return joblib_candidates[0], joblib_candidates[0].name != self.MODEL_FILE

        return preferred_path, False

    def load_model(self):
        """Load the saved model package safely, recording sklearn warnings."""
        self.model = None
        self.feature_columns = []
        self.target_column = self.EXPECTED_TARGET_COLUMN
        self.ready = False

        if not JOBLIB_AVAILABLE:
            self.status_message = "joblib not installed; ML prediction unavailable"
            return

        if not SKLEARN_AVAILABLE:
            self.status_message = "scikit-learn not installed; ML prediction unavailable"
            return

        model_path, used_fallback_filename = self._resolve_model_path()
        if not model_path.is_file():
            self.status_message = f"ML model file not found: {self.MODEL_FILE}"
            return

        try:
            # Older sklearn models can raise version warnings during unpickle.
            # We keep the app running and fall back later if prediction fails.
            with warnings.catch_warnings(record=True) as caught_warnings:
                warnings.simplefilter("always")
                model_package = joblib.load(model_path)

            version_warning = any(
                "version" in str(item.message).lower()
                or "inconsistentversionwarning" in item.category.__name__.lower()
                for item in caught_warnings
            )

            if isinstance(model_package, dict):
                model = model_package.get("model")
                feature_columns = model_package.get(
                    "feature_columns",
                    self.EXPECTED_FEATURE_COLUMNS
                )
                target_column = model_package.get(
                    "target_column",
                    self.EXPECTED_TARGET_COLUMN
                )
            else:
                # Older/simple joblib files may contain only the estimator.
                model = model_package
                feature_columns = self.EXPECTED_FEATURE_COLUMNS
                target_column = self.EXPECTED_TARGET_COLUMN

            if not hasattr(model, "predict"):
                self.status_message = "ML model has no predict method"
                return

            if list(feature_columns) != self.EXPECTED_FEATURE_COLUMNS:
                self.status_message = "ML feature order mismatch"
                return

            if target_column != self.EXPECTED_TARGET_COLUMN:
                self.status_message = "ML target column mismatch"
                return

            self.model = model
            self.feature_columns = list(feature_columns)
            self.target_column = target_column
            self.ready = True
            if version_warning:
                self.status_message = "ML model loaded with sklearn version warning"
            elif used_fallback_filename:
                self.status_message = f"ML model loaded from {model_path.name}"
            else:
                self.status_message = "ML model loaded"
        except ModuleNotFoundError as e:
            missing_module = getattr(e, "name", "") or "required package"
            if missing_module == "sklearn":
                self.status_message = "scikit-learn not installed; ML prediction unavailable"
            else:
                self.status_message = f"ML load error: missing module '{missing_module}'"
        except FileNotFoundError:
            self.status_message = f"ML model file not found: {self.MODEL_FILE}"
        except Exception as e:
            self.status_message = f"ML load error: {e}"

    @staticmethod
    def _safe_float(value):
        """Convert sensor input to a finite float, or return None if invalid."""
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(number):
            return None
        return number

    def predict(self, temp, hum, co2, thi):
        """
        Predict Comfort_Status from the current reading.

        Demo Mode and Real-Time Mode both send values through this same method.
        Input order matches training:
        Temperature_C, Humidity_Percent, CO2_ppm, THI.
        """
        if not self.ready or self.model is None:
            return "Unavailable"

        temp = self._safe_float(temp)
        hum = self._safe_float(hum)
        co2 = self._safe_float(co2)
        thi = self._safe_float(thi)

        if None in (temp, hum, co2, thi):
            return "Waiting for data"

        try:
            # One live reading becomes one feature row for the model.
            features = [[temp, hum, co2, thi]]
            return str(self.model.predict(features)[0]).strip()
        except Exception as e:
            self.status_message = f"ML prediction failed: {e}"
            return "Prediction error"


ml_comfort_model = MLComfortModel()


ML_COMFORT_STYLES = {
    "Comfortable": (GREEN, "safe"),
    "Mild Stress": (ORANGE, "warning"),
    "Moderate Stress": ("#E67E22", "warning"),
    "Severe Stress": (RED, "danger"),
}


def predict_comfort(temp, hum, co2, thi):
    """
    Predict Comfort_Status using the trained Decision Tree model.

    Feature order must match training:
    [Temperature_C, Humidity_Percent, CO2_ppm, THI]
    """
    return ml_comfort_model.predict(temp, hum, co2, thi)


def clean_status_text(status_text):
    """Remove decorative symbols before using a status inside compact labels."""
    return re.sub(r"^[^A-Za-z0-9]+\s*", "", str(status_text)).strip()


def format_ml_fallback_text(rule_based_status, trend_symbol, ml_status_message):
    """Show clearly that rule-based comfort is being used when ML is unavailable."""
    fallback_status = clean_status_text(rule_based_status)
    fallback_text = format_comfort_trend_text(
        f"Rule-based: {fallback_status}",
        trend_symbol
    )
    return f"{fallback_text}\nML: {ml_status_message}"


# ═══════════════════════════════════════════════════════════════════════════════
#  DEMO / WEATHER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════════
class WeatherFetcher:
    """
    Fetches real weather data from Open-Meteo (free, no API key).
    Step 1: Geocode place name → latitude/longitude
    Step 2: Fetch current temperature, humidity, wind speed
    """

    GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
    WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
    WEATHER_CODES = {
        0: "Clear",
        1: "Mainly Clear",
        2: "Partly Cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Rime Fog",
        51: "Light Drizzle",
        53: "Drizzle",
        55: "Dense Drizzle",
        56: "Freezing Drizzle",
        57: "Heavy Freezing Drizzle",
        61: "Light Rain",
        63: "Rain",
        65: "Heavy Rain",
        66: "Freezing Rain",
        67: "Heavy Freezing Rain",
        71: "Light Snow",
        73: "Snow",
        75: "Heavy Snow",
        77: "Snow Grains",
        80: "Rain Showers",
        81: "Heavy Showers",
        82: "Violent Showers",
        85: "Snow Showers",
        86: "Heavy Snow Showers",
        95: "Thunderstorm",
        96: "Thunderstorm Hail",
        99: "Severe Thunderstorm",
    }

    @staticmethod
    def normalize_place_text(place_name):
        """Return a cleaned API query. Blank input is handled by fetch_weather_async."""
        place_name = (place_name or "").strip()

        # Suggestions may show "68508 - Lincoln, Nebraska, United States".
        # For ZIP/postal searches, querying the postal code is more reliable.
        if " - " in place_name:
            possible_postal, _rest = place_name.split(" - ", 1)
            if any(ch.isdigit() for ch in possible_postal):
                return possible_postal.strip()

        return place_name

    @staticmethod
    def format_location_result(result, fallback="", include_postcode=False):
        """Create a compact place label for the City/ZIP suggestion list."""
        parts = [result.get("name", fallback)]
        if result.get("admin1"):
            parts.append(result["admin1"])
        if result.get("country"):
            parts.append(result["country"])

        display_name = ", ".join(part for part in parts if part)
        postcodes = result.get("postcodes") or []
        if include_postcode and postcodes:
            return f"{postcodes[0]} - {display_name}"
        return display_name

    @staticmethod
    def describe_weather_code(code):
        """Convert Open-Meteo weather code into a short readable condition."""
        return WeatherFetcher.WEATHER_CODES.get(code, "Unknown")

    @staticmethod
    def geocode(place_name):
        """
        Convert place name or ZIP code to (lat, lon, display_name).
        Returns (lat, lon, name) or raises ValueError.
        """
        place_name = WeatherFetcher.normalize_place_text(place_name)
        if not place_name:
            raise ValueError("Empty location. Enter a city, ZIP code, or location.")

        # Reliable default fallback if the field is blank or unchanged.
        if place_name.lower().replace(",", "").strip() in ("lincoln ne usa", "lincoln ne"):
            return 40.8136, -96.7026, DEFAULT_LOCATION

        def _request_results(query_text):
            params = urllib.parse.urlencode({
                "name": query_text,
                "count": 5,
                "language": "en",
                "format": "json"
            })
            url = f"{WeatherFetcher.GEO_URL}?{params}"
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read().decode())
            if data.get("error"):
                raise ValueError(data.get("reason", "Geocoding API returned an error"))
            return data.get("results", [])

        try:
            results = _request_results(place_name)
            if not results and "," in place_name:
                # City + state strings sometimes fail as a literal query.
                results = _request_results(place_name.split(",", 1)[0].strip())
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"Network error: {e}")

        if not results:
            raise ValueError(
                f"Location '{place_name}' not found.\n"
                f"Try a city, city + state, or ZIP code."
            )

        r = results[0]
        lat = r["latitude"]
        lon = r["longitude"]
        display_name = WeatherFetcher.format_location_result(r, place_name)

        return lat, lon, display_name

    @staticmethod
    def fetch_suggestions(query, count=5):
        """
        Return a short list of place suggestions for autocomplete.
        Each item is a display string such as:
          - Lincoln, Nebraska, United States
          - 68508, Nebraska, United States
        """
        query = (query or "").strip()
        if not query:
            return []
        query = WeatherFetcher.normalize_place_text(query)

        params = urllib.parse.urlencode({
            "name": query,
            "count": count,
            "language": "en",
            "format": "json"
        })
        url = f"{WeatherFetcher.GEO_URL}?{params}"

        try:
            with urllib.request.urlopen(url, timeout=8) as resp:
                data = json.loads(resp.read().decode())
        except Exception:
            return []

        suggestions = []
        seen = set()
        query_has_digit = any(ch.isdigit() for ch in query)
        for result in data.get("results", []):
            display_name = WeatherFetcher.format_location_result(
                result, query, include_postcode=query_has_digit
            )
            if display_name not in seen:
                seen.add(display_name)
                suggestions.append(display_name)

        return suggestions

    @staticmethod
    def fetch_weather(lat, lon):
        """
        Fetch current weather from Open-Meteo.
        Returns dict: {temp, humidity, wind_speed}
        """
        params = urllib.parse.urlencode({
            "latitude": lat,
            "longitude": lon,
            "current_weather": "true",
            "hourly": "relative_humidity_2m",
            "forecast_days": 1,
            "timezone": "auto"
        })
        url = f"{WeatherFetcher.WEATHER_URL}?{params}"

        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read().decode())
        except Exception as e:
            raise ValueError(f"Weather API error: {e}")

        if data.get("error"):
            raise ValueError(data.get("reason", "Weather API returned an error"))

        current = data.get("current_weather", {})
        if not current:
            raise ValueError("Weather API did not return current weather data.")
        temp = current.get("temperature", 25.0)
        wind = current.get("windspeed", 0.0)
        weather_code = current.get("weathercode")
        condition = WeatherFetcher.describe_weather_code(weather_code)

        # Humidity: get from hourly data (current hour)
        hourly = data.get("hourly", {})
        hum_list = hourly.get("relative_humidity_2m", hourly.get("relativehumidity_2m", []))
        time_list = hourly.get("time", [])
        current_hour = str(current.get("time", ""))[:13]
        hum = 60.0  # default
        if hum_list:
            for i, t in enumerate(time_list):
                if str(t)[:13] == current_hour:
                    hum = hum_list[i]
                    break
            else:
                hum = hum_list[0]

        return {
            "temp": round(temp, 1),
            "humidity": round(hum, 1),
            "wind_speed": round(wind, 1),
            "condition": condition,
        }


# ═══════════════════════════════════════════════════════════════════════════════
#  THI CALCULATION
# ═══════════════════════════════════════════════════════════════════════════════
def calculate_thi(temp, hum):
    """Temperature-Humidity Index (NRC 1971 formula)."""
    try:
        thi = (1.8 * temp + 32) - (0.55 - 0.0055 * hum) * (1.8 * temp - 26)
        return round(thi, 1)
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════════════
#  AI DECISION ENGINE (Rule-Based)
# ═══════════════════════════════════════════════════════════════════════════════
def evaluate_conditions(temp, hum, co2, thi, comfort_status=None):
    """
    Rule-based AI engine with farmer-friendly output.
    Each sensor alert has 3 parts: WHAT / WHY (with actual value) / WHAT TO DO.
    Returns a dict consumed by _apply_values() to update the status panel.
    """

    # Sensor alerts include a title, the measured reason, and an action.
    alert_titles = []
    alert_blocks = []
    announcement_titles = []
    announcement_actions = []
    voice_alerts = []

    if temp < 10:
        alert_titles.append("Cold Stress")
        announcement_titles.append("Cold Stress")
        announcement_actions.extend(["Heat", "Draft Control"])
        alert_blocks.append(
            f"Cold Stress: Temperature {temp:.1f}C is below the safe comfort limit (10C). Action: Check heating and reduce drafts."
        )
        voice_alerts.append((
            "cold_stress",
            "Warning. Cold stress risk. Check heating and reduce drafts."
        ))
    if temp > 25:
        alert_titles.append("Heat Stress")
        announcement_titles.append("Heat Stress")
        announcement_actions.extend(["Cooling", "Shade"])
        alert_blocks.append(
            f"Heat Stress: Temperature {temp:.1f}C exceeds barn comfort limit (25C). Action: Turn on fans and provide shade."
        )
        voice_alerts.append((
            "heat_stress",
            "Critical. Heat stress. Cooling and shade needed."
        ))
    if hum > 80:
        alert_titles.append("High Humidity")
        announcement_titles.append("Humidity High")
        announcement_actions.append("Ventilation")
        alert_blocks.append(
            f"High Humidity: RH {hum:.0f}% exceeds safe limit (80%). Action: Improve ventilation."
        )
        voice_alerts.append((
            "high_humidity",
            "Warning. High humidity. Improve airflow."
        ))
    if co2 > 1000:
        alert_titles.append("Poor Ventilation")
        announcement_titles.append("CO2 High")
        announcement_actions.append("Ventilation")
        alert_blocks.append(
            f"CO2 High: CO2 {int(co2)} ppm exceeds safe limit (1000 ppm). Action: Increase ventilation."
        )
        voice_alerts.append((
            "poor_ventilation",
            "Critical. Carbon dioxide is high. Increase ventilation."
        ))

    if thi is not None and thi >= 89:
        alert_titles.append("THI Danger")
        announcement_titles.insert(0, "THI Danger")
        announcement_actions.insert(0, "Cooling")
        alert_blocks.insert(0,
            f"THI Danger: THI {thi:.1f} exceeds safe limit (88). Action: Activate cooling immediately."
        )
        voice_alerts.append((
            "thi_danger",
            "Urgent. THI danger. Activate cooling immediately."
        ))
    elif thi is not None and thi >= 79:
        alert_titles.append("THI Stress")
        announcement_titles.append("THI Stress")
        announcement_actions.extend(["Cooling", "Shade"])
        alert_blocks.append(
            f"THI Stress: THI {thi:.1f} indicates heat stress risk. Action: Turn on fans and provide shade."
        )
        voice_alerts.append((
            "thi_stress",
            "Critical. THI stress. Cooling and shade needed."
        ))
    elif thi is not None and thi >= 72:
        alert_titles.append("THI Rising")
        announcement_titles.append("THI Rising")
        announcement_actions.extend(["Monitor", "Water"])
        alert_blocks.append(
            f"THI Rising: THI {thi:.1f} is above the comfort range. Action: Monitor and provide cool water."
        )
        voice_alerts.append((
            "thi_rising",
            "Warning. THI rising. Monitor and provide water."
        ))

    if alert_blocks:
        alert_text  = "\n".join(alert_blocks)
        alert_color = RED if ("THI Danger" in alert_titles or "Heat Stress" in alert_titles or "Poor Ventilation" in alert_titles) else ORANGE
    else:
        alert_text  = "Safe Conditions\nNo active sensor alert"
        alert_color = GREEN

    # ── 3. Recommendation: action only, no repeated problem details ─────
    action_phrases = []

    def add_action(text):
        if text not in action_phrases:
            action_phrases.append(text)

    if "THI Danger" in alert_titles:
        add_action("Activate cooling immediately")
    elif thi is not None and thi >= 79:
        add_action("Turn on fans")
        add_action("Provide shade")
    elif thi is not None and thi >= 72:
        add_action("Monitor closely")
        add_action("Provide cool water")

    if "Heat Stress" in alert_titles:
        add_action("Turn on fans")
        add_action("Provide shade")
    if "Cold Stress" in alert_titles:
        add_action("Check heating")
        add_action("Reduce drafts")
    if "High Humidity" in alert_titles:
        add_action("Increase ventilation")
    if "Poor Ventilation" in alert_titles:
        add_action("Increase fresh air ventilation")

    # Compact panel wording keeps actions readable in the existing fixed-width card.
    display_actions = []
    for action in action_phrases:
        action_lower = action.lower()
        if "immediately" in action_lower:
            short_action = "Cooling now"
        elif "cool" in action_lower or "fans" in action_lower:
            short_action = "Cooling"
        elif "shade" in action_lower:
            short_action = "Shade"
        elif "heating" in action_lower:
            short_action = "Heating"
        elif "draft" in action_lower:
            short_action = "Reduce drafts"
        elif "airflow" in action_lower or "ventilation" in action_lower:
            short_action = "Ventilation"
        elif "water" in action_lower:
            short_action = "Water"
        elif "monitor" in action_lower:
            short_action = "Monitor"
        else:
            short_action = action
        if short_action not in display_actions:
            display_actions.append(short_action)

    if thi is None:
        recommend_text = "Start demo or connect sensor"
        recommend_color = TEXT_SECONDARY
    elif action_phrases:
        if "Cold Stress" in alert_titles:
            recommend_text = "Cold stress risk - check heating and reduce drafts."
        elif "Poor Ventilation" in alert_titles:
            recommend_text = "CO2 high - increase fresh air ventilation."
        elif "High Humidity" in alert_titles:
            recommend_text = "High humidity detected - increase ventilation."
        elif "Heat Stress" in alert_titles or (thi is not None and thi >= 79):
            recommend_text = "Heat stress risk - turn on fans and provide shade."
        else:
            recommend_text = " + ".join(display_actions)
        if "THI Danger" in alert_titles:
            recommend_color = RED
        elif "Heat Stress" in alert_titles or "Poor Ventilation" in alert_titles or "Cold Stress" in alert_titles or thi >= 79:
            recommend_color = ORANGE
        else:
            recommend_color = "#E67E22"
    else:
        recommend_text = "Continue routine monitoring"
        recommend_color = GREEN

    if thi is not None and thi >= 89:
        summary_level = "Urgent"
        strip_level = "danger"
    elif "Heat Stress" in alert_titles or "Poor Ventilation" in alert_titles:
        summary_level = "Critical"
        strip_level = "danger"
    elif alert_titles or (thi is not None and thi >= 72):
        summary_level = "Critical" if thi is not None and thi >= 79 else "Warning"
        strip_level = "warning"
    else:
        summary_level = "Safe"
        strip_level = "safe"

    # Final safety status is rule-based so ML "Comfortable" cannot hide high humidity,
    # high CO2, or risky THI readings.
    if "THI Danger" in alert_titles:
        safety_status_text = "Critical THI Danger"
        safety_level = "danger"
        safety_color = RED
    elif "Poor Ventilation" in alert_titles:
        safety_status_text = "Ventilation Needed"
        safety_level = "danger"
        safety_color = RED
    elif "Cold Stress" in alert_titles:
        safety_status_text = "Cold Stress Warning"
        safety_level = "warning"
        safety_color = ORANGE
    elif "Heat Stress" in alert_titles or "THI Stress" in alert_titles:
        safety_status_text = "Heat Stress Warning"
        safety_level = "warning"
        safety_color = ORANGE
    elif "High Humidity" in alert_titles:
        safety_status_text = "Humidity Warning"
        safety_level = "warning"
        safety_color = ORANGE
    elif "THI Rising" in alert_titles:
        safety_status_text = "THI Rising"
        safety_level = "warning"
        safety_color = ORANGE
    else:
        safety_status_text = "Comfortable"
        safety_level = "safe"
        safety_color = GREEN

    if announcement_titles:
        compact_titles = []
        for title in announcement_titles:
            short_title = {
                "THI Danger": "THI",
                "Heat Stress": "Heat",
                "Cold Stress": "Cold",
                "Humidity High": "Humidity",
                "CO2 High": "CO2",
                "THI Stress": "THI Stress",
                "THI Rising": "THI Rising",
            }.get(title, title)
            if short_title not in compact_titles:
                compact_titles.append(short_title)

        title_summary = " | ".join(compact_titles)
        action_summary = " + ".join(display_actions) if display_actions else "Action"
        announcement_text = (
            f"{title_summary}\n"
            f"Action: {action_summary}"
        )
        strip_text = f"{summary_level} - {title_summary} || Action: {action_summary}"
    elif thi is not None and thi >= 79:
        title_summary = "THI stress"
        action_summary = "Cooling + Shade"
        announcement_text = (
            f"{title_summary}\n"
            f"Action: {action_summary}"
        )
        strip_text = f"Critical - {title_summary} || Action: {action_summary}"
    elif thi is not None and thi >= 72:
        title_summary = "THI rising"
        action_summary = "Monitor + Water"
        announcement_text = (
            f"{title_summary}\n"
            f"Action: {action_summary}"
        )
        strip_text = f"Warning - {title_summary} || Action: {action_summary}"
    else:
        announcement_text = (
            "Safe Conditions\n"
            "Action: Routine monitoring" # This line is duplicated below, can be removed.
        )
        strip_text = "Safe Conditions || Routine monitoring"

    ml_voice = clean_status_text(comfort_status) if comfort_status in ML_COMFORT_STYLES else "not available"
    thi_voice = f"{thi:.1f}" if thi is not None else "not available"

    reason_phrases = []
    if temp > 25:
        reason_phrases.append("temperature is above the heat stress limit")
    elif temp < 10: # Use elif to avoid both heat and cold stress if temp is e.g. 0
        reason_phrases.append("temperature is below the cold stress limit")
    if hum > 80:
        reason_phrases.append("humidity is above the safe comfort range")
    if co2 > 1000:
        reason_phrases.append("CO2 is high, which can mean poor ventilation")
    if thi is not None and thi >= 89:
        reason_phrases.append("THI is in the danger range")
    elif thi is not None and thi >= 79: # Use elif for THI levels
        reason_phrases.append("THI shows moderate heat stress")
    elif thi is not None and thi >= 72:
        reason_phrases.append("THI is rising above the comfortable range")

    short_reason = reason_phrases[0] if reason_phrases else "values normal"
    if reason_phrases:
        reason_sentence = "Reason: " + short_reason + "."
    else:
        reason_sentence = "Reason: values are normal."

    action_voice_phrases = [action.lower() for action in action_phrases if action] # Ensure action is not empty
    if strip_level == "danger" and "check the animals now" not in action_voice_phrases:
        action_voice_phrases.append("check the animals now")

    if action_voice_phrases:
        action_sentence = "Action: please " + ", ".join(action_voice_phrases) + "."
    else:
        action_sentence = "Action: continue routine monitoring."

    condition_summary = title_summary if announcement_titles else "Safe conditions" # Use announcement_titles to check if title_summary was set
    condition_voice = condition_summary.replace(" | ", " and ")
    display_action_summary = " + ".join(display_actions) if display_actions else "Routine monitoring"
    announcement_level_word = {
        "danger": "Critical",
        "warning": "Warning",
        "safe": "Normal",
    }.get(strip_level, summary_level) # Use strip_level for consistency
    announcement_text = (
        f"{announcement_level_word}: {condition_summary}\n"
        f"T {temp:.1f}C | RH {hum:.0f}% | CO2 {int(co2)} ppm | THI {thi_voice}\n"
        f"Reason: {short_reason}\n"
        f"Action: {display_action_summary}"
        # This announcement_text is also constructed above, consider consolidating.
    )

    voice_values = (
        f"Temperature {temp:.1f} degrees Celsius, humidity {hum:.0f} percent, "
        f"CO2 {int(co2)} ppm, THI {thi_voice}."
    )
    if strip_level == "danger":
        voice_level = "Critical"
        condition_sentence = f"{condition_voice} detected. Act now."
    elif strip_level == "warning":
        voice_level = "Warning"
        condition_sentence = f"{condition_voice} risk."
    else:
        voice_level = "Normal"
        condition_sentence = "Conditions are stable."
    
    voice_message = (
        f"{voice_level}. {condition_sentence} {voice_values} "
        f"Safety status is {safety_status_text}. ML comfort status is {ml_voice}. "
        f"{reason_sentence} {action_sentence}"
    )

    voice_signature_parts = [strip_level, condition_summary, safety_status_text, ml_voice]
    voice_signature_parts.extend(key for key, _ in voice_alerts)

    return {
        "safety_status_text":  safety_status_text,
        "safety_level":        safety_level,
        "safety_color":        safety_color,
        "alert_text":          alert_text,
        "alert_color":         alert_color,
        "recommend_text":      recommend_text,
        "recommend_color":     recommend_color,
        "announcement_text":   announcement_text,
        "announcement_level":  strip_level,
        "strip_text":          strip_text,
        "strip_level":         strip_level,
        "all_alerts":          alert_titles,
        "voice_message":       voice_message,
        "voice_signature":     tuple(voice_signature_parts),
    }



# ═══════════════════════════════════════════════════════════════════════════════
#  GUI LAYOUT
# ═══════════════════════════════════════════════════════════════════════════════
root = tk.Tk()
root.title("AI Agent – Cattle Comfort Alert System")
root.geometry("1100x700")
root.minsize(1000, 640)
root.resizable(True, True)
root.configure(bg=BG)

# Centre on screen
root.update_idletasks()
sw = root.winfo_screenwidth()
sh = root.winfo_screenheight()
x = (sw - 1100) // 2
y = (sh - 700) // 2
root.geometry(f"1100x700+{x}+{y}")

# Stable vertical layout for 14-inch / 16:10 screens.
# The graph and status rows reserve space so mode changes only update text,
# not the overall row heights.
HEADER_ROW_MIN = 50
CARD_ROW_MIN = 82
GRAPH_ROW_MIN = 245
STATUS_ROW_MIN = 128
MARQUEE_ROW_MIN = 24
CONTROL_ROW_MIN = 76
STATUS_VALUE_LINES = 4

# Responsive grid: single column stretches, rows weighted
root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=0, minsize=HEADER_ROW_MIN) # Header   – compact reserve
root.rowconfigure(1, weight=0, minsize=CARD_ROW_MIN)   # Cards    – stable reserve
root.rowconfigure(2, weight=1, minsize=GRAPH_ROW_MIN)  # Graph    – stable reserve
root.rowconfigure(3, weight=0, minsize=STATUS_ROW_MIN) # Status   – stable reserve
root.rowconfigure(4, weight=0, minsize=MARQUEE_ROW_MIN)# Alert strip – compact fixed row
root.rowconfigure(5, weight=0, minsize=CONTROL_ROW_MIN)# Controls – compact reserve

# Serial manager instance
serial_mgr = SerialManager()


def refresh_keep_awake():
    """
    Keep the PC awake only while monitoring is active.
    In this app, monitoring means either:
      - live serial monitoring is connected, or
      - the demo loop is actively generating/logging readings
    """
    monitoring_active = serial_mgr.connected or (demo_timer_id is not None)
    if monitoring_active:
        keep_awake_mgr.enable()
    else:
        keep_awake_mgr.disable()


# ═══════════════════════════════════════════════════════════════════════════════
#  1 · HEADER
# ═══════════════════════════════════════════════════════════════════════════════
# ─── Header: tighter vertically to give graph more room ──────────────────────
header_frame = tk.Frame(root, bg=HEADER_BG, pady=5)
header_frame.grid(row=0, column=0, sticky="ew")
header_frame.columnconfigure(1, weight=1)
header_frame.columnconfigure(3, weight=1)

title_frame = tk.Frame(header_frame, bg=HEADER_BG)
title_frame.grid(row=0, column=0, padx=18, sticky="w")

logo_lbl = tk.Label(
    title_frame, text="🐄",
    font=("Segoe UI Emoji", 21), bg=HEADER_BG, fg="#F7D774"
)
logo_lbl.grid(row=0, column=0, padx=(0, 10), sticky="w")

title_lbl = tk.Label(
    title_frame, text="AI Agent – Cattle Comfort Alert System",
    font=FONT_TITLE, bg=HEADER_BG, fg=HEADER_FG
)
title_lbl.grid(row=0, column=1, sticky="w")

mode_lbl = tk.Label(
    header_frame, text="● DEMO MODE",
    font=("Segoe UI", 10, "bold"), bg=HEADER_BG, fg="#F1C40F",
    width=22, height=1, anchor="e"
)
mode_lbl.grid(row=0, column=1, sticky="e")

# Connection status indicator – larger & bold so it reads clearly at a glance
conn_status_lbl = tk.Label(
    header_frame, text="⚫ Disconnected",
    font=("Segoe UI", 9, "bold"), bg=HEADER_BG, fg="#FFFFFF",
    padx=8, pady=1, width=34, anchor="center"
)
conn_status_lbl.grid(row=0, column=2, padx=8, sticky="e")

location_lbl = tk.Label(
    header_frame, text="📍 Location: Not Set",
    font=FONT_SUBTITLE, bg=HEADER_BG, fg="#BDC3C7",
    justify="right", anchor="e", width=32, height=1
)
location_lbl.grid(row=0, column=3, padx=16, sticky="e")
location_lbl.config(text=f"📍 {DEFAULT_LOCATION}")

demo_meta_lbl = tk.Label(
    header_frame, text="Demo weather not loaded yet",
    font=("Segoe UI", 8), bg=HEADER_BG, fg="#9FB0C4",
    justify="right", anchor="e", width=68, height=1
)
demo_meta_lbl.grid(row=1, column=1, columnspan=3, padx=16, sticky="e")
demo_meta_lbl.config(text="Default demo location  |  Weather not loaded yet")


# ═══════════════════════════════════════════════════════════════════════════════
#  2 · TOP ROW – SENSOR CARDS
# ═══════════════════════════════════════════════════════════════════════════════
cards_frame = tk.Frame(root, bg=BG, pady=2)
cards_frame.grid(row=1, column=0, sticky="ew", padx=16)
cards_frame.rowconfigure(0, weight=1, minsize=CARD_ROW_MIN)
for i in range(4):
    cards_frame.columnconfigure(i, weight=1, uniform="card")


def create_card(parent, col, label_text, value_text, unit_text, value_color=TEXT_PRIMARY):
    """Build a single sensor card with fixed-width value to prevent layout shake."""
    card = tk.Frame(
        parent, bg=CARD_BG, bd=0,
        highlightbackground=BORDER_COLOR, highlightthickness=1
    )
    card.grid(row=0, column=col, padx=6, pady=1, sticky="nsew", ipady=2)
    card.columnconfigure(0, weight=1)

    lbl = tk.Label(card, text=label_text, font=FONT_CARD_LABEL,
                   bg=CARD_BG, fg=TEXT_SECONDARY,
                   justify="center", wraplength=150, height=2)
    lbl.grid(row=0, column=0, pady=(4, 0))

    # Fixed width prevents layout shake when value digits change
    val = tk.Label(card, text=value_text, font=FONT_CARD_VALUE,
                   bg=CARD_BG, fg=value_color, width=6, anchor="center")
    val.grid(row=1, column=0, pady=(1, 1))

    # Center the whole status line so unit/status/arrow stay visually attached.
    unit = tk.Label(card, text=unit_text, font=FONT_CARD_UNIT,
                    bg=CARD_BG, fg=TEXT_SECONDARY,
                    anchor="center", justify="center", height=1)
    unit.grid(row=2, column=0, pady=(1, 4))

    return val, lbl, unit


temp_val, _, temp_unit_lbl = create_card(cards_frame, 0, "TEMPERATURE", "--.-", "°C", ACCENT)
hum_val, _, hum_unit_lbl  = create_card(cards_frame, 1, "HUMIDITY",    "--.-", "%",  ACCENT)
co2_val, co2_title_lbl, co2_unit_lbl = create_card(cards_frame, 2, "CO₂ LEVEL",  "---",  "ppm", ACCENT)
thi_val, _, thi_unit_lbl  = create_card(cards_frame, 3, "THI INDEX",   "--.-", "",   ACCENT)


# ═══════════════════════════════════════════════════════════════════════════════
#  3 · MIDDLE – LIVE GRAPH (Matplotlib embedded)
# ═══════════════════════════════════════════════════════════════════════════════
graph_frame = tk.Frame(
    root, bg=CARD_BG, bd=0,
    highlightbackground=BORDER_COLOR, highlightthickness=1
)
graph_frame.grid(row=2, column=0, sticky="nsew", padx=16, pady=(2, 6))
graph_frame.columnconfigure(0, weight=1)
graph_frame.rowconfigure(0, weight=1)

# ── Create figure ────────────────────────────────────────────────────────────
# Figure height follows the enlarged graph row while preserving room for labels.
fig, ax_left = plt.subplots(figsize=(10, 3.25), dpi=96)
fig.patch.set_facecolor(CARD_BG)
fig.subplots_adjust(left=0.07, right=0.92, top=0.89, bottom=0.14)
graph_style = get_graph_theme_style()


def style_graph_legend(legend):
    """Make the combined graph legend readable in both light and dark themes."""
    if legend is None:
        return

    style = get_graph_theme_style()
    frame = legend.get_frame()
    frame.set_facecolor(style["legend_bg"])
    frame.set_edgecolor(style["legend_edge"])
    frame.set_alpha(1.0)
    frame.set_linewidth(1.25)

    for text in legend.get_texts():
        text.set_color(style["legend_text"])
        text.set_fontsize(10)
        text.set_fontweight("bold")


def apply_graph_readability():
    """Refresh axis, tick, spine, title, and legend colors after theme changes."""
    style = get_graph_theme_style()

    ax_left.set_ylabel("Temp (C) / Humidity (%)", fontsize=10.5,
                       color=style["axis_text"], labelpad=5)
    ax_left.set_xlabel("Reading #", fontsize=10.5,
                       color=style["axis_text"], labelpad=3)
    ax_left.tick_params(axis="y", labelsize=9.5, colors=style["axis_text"], length=3)
    ax_left.tick_params(axis="x", labelsize=9.5, colors=style["axis_text"], length=3)
    ax_left.set_title("Live Sensor Data (AI Agent Monitoring)",
                      fontsize=10.5, fontweight="bold",
                      color=style["axis_text"], pad=6)
    ax_left.yaxis.grid(True, alpha=0.26, color=style["grid_color"],
                       linestyle="--", linewidth=0.75)
    ax_left.xaxis.grid(False)

    ax_right.set_ylabel(ax_right.get_ylabel(), fontsize=10.5,
                        color=style["tick_right"], labelpad=5)
    ax_right.tick_params(axis="y", labelsize=9.5,
                         colors=style["tick_right"], length=3)

    for ax in (ax_left, ax_right):
        for spine in ax.spines.values():
            spine.set_color(style["spine_color"])
            spine.set_linewidth(0.9)

    style_graph_legend(ax_left.get_legend())

# ── Right y-axis for CO2 (separate scale) ────────────────────────────────────
ax_right = ax_left.twinx()

# ── Style: left axis (Temp + Humidity) ───────────────────────────────────────
ax_left.set_facecolor(CARD_BG)
ax_left.set_ylabel("Temp (C) / Humidity (%)", fontsize=10,
                   color=graph_style["axis_text"], labelpad=4)
ax_left.tick_params(axis="y", labelsize=9, colors=graph_style["axis_text"], length=3)
ax_left.tick_params(axis="x", labelsize=9, colors=graph_style["axis_text"], length=3)
ax_left.set_xlabel("Reading #", fontsize=10, color=graph_style["axis_text"], labelpad=2)
ax_left.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=False))

# ── Style: right axis (CO2) ───────────────────────────────────────────────────
ax_right.set_ylabel("CO2 (ppm)", fontsize=10, color=graph_style["tick_right"], labelpad=4)
ax_right.tick_params(axis="y", labelsize=9, colors=graph_style["tick_right"], length=3)
ax_right.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))

# ── Horizontal grid only — less visual noise than full crosshatch ─────────────
ax_left.yaxis.grid(True, alpha=0.22, color=graph_style["grid_color"], linestyle="--", linewidth=0.7)
ax_left.xaxis.grid(False)
ax_left.set_axisbelow(True)

# ── Open look: hide top spines on both axes ───────────────────────────────────
for ax in (ax_left, ax_right):
    ax.spines["top"].set_visible(False)
    ax.spines["left"].set_color(BORDER_COLOR)
    ax.spines["right"].set_color(BORDER_COLOR)
    ax.spines["bottom"].set_color(BORDER_COLOR)

# ── Line objects ──────────────────────────────────────────────────────────────
#   Temp and Humidity: solid lines on left axis
#   CO2: long-dash line on right axis so it reads differently without confusion
line_temp, = ax_left.plot(
    [], [], color=COLOR_TEMP, linewidth=2.0,
    label="Temp (C)", zorder=3, solid_capstyle="round"
)
line_hum, = ax_left.plot(
    [], [], color=COLOR_HUM, linewidth=2.0,
    label="Humidity (%)", zorder=3, solid_capstyle="round"
)
line_co2, = ax_right.plot(
    [], [], color=COLOR_CO2, linewidth=2.0,
    label="CO2 (ppm)", zorder=3, solid_capstyle="round",
    linestyle=(0, (6, 3))   # long-dash: clearly different from solid lines
)

# Stable empty-state axes avoid confusing tiny decimal scales before readings start.
ax_left.set_xlim(0, 10)
ax_left.set_ylim(0, 100)
ax_right.set_ylim(300, 1500)

# ── Latest-value bullseye markers ────────────────────────────────────────────
#   White outer ring (markersize=11) + coloured inner dot (markersize=7)
#   gives a bullseye that stands out on any background colour.
dot_temp_bg, = ax_left.plot([], [], color="white",  marker="o",
                             markersize=11, zorder=4, linestyle="None")
dot_hum_bg,  = ax_left.plot([], [], color="white",  marker="o",
                             markersize=11, zorder=4, linestyle="None")
dot_co2_bg,  = ax_right.plot([], [], color="white", marker="o",
                              markersize=11, zorder=4, linestyle="None")
dot_temp, = ax_left.plot([], [], color=COLOR_TEMP, marker="o",
                          markersize=7, zorder=5, linestyle="None")
dot_hum,  = ax_left.plot([], [], color=COLOR_HUM,  marker="o",
                          markersize=7, zorder=5, linestyle="None")
dot_co2,  = ax_right.plot([], [], color=COLOR_CO2, marker="o",
                           markersize=7, zorder=5, linestyle="None")

# ── Legend: all 3 series in one box ──────────────────────────────────────────
legend_handles = [line_temp, line_hum, line_co2]
legend_labels  = [h.get_label() for h in legend_handles]
legend = ax_left.legend(
    legend_handles, legend_labels,
    loc="upper left", bbox_to_anchor=(0.01, 0.99), fontsize=10,
    framealpha=1.0, edgecolor=graph_style["legend_edge"],
    fancybox=True,
    borderaxespad=0.25,
    handlelength=2.0,
    handletextpad=0.65,
    borderpad=0.75,
    labelspacing=0.45,
    labelcolor=graph_style["legend_text"],
    facecolor=graph_style["legend_bg"],
)
style_graph_legend(legend)


def refresh_graph_legend():
    """Rebuild the graph legend after dynamic label changes."""
    graph_style = get_graph_theme_style()
    legend_handles = [line_temp, line_hum, line_co2]
    legend_labels = [h.get_label() for h in legend_handles]
    old_legend = ax_left.get_legend()
    if old_legend:
        old_legend.remove()
    legend = ax_left.legend(
        legend_handles, legend_labels,
        loc="upper left", bbox_to_anchor=(0.01, 0.99), fontsize=10,
        framealpha=1.0, edgecolor=graph_style["legend_edge"],
        fancybox=True,
        borderaxespad=0.25,
        handlelength=2.0,
        handletextpad=0.65,
        borderpad=0.75,
        labelspacing=0.45,
        labelcolor=graph_style["legend_text"],
        facecolor=graph_style["legend_bg"],
    )
    style_graph_legend(legend)


def update_demo_mode_display():
    """
    Keep Demo Mode labels clear without adding clutter.
    This updates:
      - header mode text
      - header location / last-updated summary
      - CO2 labels so demo values are clearly marked as simulated
    """
    demo_active = demo_var.get() and not serial_mgr.connected and demo_timer_id is not None
    weather_ready = weather_cache["available"]

    if serial_mgr.connected:
        mode_lbl.config(text="● LIVE MODE", fg=GREEN)
        if weather_ready:
            location_lbl.config(text=f"📍 {weather_cache['location_name']}", fg="#BDC3C7")
            demo_meta_lbl.config(
                text=(
                    f"Cached outdoor weather  |  T {weather_cache['temp']}C  |  "
                    f"RH {weather_cache['hum']}%  |  Updated {weather_cache['last_updated']}"
                )
            )
        else:
            location_lbl.config(text=f"📍 {DEFAULT_LOCATION}", fg="#BDC3C7")
            demo_meta_lbl.config(text="System Status: Monitoring Active")
        co2_title_lbl.config(text="CO₂ LEVEL")
        line_co2.set_label("CO2 (ppm)")
        ax_right.set_ylabel("CO2 (ppm)", fontsize=9, color=COLOR_CO2, labelpad=4)
    elif demo_active:
        conn_status_lbl.config(text="Demo Active (No Sensor Connected)", fg="#FFFFFF", bg=GREEN)
        if weather_ready:
            mode_lbl.config(text="● OUTDOOR WEATHER DEMO", fg="#F1C40F")
            location_lbl.config(text=f"📍 {weather_cache['location_name']}", fg="#2ECC71")

            meta_parts = ["Outdoor Weather Demo Data", f"Updated {weather_cache['last_updated']}"]
            if weather_cache["wind"] is not None:
                meta_parts.append(f"Wind {weather_cache['wind']} km/h")
            if weather_cache["condition"]:
                meta_parts.append(weather_cache["condition"])
            meta_parts.append("CO2 simulated")
            meta_parts.append("System Status: Monitoring Active")
            demo_meta_lbl.config(text="  |  ".join(meta_parts))
        else:
            mode_lbl.config(text="● SIMULATED BARN DEMO", fg="#F1C40F")
            location_lbl.config(text=f"📍 {DEFAULT_LOCATION}", fg="#BDC3C7")
            demo_meta_lbl.config(text="Simulated Barn Demo Data  |  Barn temp/humidity simulated  |  CO2 simulated  |  System Status: Monitoring Active")

        co2_title_lbl.config(text="SIMULATED CO2\n(DEMO MODE)")
        line_co2.set_label("Simulated CO2 (Demo)")
        ax_right.set_ylabel("Simulated CO2 (ppm)", fontsize=9, color=COLOR_CO2, labelpad=4)
    else:
        conn_status_lbl.config(text="Disconnected", fg="#FFFFFF", bg=ORANGE)
        mode_lbl.config(text="● STANDBY", fg="#BDC3C7")
        if weather_ready:
            location_lbl.config(text=f"📍 Demo Location: {weather_cache['location_name']}", fg="#BDC3C7")
            demo_meta_lbl.config(
                text=(
                    f"Outdoor weather cached  |  T {weather_cache['temp']}C  |  "
                    f"RH {weather_cache['hum']}%  |  Updated {weather_cache['last_updated']}  |  Demo OFF"
                )
            )
        else:
            location_lbl.config(text=f"📍 {DEFAULT_LOCATION}", fg="#BDC3C7")
            demo_meta_lbl.config(text="Default demo location  |  Demo OFF")

        co2_title_lbl.config(text="CO₂ LEVEL")
        line_co2.set_label("CO2 (ppm)")
        ax_right.set_ylabel("CO2 (ppm)", fontsize=9, color=COLOR_CO2, labelpad=4)

    # Keep the default demo location visible whenever weather has not been fetched yet.
    if not weather_ready and not serial_mgr.connected:
        location_lbl.config(text=f"📍 {DEFAULT_LOCATION}", fg="#BDC3C7")
        if demo_active:
            demo_meta_lbl.config(text="Simulated Barn Demo Data  |  Barn temp/humidity simulated  |  CO2 simulated  |  System Status: Monitoring Active")
        else:
            demo_meta_lbl.config(text="Default demo location  |  Demo OFF")

    refresh_graph_legend()
    apply_graph_readability()
    canvas.draw_idle()


def get_trend_symbol(current_value, previous_value, stable_threshold):
    """Return ↑, ↓, or → by comparing the current value with the previous value."""
    if previous_value is None:
        return "→"

    delta = current_value - previous_value
    if abs(delta) <= stable_threshold:
        return "→"
    return "↑" if delta > 0 else "↓"


COMFORT_SEVERITY_RANKS = {
    "normal": 0,
    "comfortable": 0,
    "safe": 0,
    "thi rising": 1,
    "humidity warning": 1,
    "mild stress": 1,
    "heat stress warning": 2,
    "ventilation needed": 2,
    "moderate stress": 2,
    "severe stress": 3,
    "thi danger": 4,
    "critical": 4,
}


def get_comfort_rank(status_text):
    """Convert comfort status text into a severity rank for trend direction."""
    clean_text = str(status_text).lower()
    for label, rank in COMFORT_SEVERITY_RANKS.items():
        if label in clean_text:
            return rank
    return 0


def get_comfort_trend_symbol(current_status, previous_status):
    """Comfort trend: ↑ means stress is worse, ↓ means comfort is improving."""
    if previous_status is None:
        return "→"

    current_rank = get_comfort_rank(current_status)
    previous_rank = get_comfort_rank(previous_status)
    if current_rank == previous_rank:
        return "→"
    return "↑" if current_rank > previous_rank else "↓"


def get_card_indicator(sensor_key, value):
    """Return a compact status word + color for the top sensor cards."""
    if sensor_key == "temp":
        if value < 10:
            return "Low", ORANGE
        if value > 30:
            return "High", RED
        if value > 25:
            return "High", ORANGE
        return "Normal", GREEN

    if sensor_key == "hum":
        if value > 80:
            return "High", ORANGE
        return "Normal", GREEN

    if sensor_key == "co2":
        if value > 1000:
            return "High", RED
        return "Normal", GREEN

    if sensor_key == "thi":
        if value >= 89:
            return "High", RED
        if value >= 72:
            return "High", ORANGE
        return "Normal", GREEN

    return "Normal", TEXT_SECONDARY


def set_card_trend(unit_label, base_unit, trend_symbol, status_text="", status_color=TEXT_SECONDARY):
    """Keep unit/status/arrow on one centered line inside each top card."""
    parts = []
    if base_unit:
        parts.append(base_unit)
    if status_text:
        parts.append(status_text.upper())
    if trend_symbol:
        parts.append(trend_symbol)
    unit_label.config(
        # Single spaces keep the arrow close to HIGH/NORMAL instead of floating.
        text=" ".join(parts).strip(),
        fg=status_color,
        font=("Segoe UI", 11, "bold" if status_text else "normal")
    )


def format_comfort_trend_text(base_text, trend_symbol):
    """Attach the Comfort Status arrow directly after the status wording."""
    clean_text = " ".join(str(base_text).split())
    return f"{clean_text} {trend_symbol}".strip()


def get_level_palette(level):
    """Soft background palette for safe / warning / danger states."""
    palettes = {
        "safe": {
            "light_bg": "#EDF9F0",
            "dark_bg": "#14261B",
            "accent": GREEN,
            "label_fg": "#1F6B3B",
            "label_fg_dark": "#D8FCE3",
            "label_bg_light": "#D8F1DE",
            "label_bg_dark": "#1E5A36",
        },
        "warning": {
            "light_bg": "#FFF6E8",
            "dark_bg": "#302410",
            "accent": ORANGE,
            "label_fg": "#9A5B00",
            "label_fg_dark": "#FFE8BF",
            "label_bg_light": "#FFE8BF",
            "label_bg_dark": "#7A4D07",
        },
        "danger": {
            "light_bg": "#FFFDFD",
            "dark_bg": "#341719",
            "accent": RED,
            "label_fg": "#A63224",
            "label_fg_dark": "#FFE1DC",
            "label_bg_light": "#F4E4E2",
            "label_bg_dark": "#8E2B24",
        },
        "neutral": {
            "light_bg": STATUS_BG,
            "dark_bg": STATUS_BG,
            "accent": ACCENT,
            "label_fg": "#44566C" if current_theme == "light" else "#D6E2F0",
            "label_fg_dark": "#D6E2F0",
            "label_bg_light": "#E3EAF2",
            "label_bg_dark": "#24344A",
        },
    }
    return palettes.get(level, palettes["neutral"])


def style_status_item(value_label, level, value_fg):
    """Apply selective severity styling while keeping headings distinct."""
    palette = get_level_palette(level)
    item_bg = palette["dark_bg"] if current_theme == "dark" else palette["light_bg"]
    if level in ("warning", "danger"):
        if current_theme == "dark":
            header_bg = palette["label_bg_dark"]
            header_fg = palette["label_fg_dark"]
        else:
            header_bg = palette["label_bg_light"]
            header_fg = palette["label_fg"]
    elif current_theme == "dark":
        header_bg = "#253550"
        header_fg = "#E6EEF8"
    else:
        header_bg = "#EAF0F7"
        header_fg = "#1B2A4A"

    outer = value_label.master.master
    accent_bar = outer.winfo_children()[0]
    wrapper = value_label.master
    header = wrapper.winfo_children()[0]

    outer.config(bg=item_bg)
    outer.config(
        highlightbackground=palette["accent"] if level in ("warning", "danger") else item_bg,
        highlightthickness=2 if level in ("warning", "danger") else 0
    )
    accent_bar.config(bg=palette["accent"])
    wrapper.config(bg=item_bg)
    header.config(bg=header_bg, fg=header_fg)
    value_label.config(bg=item_bg, fg=value_fg)


def set_connection_status(text, level):
    """Show connection state as a simple color badge in the header."""
    global connection_status_level

    if demo_var.get() and not serial_mgr.connected:
        text = "Demo Active (No Sensor Connected)"
        level = "safe"

    connection_status_level = level

    badge_colors = {
        "safe": GREEN,
        "warning": ORANGE,
        "danger": RED,
    }
    conn_status_lbl.config(
        text=text,
        fg="#FFFFFF",
        bg=badge_colors.get(level, HEADER_BG)
    )


def reset_trend_labels():
    """Return card unit labels to their base text when monitoring stops."""
    global previous_temp_value, previous_hum_value, previous_co2_value
    global previous_thi_value, previous_comfort_status

    temp_unit_lbl.config(text="°C", fg=TEXT_SECONDARY, font=FONT_CARD_UNIT)
    hum_unit_lbl.config(text="%", fg=TEXT_SECONDARY, font=FONT_CARD_UNIT)
    co2_unit_lbl.config(text="ppm", fg=TEXT_SECONDARY, font=FONT_CARD_UNIT)
    thi_unit_lbl.config(text="", fg=TEXT_SECONDARY, font=FONT_CARD_UNIT)

    # Reset stored values so a new monitoring session begins with stable arrows.
    previous_temp_value = None
    previous_hum_value = None
    previous_co2_value = None
    previous_thi_value = None
    previous_comfort_status = None


def set_card_titles_for_monitoring():
    """Restore normal live/demo card titles."""
    temp_unit_lbl.master.winfo_children()[0].config(text="TEMPERATURE")
    hum_unit_lbl.master.winfo_children()[0].config(text="HUMIDITY")
    if demo_var.get() and not serial_mgr.connected:
        co2_title_lbl.config(text="SIMULATED CO2\n(DEMO MODE)")
    else:
        co2_title_lbl.config(text="CO₂ LEVEL")
    thi_unit_lbl.master.winfo_children()[0].config(text="THI INDEX")


def set_card_titles_for_standby(has_history):
    """Make retained card values clearly read as historical values."""
    if has_history:
        temp_unit_lbl.master.winfo_children()[0].config(text="LAST RECORDED\nTEMPERATURE")
        hum_unit_lbl.master.winfo_children()[0].config(text="LAST RECORDED\nHUMIDITY")
        co2_title_lbl.config(text="LAST RECORDED\nCO₂")
        thi_unit_lbl.master.winfo_children()[0].config(text="LAST RECORDED\nTHI")
    else:
        temp_unit_lbl.master.winfo_children()[0].config(text="TEMPERATURE")
        hum_unit_lbl.master.winfo_children()[0].config(text="HUMIDITY")
        co2_title_lbl.config(text="CO₂ LEVEL")
        thi_unit_lbl.master.winfo_children()[0].config(text="THI INDEX")


def reset_empty_graph_view():
    """Keep the graph readable before data is available."""
    ax_left.set_xlim(0, 10)
    ax_left.set_ylim(0, 100)
    ax_right.set_ylim(300, 1500)
    canvas.draw_idle()


def show_standby_status(announce=False):
    """Show a logically consistent standby state."""
    voice_mgr.reset()
    has_history = bool(data_time)
    set_card_titles_for_standby(has_history)

    if has_history:
        comfort_val.config(text="Monitoring paused\nLast readings retained", fg=TEXT_SECONDARY)
        alert_val.config(text="Paused\nNo new alert evaluation", fg=TEXT_SECONDARY)
        recommend_val.config(text="Resume demo or connect ESP32 for live updates", fg=TEXT_SECONDARY)
        if announcement_val.cget("text").strip():
            announcement_val.config(text="Paused\nPrevious announcement retained", fg=TEXT_SECONDARY)
        else:
            announcement_val.config(text="Paused\nMonitoring stopped", fg=TEXT_SECONDARY)
        set_marquee_message(
            "Standby Mode | Monitoring paused | Last recorded values shown",
            "neutral"
        )
    else:
        temp_val.config(text="--.-", fg=ACCENT)
        hum_val.config(text="--.-", fg=ACCENT)
        co2_val.config(text="---", fg=ACCENT)
        thi_val.config(text="--.-", fg=ACCENT)
        reset_trend_labels()
        comfort_val.config(text="No readings yet\nStart demo or connect ESP32", fg=TEXT_SECONDARY)
        alert_val.config(text="No active alert\nWaiting for first reading", fg=TEXT_SECONDARY)
        recommend_val.config(text="Start demo or connect ESP32 for monitoring", fg=TEXT_SECONDARY)
        announcement_val.config(text="System ready\nWaiting for sensor or demo data", fg=TEXT_SECONDARY)
        set_marquee_message(
            "Standby Mode | Monitoring paused | Start demo or connect sensor",
            "neutral"
        )

    for label in (comfort_val, alert_val, recommend_val, announcement_val):
        style_status_item(label, "neutral", TEXT_SECONDARY)

    if announce:
        speak_standby_message()

# ── X-axis: integer ticks only, max 10 ───────────────────────────────────────
ax_left.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))

# Final readability pass so legend/axes stay clear in both themes.
apply_graph_readability()

# ── Embed canvas in Tkinter ────────────────────────────────────────────────────
canvas = FigureCanvasTkAgg(fig, master=graph_frame)
canvas_widget = canvas.get_tk_widget()
canvas_widget.config(bg=CARD_BG, bd=0, highlightthickness=0)
canvas_widget.grid(row=0, column=0, sticky="nsew")
canvas.draw()


def update_graph():
    """
    Redraw the live graph after every sensor reading.
    Always called from the main thread via _apply_values().
    Uses draw_idle() — prevents flicker and never blocks the GUI.
    """
    if len(data_time) < 1:
        return

    t_list    = list(data_time)
    temp_list = list(data_temp)
    hum_list  = list(data_hum)
    co2_list  = list(data_co2)

    # ── Update main lines ─────────────────────────────────────────────────
    line_temp.set_data(t_list, temp_list)
    line_hum.set_data(t_list, hum_list)
    line_co2.set_data(t_list, co2_list)

    # ── Update bullseye markers at latest reading ─────────────────────────
    last_t    = [t_list[-1]]
    last_temp = [temp_list[-1]]
    last_hum  = [hum_list[-1]]
    last_co2  = [co2_list[-1]]

    for dot_bg, dot, last_y_left in [
        (dot_temp_bg, dot_temp, last_temp),
        (dot_hum_bg,  dot_hum,  last_hum),
    ]:
        dot_bg.set_data(last_t, last_y_left)
        dot.set_data(last_t, last_y_left)

    dot_co2_bg.set_data(last_t, last_co2)
    dot_co2.set_data(last_t, last_co2)

    # ── X-axis: right buffer of 1.2 so the latest dot is not clipped ─────
    ax_left.set_xlim(t_list[0] - 0.5, t_list[-1] + 1.2)

    # ── Left Y-axis: Temp + Humidity with dynamic padding ─────────────────
    all_left  = temp_list + hum_list
    y_range_l = max(all_left) - min(all_left)
    pad_l     = max(y_range_l * 0.08, 3)      # minimum 3-unit pad
    ax_left.set_ylim(
        max(0, min(all_left) - pad_l),
        max(all_left) + pad_l * 1.5            # extra top space for legend
    )

    # ── Right Y-axis: CO2 with dynamic padding ────────────────────────────
    y_range_r = max(co2_list) - min(co2_list)
    pad_r     = max(y_range_r * 0.10, 30)     # minimum 30-ppm pad
    ax_right.set_ylim(
        max(0, min(co2_list) - pad_r),
        max(co2_list) + pad_r
    )

    # ── Flicker-free redraw ───────────────────────────────────────────────
    canvas.draw_idle()


# ═══════════════════════════════════════════════════════════════════════════════
#  4 · STATUS PANEL  –  more padding so alerts/recommendations breathe
# ═══════════════════════════════════════════════════════════════════════════════
status_frame = tk.Frame(
    root, bg=STATUS_BG, pady=4,
    highlightbackground=BORDER_COLOR, highlightthickness=2
)
status_frame.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 3))
status_frame.rowconfigure(0, weight=1)
for i in range(4):
    status_frame.columnconfigure(i, weight=1, uniform="status")


def create_status_item(parent, col, label_text, value_text, value_fg=TEXT_PRIMARY,
                       value_font_size=12, value_bold=False):
    """
    Build a single status item with a left-border accent stripe.
    value_font_size / value_bold allow per-item emphasis.
    """
    outer = tk.Frame(parent, bg=STATUS_BG)
    outer.grid(row=0, column=col, padx=5, pady=4, sticky="nsew")
    outer.columnconfigure(1, weight=1)
    outer.rowconfigure(0, weight=1)

    # Slightly wider accent bar improves section visibility at a glance.
    accent_bar = tk.Frame(outer, bg=ACCENT, width=4)
    accent_bar.grid(row=0, column=0, rowspan=2, sticky="ns", padx=(0, 7))

    wrapper = tk.Frame(outer, bg=STATUS_BG)
    wrapper.grid(row=0, column=1, sticky="nsew")
    wrapper.columnconfigure(0, weight=1)
    wrapper.rowconfigure(1, weight=1)

    # Section header chip: intentionally neutral so it stays distinct from alert text.
    header_bg = "#253550" if current_theme == "dark" else "#DDE6F0"
    header_fg = "#E6EEF8" if current_theme == "dark" else "#1B2A4A"
    lbl = tk.Label(wrapper, text=label_text,
                   font=("Segoe UI", 9, "bold"),
                   bg=header_bg, fg=header_fg, anchor="w",
                   padx=9, pady=2, relief="flat")
    lbl.grid(row=0, column=0, sticky="w")

    # Value label
    weight = "bold" if value_bold else "normal"
    val = tk.Label(wrapper, text=value_text,
                   font=("Segoe UI", value_font_size, weight),
                   bg=STATUS_BG, fg=value_fg,
                   anchor="nw", wraplength=260, justify="left",
                   height=STATUS_VALUE_LINES)
    val.grid(row=1, column=0, sticky="nsew", pady=(3, 1))

    return val


# Comfort: normal size, green default
comfort_val = create_status_item(status_frame, 0, "COMFORT STATUS",
                                 "Waiting for readings", TEXT_SECONDARY,
                                 value_font_size=11, value_bold=True)
# Current Alert: bold + slightly larger so it reads fast under any conditions
alert_val   = create_status_item(status_frame, 1, "CURRENT ALERT",
                                 "No active alert", TEXT_SECONDARY,
                                 value_font_size=12, value_bold=True)
# Recommendation: standard size, generous wrap
recommend_val = create_status_item(status_frame, 2, "RECOMMENDATION",
                                    "Start demo or connect sensor", TEXT_SECONDARY,
                                    value_font_size=11, value_bold=True)
# Last Announcement: small, secondary colour — keeps it unobtrusive
announcement_val = create_status_item(status_frame, 3, "LAST ANNOUNCEMENT",
                                       "System ready", TEXT_SECONDARY,
                                       value_font_size=10, value_bold=True)


def update_status_wraplengths(_event=None):
    """Keep status text wrapping inside each panel without changing row height."""
    for value_label in (comfort_val, alert_val, recommend_val, announcement_val):
        wrapper_width = value_label.master.winfo_width()
        if wrapper_width > 40:
            value_label.config(wraplength=max(150, wrapper_width - 8))


status_frame.bind("<Configure>", update_status_wraplengths)
root.after_idle(update_status_wraplengths)


# ═══════════════════════════════════════════════════════════════════════════════
#  5 · SCROLLING ALERT STRIP  –  compact right-to-left status marquee
# ═══════════════════════════════════════════════════════════════════════════════
marquee_message = ""
marquee_level = "neutral"
marquee_after_id = None
marquee_hover_paused = False
marquee_waiting_at_right = True
MARQUEE_SPEED = 1.0
MARQUEE_DELAY_MS = 35

marquee_frame = tk.Frame(
    root, bg=CONTROL_BG, height=MARQUEE_ROW_MIN,
    highlightbackground=BORDER_COLOR, highlightthickness=1
)
# Full-width strip lets the text start at the true right edge of the window.
marquee_frame.grid(row=4, column=0, sticky="ew", padx=0, pady=(0, 2))
marquee_frame.grid_propagate(False)
marquee_frame.columnconfigure(0, weight=1)

marquee_canvas = tk.Canvas(
    marquee_frame, height=MARQUEE_ROW_MIN - 4,
    bg=CONTROL_BG, bd=0, highlightthickness=0
)
marquee_canvas.grid(row=0, column=0, sticky="ew")

marquee_text = marquee_canvas.create_text(
    0, (MARQUEE_ROW_MIN - 4) // 2,
    text="Standby Mode | Monitoring paused | Start demo or connect sensor",
    anchor="w", font=("Segoe UI", 9, "bold"), fill=TEXT_SECONDARY
)


def get_marquee_colors(level):
    """Return readable marquee colors for light/dark themes."""
    if current_theme == "dark":
        colors = {
            "safe":    ("#11261B", "#D8FCE3", GREEN),
            "warning": ("#2A210F", "#FFE8BF", ORANGE),
            "danger":  ("#2A1717", "#FFE1DC", RED),
            "neutral": ("#111827", "#D6E2F0", ACCENT),
        }
    else:
        colors = {
            "safe":    ("#EDF9F0", "#1F6B3B", GREEN),
            "warning": ("#FFF6E8", "#9A5B00", ORANGE),
            "danger":  ("#FFFDFD", "#A63224", RED),
            "neutral": ("#EEF3F8", "#44566C", ACCENT),
        }
    return colors.get(level, colors["neutral"])


def apply_marquee_style():
    """Keep the alert strip readable after theme or state changes."""
    bg, fg, border = get_marquee_colors(marquee_level)
    marquee_frame.config(bg=bg, highlightbackground=border)
    marquee_canvas.config(bg=bg)
    marquee_canvas.itemconfig(marquee_text, fill=fg)


def set_marquee_message(message, level="neutral"):
    """Update the compact alert strip without duplicating long panel text."""
    global marquee_message, marquee_level
    clean_message = " ".join(str(message).split())
    clean_message = clean_message.replace("||", " || ")
    clean_message = " ".join(clean_message.split())
    if clean_message == marquee_message and level == marquee_level:
        return

    marquee_message = clean_message
    marquee_level = level
    # No leading spaces: anchor="w" can now place the first visible character
    # exactly at the right edge before the text scrolls into view.
    marquee_canvas.itemconfig(marquee_text, text=marquee_message)
    # Place new messages at the right edge after Tkinter has measured the canvas.
    root.after_idle(reset_marquee_to_right)
    apply_marquee_style()


def reset_marquee_to_right(_event=None):
    """Place the alert text at the extreme right edge before scrolling."""
    global marquee_waiting_at_right
    canvas_width = marquee_canvas.winfo_width()

    # During startup, Tkinter may report width=1. Wait until the real width exists.
    if canvas_width <= 20:
        root.after(80, reset_marquee_to_right)
        return

    # With anchor="w", x=canvas_width means the text starts at the far right edge.
    marquee_canvas.coords(
        marquee_text,
        canvas_width,
        (MARQUEE_ROW_MIN - 4) // 2
    )
    marquee_waiting_at_right = True


def pause_marquee(_event=None):
    """Pause scrolling while the mouse is hovering over the alert strip."""
    global marquee_hover_paused
    marquee_hover_paused = True


def resume_marquee(_event=None):
    """Resume scrolling when the mouse leaves the alert strip."""
    global marquee_hover_paused
    marquee_hover_paused = False


def animate_marquee():
    """Scroll alert text smoothly from right to left without blocking Tkinter."""
    global marquee_after_id, marquee_waiting_at_right
    if not marquee_hover_paused:
        canvas_width = marquee_canvas.winfo_width()
        bbox = marquee_canvas.bbox(marquee_text)

        if canvas_width > 20 and bbox:
            marquee_canvas.move(marquee_text, -MARQUEE_SPEED, 0)
            bbox = marquee_canvas.bbox(marquee_text)

            # The text has entered the visible strip once its left edge is inside.
            if bbox and bbox[0] < canvas_width:
                marquee_waiting_at_right = False

            # Proper news ticker rule: restart only after the full text
            # has completely disappeared beyond the left edge.
            if bbox and bbox[2] < 0:
                reset_marquee_to_right()
    marquee_after_id = root.after(MARQUEE_DELAY_MS, animate_marquee)


def start_marquee():
    """Start the marquee only after the window has had time to get its real size."""
    global marquee_after_id
    if marquee_after_id is not None:
        return

    root.after_idle(reset_marquee_to_right)
    marquee_after_id = root.after(MARQUEE_DELAY_MS, animate_marquee)


def handle_marquee_resize(event):
    """Keep the ticker correct after resizing without jumping during normal scroll."""
    bbox = marquee_canvas.bbox(marquee_text)
    if not bbox:
        reset_marquee_to_right()
        return

    # If the text is waiting at the right edge or already off-screen,
    # recalculate the start using the new real canvas width.
    if marquee_waiting_at_right or bbox[2] < 0:
        reset_marquee_to_right()


# Hovering over the alert strip pauses the marquee; leaving resumes it.
marquee_canvas.bind("<Enter>", pause_marquee)
marquee_canvas.bind("<Leave>", resume_marquee)
marquee_canvas.bind("<Configure>", handle_marquee_resize)
marquee_canvas.tag_bind(marquee_text, "<Enter>", pause_marquee)
marquee_canvas.tag_bind(marquee_text, "<Leave>", resume_marquee)
marquee_frame.bind("<Enter>", pause_marquee)
marquee_frame.bind("<Leave>", resume_marquee)


# ═══════════════════════════════════════════════════════════════════════════════
#  6 · BOTTOM CONTROLS  –  split into 3 logical groups in a single compact row
# ═══════════════════════════════════════════════════════════════════════════════
controls_frame = tk.Frame(root, bg=CONTROL_BG, pady=5)
controls_frame.grid(row=5, column=0, sticky="ew", pady=(0, 8))
controls_frame.columnconfigure(0, weight=1)
controls_frame.rowconfigure(0, weight=1, minsize=CONTROL_ROW_MIN)

# Inner frame  -  holds 3 labelled group boxes with the location group flexible.
inner_controls = tk.Frame(controls_frame, bg=CONTROL_BG)
inner_controls.grid(row=0, column=0, sticky="ew", padx=16)
inner_controls.rowconfigure(0, weight=1, minsize=CONTROL_ROW_MIN)
inner_controls.columnconfigure(0, weight=0, minsize=250)
inner_controls.columnconfigure(1, weight=1, minsize=520)
inner_controls.columnconfigure(2, weight=0, minsize=330)


def make_group_label(parent, text):
    """Small caption above a control group."""
    return tk.Label(parent, text=text,
                    font=("Segoe UI", 7, "bold"), bg=CONTROL_BG,
                    fg=TEXT_SECONDARY)


def styled_button(parent, text, width=10, bg_color=ACCENT, fg_color="#FFF"):
    """Flat-styled button with padding balanced against the switch toggles."""
    return tk.Button(
        parent, text=text, font=FONT_BUTTON,
        bg=bg_color, fg=fg_color,
        activebackground=bg_color, activeforeground=fg_color,
        bd=0, relief="flat", cursor="hand2",
        width=width, pady=4, padx=8
    )


class SwitchToggle(tk.Canvas):
    """Small pure-Tkinter ON/OFF switch used in the compact control bar."""

    def __init__(self, parent, label, value=False, command=None,
                 width=96, height=32, on_color=GREEN, off_color="#7F8C8D"):
        super().__init__(
            parent, width=width, height=height,
            bg=CONTROL_BG, bd=0, highlightthickness=0,
            cursor="hand2"
        )
        self.label = label
        self.value = bool(value)
        self.command = command
        self.on_color = on_color
        self.off_color = off_color
        self.switch_width = width
        self.switch_height = height
        self.bind("<Button-1>", self._clicked)
        self.draw()

    def _clicked(self, _event=None):
        if self.command:
            self.command()

    def set_command(self, command):
        self.command = command

    def set_state(self, value, label=None):
        self.value = bool(value)
        if label:
            self.label = label
        self.config(bg=CONTROL_BG)
        self.draw()

    def draw(self):
        self.delete("all")
        pad = 3
        radius = self.switch_height - (pad * 2)
        track_color = self.on_color if self.value else self.off_color
        knob_x = self.switch_width - radius - pad if self.value else pad
        state_text = "ON" if self.value else "OFF"
        text = f"{self.label} {state_text}"

        # Rounded track using two circles plus a center rectangle.
        self.create_oval(pad, pad, pad + radius, pad + radius,
                         fill=track_color, outline=track_color)
        self.create_oval(self.switch_width - radius - pad, pad,
                         self.switch_width - pad, pad + radius,
                         fill=track_color, outline=track_color)
        self.create_rectangle(pad + radius / 2, pad,
                              self.switch_width - radius / 2 - pad, pad + radius,
                              fill=track_color, outline=track_color)

        # White knob makes the state obvious. Text is placed beside it so it is never covered.
        knob_margin = 4
        self.create_oval(knob_x + knob_margin, pad + knob_margin,
                         knob_x + radius - knob_margin, pad + radius - knob_margin,
                         fill="#FFFFFF", outline="#FFFFFF")
        if self.value:
            text_x = (pad + knob_x) / 2
        else:
            text_x = (knob_x + radius + self.switch_width - pad) / 2
        self.create_text(
            text_x, self.switch_height / 2,
            text=text, fill="#FFFFFF",
            font=("Segoe UI", 7, "bold")
        )


# ╌╌╌╌╌╌╌╌╌╌╌╌╌  Group A: CONNECTION  ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
grp_conn = tk.Frame(inner_controls, bg=CONTROL_BG,
                    highlightbackground=BORDER_COLOR, highlightthickness=1,
                    padx=12, pady=7)
grp_conn.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
grp_conn.columnconfigure(1, weight=1)
grp_conn.columnconfigure(3, weight=1)

make_group_label(grp_conn, "CONNECTION").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))

com_label = tk.Label(grp_conn, text="COM:", font=FONT_CONTROL,
                     bg=CONTROL_BG, fg=TEXT_PRIMARY)
com_label.grid(row=1, column=0, padx=(0, 4))

com_var = tk.StringVar(value="")
com_dropdown = ttk.Combobox(
    grp_conn, textvariable=com_var, values=[],
    font=FONT_CONTROL, width=10, height=5, state="readonly"
)
com_dropdown.grid(row=1, column=1, padx=(0, 6), ipady=2, sticky="ew")

refresh_btn = styled_button(grp_conn, "Refresh Ports", width=12, bg_color="#95A5A6")
refresh_btn.grid(row=1, column=2, padx=(0, 6), sticky="ew")

connect_btn = styled_button(grp_conn, "Connect", width=10, bg_color="#27AE60")
connect_btn.grid(row=1, column=3, sticky="ew")


# ╌╌╌╌╌╌╌╌╌╌╌╌╌  Group B: DEMO / LOCATION  ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
grp_demo = tk.Frame(inner_controls, bg=CONTROL_BG,
                    highlightbackground=BORDER_COLOR, highlightthickness=1,
                    padx=12, pady=7)
grp_demo.grid(row=0, column=1, padx=10, sticky="nsew")
grp_demo.columnconfigure(2, weight=1)
grp_demo.columnconfigure(3, weight=0)

make_group_label(grp_demo, "DEMO / LOCATION").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))

demo_var = tk.BooleanVar(value=False)
demo_btn = SwitchToggle(
    grp_demo, "DEMO", value=demo_var.get(),
    width=108, on_color="#F39C12", off_color="#7F8C8D"
)
demo_btn.grid(row=1, column=0, padx=(0, 10), sticky="w")

loc_label = tk.Label(grp_demo, text="City/ZIP:", font=FONT_CONTROL,
                     bg=CONTROL_BG, fg=TEXT_PRIMARY)
loc_label.grid(row=1, column=1, padx=(0, 5), sticky="e")

loc_var = tk.StringVar(value=DEFAULT_LOCATION)
loc_entry = tk.Entry(grp_demo, textvariable=loc_var, font=FONT_CONTROL,
                     width=20, bd=1, relief="solid")
loc_entry.grid(row=1, column=2, padx=(0, 8), ipady=5, sticky="ew")

fetch_btn = styled_button(grp_demo, "Fetch Weather", width=13, bg_color="#2E86DE")
fetch_btn.grid(row=1, column=3, sticky="ew")

# Lightweight autocomplete dropdown shown only while suggestions are available.
suggestions_frame = tk.Frame(
    root, bg=CONTROL_BG,
    highlightbackground=BORDER_COLOR, highlightthickness=1
)
suggestions_frame.columnconfigure(0, weight=1)
suggestions_frame.place(x=0, y=0, width=1, height=1)
suggestions_frame.lower()

suggestions_listbox = tk.Listbox(
    suggestions_frame,
    height=3,
    font=FONT_CONTROL,
    activestyle="none",
    relief="flat",
    bd=0,
    exportselection=False
)
suggestions_listbox.grid(row=0, column=0, sticky="ew")


# ╌╌╌╌╌╌╌╌╌╌╌╌╌  Group C: ACTIONS  ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
grp_actions = tk.Frame(inner_controls, bg=CONTROL_BG,
                       highlightbackground=BORDER_COLOR, highlightthickness=1,
                       padx=12, pady=7)
grp_actions.grid(row=0, column=2, padx=(10, 0), sticky="nsew")
grp_actions.columnconfigure(0, weight=1)
grp_actions.columnconfigure(3, weight=1)

make_group_label(grp_actions, "ACTIONS").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))

save_btn  = styled_button(grp_actions, "Save CSV",   width=9,  bg_color="#8E44AD")
save_btn.grid(row=1, column=0, padx=(0, 8), sticky="ew")

voice_var = tk.BooleanVar(value=voice_enabled)
voice_btn = SwitchToggle(
    grp_actions, "VOICE", value=voice_var.get(),
    width=112, on_color="#16A085", off_color="#7F8C8D"
)
voice_btn.grid(row=1, column=1, padx=(0, 8))

theme_btn = SwitchToggle(
    grp_actions, "DARK", value=(current_theme == "dark"),
    width=96, on_color="#34495E", off_color="#7F8C8D"
)
theme_btn.grid(row=1, column=2, padx=(0, 8))

exit_btn  = styled_button(grp_actions, "Exit",       width=7,  bg_color="#E74C3C")
exit_btn.grid(row=1, column=3, sticky="ew")

def set_demo_button_state(enabled):
    """Refresh the compact Demo ON/OFF switch."""
    demo_btn.set_state(enabled, label="DEMO")


def set_voice_button_state(enabled):
    """Refresh the compact Voice ON/OFF switch."""
    voice_btn.set_state(enabled, label="VOICE")


def set_theme_button_state():
    """Refresh the theme switch so dark mode state is obvious."""
    theme_btn.set_state(current_theme == "dark", label="DARK")


def update_autocomplete_theme():
    """Keep the location suggestion list readable in light and dark themes."""
    if current_theme == "dark":
        list_bg = "#16213E"
        list_fg = "#E8E8E8"
        select_bg = "#2E86DE"
        select_fg = "#FFFFFF"
    else:
        list_bg = "#FFFFFF"
        list_fg = "#2C3E50"
        select_bg = "#D6EAF8"
        select_fg = "#1B2A4A"

    suggestions_frame.config(bg=CONTROL_BG, highlightbackground=BORDER_COLOR)
    suggestions_listbox.config(
        bg=list_bg,
        fg=list_fg,
        selectbackground=select_bg,
        selectforeground=select_fg,
        highlightbackground=BORDER_COLOR,
        highlightcolor=BORDER_COLOR
    )
    loc_entry.config(
        bg=list_bg,
        fg=list_fg,
        insertbackground=list_fg,
        highlightbackground=BORDER_COLOR,
        highlightcolor=ACCENT
    )


def position_location_suggestions(show=False):
    """Position autocomplete as an overlay so it never changes control-bar height."""
    if not show:
        suggestions_frame.place_configure(width=1, height=1)
        suggestions_frame.lower()
        return

    root.update_idletasks()
    popup_height = 76
    x = loc_entry.winfo_rootx() - root.winfo_rootx()
    entry_top = loc_entry.winfo_rooty() - root.winfo_rooty()
    entry_bottom = entry_top + loc_entry.winfo_height()
    right_edge = fetch_btn.winfo_rootx() + fetch_btn.winfo_width() - root.winfo_rootx()
    width = max(220, right_edge - x)

    if root.winfo_height() - entry_bottom >= popup_height + 8:
        y = entry_bottom + 4
    else:
        y = max(0, entry_top - popup_height - 4)

    suggestions_frame.place_configure(x=x, y=y, width=width, height=popup_height)
    suggestions_frame.lift()


def hide_location_suggestions():
    """Hide the autocomplete dropdown and clear any old results."""
    global autocomplete_results, suggestions_visible
    autocomplete_results = []
    suggestions_visible = False
    suggestions_listbox.delete(0, tk.END)
    position_location_suggestions(False)


def show_location_suggestions(suggestions):
    """Show a short list of matching place suggestions under the input field."""
    global autocomplete_results, suggestions_visible
    autocomplete_results = suggestions[:5]
    suggestions_listbox.delete(0, tk.END)

    for item in autocomplete_results:
        suggestions_listbox.insert(tk.END, item)

    if autocomplete_results:
        suggestions_visible = True
        position_location_suggestions(True)
    else:
        suggestions_visible = False
        position_location_suggestions(False)


def show_location_no_match():
    """Show a compact no-match helper without blocking the GUI."""
    global autocomplete_results, suggestions_visible
    autocomplete_results = []
    suggestions_visible = True
    suggestions_listbox.delete(0, tk.END)
    suggestions_listbox.insert(tk.END, NO_MATCH_TEXT)
    position_location_suggestions(True)


def apply_location_suggestion(_event=None):
    """Fill the location entry with the selected suggestion."""
    selection = suggestions_listbox.curselection()
    if not selection:
        return

    chosen_text = suggestions_listbox.get(selection[0])
    if chosen_text == NO_MATCH_TEXT:
        return "break"

    loc_var.set(chosen_text)
    hide_location_suggestions()
    loc_entry.icursor(tk.END)
    loc_entry.focus_set()
    return "break"


def move_focus_to_suggestions(_event=None):
    """Let the Down key jump into the suggestion list when available."""
    if suggestions_visible and suggestions_listbox.size() > 0:
        suggestions_listbox.focus_set()
        suggestions_listbox.selection_clear(0, tk.END)
        suggestions_listbox.selection_set(0)
        suggestions_listbox.activate(0)
        return "break"
    return None


def handle_location_entry_return(_event=None):
    """Use the first suggestion on Enter; otherwise fetch the typed location."""
    if suggestions_visible and suggestions_listbox.size() > 0:
        first_item = suggestions_listbox.get(0)
        if first_item != NO_MATCH_TEXT:
            suggestions_listbox.selection_clear(0, tk.END)
            suggestions_listbox.selection_set(0)
            suggestions_listbox.activate(0)
            return apply_location_suggestion()

    fetch_weather_async()
    return "break"


def schedule_location_autocomplete(_event=None):
    """Debounce location autocomplete so typing does not spam the API."""
    global autocomplete_after_id, autocomplete_request_id
    if _event is not None and _event.keysym in {
        "Up", "Down", "Left", "Right", "Return", "Tab", "Escape", "Shift_L", "Shift_R"
    }:
        if _event.keysym == "Escape":
            hide_location_suggestions()
        return

    if autocomplete_after_id is not None:
        root.after_cancel(autocomplete_after_id)
        autocomplete_after_id = None

    query = loc_var.get().strip()
    if len(query) < 2:
        hide_location_suggestions()
        return

    autocomplete_request_id += 1
    request_id = autocomplete_request_id
    autocomplete_after_id = root.after(
        300,
        lambda q=query, rid=request_id: fetch_location_suggestions_async(q, rid)
    )


def fetch_location_suggestions_async(query, request_id):
    """Fetch autocomplete suggestions in the background."""
    global autocomplete_after_id
    autocomplete_after_id = None

    def _worker():
        suggestions = WeatherFetcher.fetch_suggestions(query, count=5)
        root.after(0, update_location_suggestions, query, request_id, suggestions)

    threading.Thread(target=_worker, daemon=True).start()


def update_location_suggestions(query, request_id, suggestions):
    """Update the dropdown only if the user is still typing the same query."""
    if request_id != autocomplete_request_id:
        return

    current_text = loc_var.get().strip()
    if current_text != query:
        return

    if suggestions:
        show_location_suggestions(suggestions)
    else:
        show_location_no_match()


grp_demo.bind("<Configure>", lambda _event: position_location_suggestions(suggestions_visible))


# ═══════════════════════════════════════════════════════════════════════════════
#  SENSOR CALLBACKS & GUI LOGIC
# ═══════════════════════════════════════════════════════════════════════════════

def build_com_dropdown_ports(real_ports):
    """
    Keep real pyserial ports first, then add COM1-COM5 placeholders until
    the dropdown has at least five choices. Placeholders are display-only;
    the app still connects only when the user clicks Connect.
    """
    dropdown_ports = list(real_ports)

    for placeholder in COM_PLACEHOLDERS:
        if len(dropdown_ports) >= 5:
            break
        if placeholder not in dropdown_ports:
            dropdown_ports.append(placeholder)

    return dropdown_ports


def refresh_ports():
    """Rescan real ESP32/USB serial ports and refresh the dropdown."""
    real_ports = SerialManager.list_ports()
    dropdown_ports = build_com_dropdown_ports(real_ports)

    com_dropdown["values"] = dropdown_ports
    current_port = com_var.get()
    if current_port in dropdown_ports:
        com_var.set(current_port)
    elif real_ports:
        com_var.set(real_ports[0])
    else:
        com_var.set(COM_PLACEHOLDERS[0])

    if serial_mgr.connected:
        return
    if not SERIAL_AVAILABLE:
        set_connection_status("pyserial not installed - run: pip install pyserial", "danger")
    elif real_ports:
        set_connection_status(
            f"Disconnected - {len(real_ports)} real COM port(s) found; click Connect when ready",
            "warning"
        )
    else:
        set_connection_status(
            "Disconnected - no ESP32 COM port found; showing COM1-COM5 placeholders",
            "warning"
        )


def is_valid_sensor_reading(*values):
    """Return True only when all sensor values are real finite numbers."""
    # This protects the ML model from bad serial or missing demo values.
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return False
        if not math.isfinite(number):
            return False
    return True


def show_ml_waiting_message():
    """Show a safe ML status when a valid reading is not available yet."""
    # The comfort panel shows that ML is waiting instead of crashing on empty data.
    comfort_val.config(
        text="Predicted: Waiting for data",
        fg=TEXT_SECONDARY
    )
    style_status_item(comfort_val, "neutral", TEXT_SECONDARY)


def update_gui_values(temp, hum, co2):
    """Thread-safe GUI update via root.after(). Called from serial thread."""
    if temp is None:
        # Serial error — connection lost
        root.after(0, handle_serial_error)
        return
    if not is_valid_sensor_reading(temp, hum, co2):
        root.after(0, show_ml_waiting_message)
        return

    # Real-Time Mode: ESP32 values use the same THI and ML path as Demo Mode.
    thi = calculate_thi(temp, hum)
    root.after(0, _apply_values, temp, hum, co2, thi)


def highlight_value(label, final_fg):
    """Brief flash effect to highlight a value update."""
    label.config(fg="#FFFFFF" if current_theme == "dark" else "#1B2A4A")
    label.after(150, lambda: label.config(fg=final_fg))


def _apply_values(temp, hum, co2, thi):
    """Actually update GUI labels + graph + AI status (runs on main thread)."""
    global reading_count
    global previous_temp_value, previous_hum_value, previous_co2_value
    global previous_thi_value, previous_comfort_status

    if not is_valid_sensor_reading(temp, hum, co2) or thi is None:
        show_ml_waiting_message()
        return

    # Shared path: Demo Mode and Real-Time Mode both arrive here before ML.
    set_card_titles_for_monitoring()

    # ── Update card labels with highlight ─────────────────────────────
    T = THEMES[current_theme]
    accent = T["ACCENT"]

    # Compare each current reading with the previous reading for clear arrows.
    temp_trend = get_trend_symbol(temp, previous_temp_value, 0.3)
    hum_trend = get_trend_symbol(hum, previous_hum_value, 1.0)
    co2_trend = get_trend_symbol(co2, previous_co2_value, 20)
    thi_trend = get_trend_symbol(thi, previous_thi_value, 0.4) if thi is not None else "→"
    temp_state, temp_state_color = get_card_indicator("temp", temp)
    hum_state, hum_state_color = get_card_indicator("hum", hum)
    co2_state, co2_state_color = get_card_indicator("co2", co2)
    thi_state, thi_state_color = get_card_indicator("thi", thi) if thi is not None else ("", TEXT_SECONDARY)

    temp_val.config(text=f"{temp:.1f}")
    highlight_value(temp_val, accent)
    set_card_trend(temp_unit_lbl, "°C", temp_trend, temp_state, temp_state_color)

    hum_val.config(text=f"{hum:.1f}")
    highlight_value(hum_val, accent)
    set_card_trend(hum_unit_lbl, "%", hum_trend, hum_state, hum_state_color)

    co2_val.config(text=f"{int(co2)}")
    highlight_value(co2_val, accent)
    set_card_trend(co2_unit_lbl, "ppm", co2_trend, co2_state, co2_state_color)

    if thi is not None:
        thi_val.config(text=f"{thi:.1f}")
        # Color-code THI
        if thi < 72:
            thi_color = GREEN
        elif thi < 80:
            thi_color = ORANGE
        else:
            thi_color = RED
        highlight_value(thi_val, thi_color)
        set_card_trend(thi_unit_lbl, "", thi_trend, thi_state, thi_state_color)

    # ── AI Decision Engine ────────────────────────────────────────────
    # ML stays visible, but rule-based safety status drives the main comfort panel.
    ml_prediction = predict_comfort(temp, hum, co2, thi)
    comfort_status_for_ai = ml_prediction if ml_prediction in ML_COMFORT_STYLES else None
    ai = evaluate_conditions(temp, hum, co2, thi, comfort_status_for_ai)
    comfort_color = ai["safety_color"]
    comfort_level = ai["safety_level"]
    comfort_status_for_trend = ai["safety_status_text"]

    # Comfort arrow uses severity ranking, not just the THI numeric arrow.
    comfort_trend = get_comfort_trend_symbol(
        comfort_status_for_trend,
        previous_comfort_status
    )
    safety_line = format_comfort_trend_text(
        f"Safety Status: {ai['safety_status_text']}",
        comfort_trend
    )
    if ml_prediction in ML_COMFORT_STYLES:
        comfort_text = f"{safety_line}\nML Comfort Status: {ml_prediction}"
    else:
        if ml_prediction == "Unavailable":
            ml_status_message = ml_comfort_model.status_message
        elif ml_prediction in ("Waiting for data", "Prediction error"):
            ml_status_message = ml_prediction
        else:
            ml_status_message = f"Unexpected output: {ml_prediction}"
        comfort_text = format_ml_fallback_text(
            ai["safety_status_text"],
            comfort_trend,
            ml_status_message
        )

    alert_val.config(text=ai["alert_text"],         fg=ai["alert_color"])
    recommend_val.config(
        text=ai["recommend_text"],
        fg=ai["recommend_color"]
    )
    announcement_val.config(
        text=ai["announcement_text"],
        fg=ORANGE if ai["all_alerts"] else ai["recommend_color"]
    )

    if ai["strip_level"] == "danger":
        alert_level = "danger"
    elif ai["all_alerts"]:
        alert_level = "warning"
    else:
        alert_level = "safe"

    comfort_val.config(text=comfort_text, fg=comfort_color)
    style_status_item(comfort_val, comfort_level, comfort_color)
    style_status_item(alert_val, alert_level, ai["alert_color"])
    style_status_item(recommend_val, comfort_level, ai["recommend_color"])
    style_status_item(
        announcement_val,
        ai["announcement_level"],
        ai["recommend_color"] if not ai["all_alerts"] else ai["alert_color"]
    )

    set_marquee_message(ai["strip_text"], ai["strip_level"])

    # Update reading count in window title bar (shows data is flowing)
    root.title(f"AI Agent – Cattle Comfort Alert System  |  Reading #{reading_count}")

    # ── Voice Alerts ──────────────────────────────────────────────────
    # Spoken alert includes condition, sensor values, reason, and action.
    voice_mgr.speak(ai["voice_message"], ai["voice_signature"])

    # ── Append to data buffers ────────────────────────────────────────
    reading_count += 1
    data_time.append(reading_count)
    data_temp.append(temp)
    data_hum.append(hum)
    data_co2.append(co2)
    if thi is not None:
        data_thi.append(thi)

    # Store current values after all arrows are calculated for the next update.
    previous_temp_value = temp
    previous_hum_value = hum
    previous_co2_value = co2
    previous_thi_value = thi
    previous_comfort_status = comfort_status_for_trend

    # ── CSV Logging (continuous) ─────────────────────────────────────
    csv_saved_flag_update(False)
    csv_log.append({
        "Reading":       reading_count,
        "Timestamp":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Temp_C":        round(temp, 1),
        "Humidity_%":    round(hum, 1),
        "CO2_ppm":       int(co2),
        "THI":           thi if thi else "",
        "Comfort":       ai["safety_status_text"],
        "Alert":         ai["alert_text"],
        "Recommendation": ai["recommend_text"],
        "ML_Predicted_Status": ml_prediction,
    })

    # ── Redraw graph ──────────────────────────────────────────────────
    update_graph()


def handle_serial_error():
    """Handle unexpected serial disconnection."""
    serial_mgr.disconnect()
    voice_mgr.reset()
    refresh_keep_awake()
    update_demo_mode_display()
    reset_trend_labels()
    show_standby_status(announce=True)
    set_connection_status("🔴 Connection Lost", "danger")
    connect_btn.config(text="Connect", bg="#27AE60")
    mode_lbl.config(text="● DISCONNECTED", fg=RED)
    messagebox.showwarning(
        "Connection Lost",
        "Serial connection was lost.\nCheck cable and reconnect."
    )


def toggle_connect():
    """Connect or disconnect serial port."""
    if serial_mgr.connected:
        # ── Disconnect ──
        serial_mgr.disconnect()
        voice_mgr.reset()
        refresh_keep_awake()
        connect_btn.config(text="Connect", bg="#27AE60")
        set_connection_status("⚫ Disconnected", "warning")
        reset_trend_labels()
        show_standby_status(announce=True)
        update_demo_mode_display()
    else:
        # ── Connect ──
        port = com_var.get()
        if not port:
            messagebox.showinfo(
                "No Port Selected",
                "Please select a COM port.\nClick Refresh Ports to rescan."
            )
            return

        ok, msg = serial_mgr.connect(port, baudrate=9600)
        if ok:
            connect_btn.config(text="Disconnect", bg="#E74C3C")
            set_connection_status(f"🟢 {port} Connected", "safe")
            mode_lbl.config(text="● LIVE MODE", fg=GREEN)
            # Start reading in background thread
            serial_mgr.start_reading(update_gui_values)
            refresh_keep_awake()
            update_demo_mode_display()
            speak_time_based_system_message("Live monitoring is now active.", include_greeting=False)
        else:
            set_connection_status(f"Connection failed: {port}", "danger")
            messagebox.showerror("Connection Failed", msg)


# ═══════════════════════════════════════════════════════════════════════════════
#  DEMO MODE SIMULATOR (with Weather API support)
# ═══════════════════════════════════════════════════════════════════════════════
demo_step = 0  # phase counter for cycling data


def generate_demo_co2():
    """Return stable barn-like demo CO2; real CO2 still comes only from ESP32."""
    cycle = demo_step / 45.0
    co2 = 720 + 90 * math.sin(cycle) + 25 * math.sin(cycle / 3.0)
    co2 += random.uniform(-6, 6)
    return round(max(520, min(950, co2)), 0)


def generate_demo_data():
    """
    Generate demo sensor values.
    • If weather was fetched: use OUTDOOR temp/hum + small noise, SIMULATED CO2
    • If no weather: use realistic simulated barn values
    """
    global demo_step
    demo_step += 1

    if weather_cache["available"]:
        # Mode A: outdoor weather demo data + simulated CO2.
        base_temp = weather_cache["temp"]
        base_hum  = weather_cache["hum"]

        # Add small natural fluctuations
        temp = base_temp + random.uniform(-0.8, 0.8)
        hum  = base_hum + random.uniform(-1.5, 1.5)
        temp = round(max(0, min(55, temp)), 1)
        hum  = round(max(5, min(99, hum)), 1)

        # Labeling makes it clear these low/high values are outdoor weather, not barn air.
        co2 = generate_demo_co2()
    else:
        # Mode B: simulated barn demo data while weather is loading or unavailable.
        cycle = demo_step / 30.0

        temp = 21.5 + 1.7 * math.sin(cycle)
        temp += random.uniform(-0.3, 0.3)
        temp = round(max(18, min(25, temp)), 1)

        hum = 58 + 6 * math.sin(cycle + 1.0)
        hum += random.uniform(-0.8, 0.8)
        hum = round(max(48, min(68, hum)), 1)

        co2 = generate_demo_co2()

    return temp, hum, co2


def apply_weather_demo_reading():
    """Feed cached outdoor weather into the dashboard when Demo Mode is active."""
    if not demo_var.get() or serial_mgr.connected or not weather_cache["available"]:
        return

    temp = round(float(weather_cache["temp"]), 1)
    hum = round(float(weather_cache["hum"]), 1)
    co2 = generate_demo_co2()
    thi = calculate_thi(temp, hum)
    _apply_values(temp, hum, co2, thi)


def demo_loop():
    """Feed simulated data into the same pipeline as live serial data."""
    global demo_timer_id

    if not demo_var.get() or serial_mgr.connected:
        demo_timer_id = None
        return

    temp, hum, co2 = generate_demo_data()
    thi = calculate_thi(temp, hum)
    _apply_values(temp, hum, co2, thi)

    # Schedule next reading in 2 seconds
    demo_timer_id = root.after(2000, demo_loop)


def start_demo():
    """Start the demo simulation loop."""
    global demo_timer_id
    if not serial_mgr.connected:
        # Keep any user-entered or previously fetched location. Use Lincoln only
        # when there is no location text at all.
        requested_place = loc_var.get().strip() or DEFAULT_LOCATION
        if not weather_cache["available"]:
            fetch_weather_async(show_errors=True, place_name=requested_place)
    if demo_timer_id is None:
        demo_loop()
        speak_time_based_system_message("Demo monitoring is now active.", include_greeting=False)
    refresh_keep_awake()
    update_demo_mode_display()


def stop_demo(announce=True):
    """Stop the demo simulation loop."""
    global demo_timer_id
    if demo_timer_id is not None:
        root.after_cancel(demo_timer_id)
        demo_timer_id = None
    refresh_keep_awake()
    if not serial_mgr.connected:
        show_standby_status(announce=announce)
    update_demo_mode_display()


# ═══════════════════════════════════════════════════════════════════════════════
#  FETCH WEATHER (runs in background thread)
# ═══════════════════════════════════════════════════════════════════════════════
def fetch_weather_async(show_errors=True, place_name=None, fallback_to_default=False):
    """
    Called when user clicks 'Fetch Weather'.
    Runs geocoding + weather fetch in a background thread.
    """
    global weather_fetch_in_progress, weather_request_id

    hide_location_suggestions()
    if weather_fetch_in_progress and place_name is None:
        return
    if str(fetch_btn.cget("state")) == "disabled" and place_name is None:
        return

    entered_place = place_name if place_name is not None else loc_var.get()
    entered_place = (entered_place or "").strip()
    place = WeatherFetcher.normalize_place_text(entered_place)

    if not place:
        place = DEFAULT_LOCATION
        if show_errors:
            messagebox.showwarning(
                "Empty Location",
                f"Please enter a city, ZIP code, or location.\n\n"
                f"Using default location: {DEFAULT_LOCATION}"
            )
        loc_var.set(DEFAULT_LOCATION)

    # Disable button while fetching
    weather_request_id += 1
    request_id = weather_request_id
    weather_fetch_in_progress = True
    fetch_btn.config(text="Fetching...", state="disabled", bg="#95A5A6")

    def _do_fetch():
        try:
            # Step 1: Geocode
            lat, lon, display_name = WeatherFetcher.geocode(place)

            # Step 2: Fetch weather
            w = WeatherFetcher.fetch_weather(lat, lon)

            # Step 3: Update GUI/cache on main thread after stale-request check.
            root.after(
                0,
                _on_fetch_success,
                request_id,
                display_name,
                w
            )

        except ValueError as e:
            root.after(
                0,
                _on_fetch_error,
                request_id,
                str(e),
                show_errors,
                fallback_to_default
            )
        except Exception as e:
            root.after(
                0,
                _on_fetch_error,
                request_id,
                f"Unexpected error:\n{e}",
                show_errors,
                fallback_to_default
            )

    threading.Thread(target=_do_fetch, daemon=True).start()


def _on_fetch_success(request_id, display_name, weather):
    """Update GUI after successful weather fetch (main thread)."""
    global weather_fetch_in_progress
    if request_id != weather_request_id:
        return
    weather_fetch_in_progress = False

    # Cache is updated only after the request ID is confirmed current.
    weather_cache["temp"] = weather["temp"]
    weather_cache["hum"] = weather["humidity"]
    weather_cache["wind"] = weather["wind_speed"]
    weather_cache["condition"] = weather["condition"]
    weather_cache["location_name"] = display_name
    weather_cache["last_updated"] = datetime.now().strftime("%H:%M:%S")
    weather_cache["available"] = True

    # Update header location
    location_lbl.config(
        text=f"📍 {display_name}",
        fg="#2ECC71"
    )

    demo_meta_lbl.config(
        text=(
            f"Weather cached for {display_name}  |  "
            f"T {weather['temp']}C  |  RH {weather['humidity']}%  |  "
            f"Wind {weather['wind_speed']} km/h  |  {weather['condition']}"
        )
    )

    # Re-enable fetch button
    fetch_btn.config(text="Fetch Weather", state="normal", bg="#2E86DE")
    update_demo_mode_display()

    # If Demo Mode is already running, show fetched weather values immediately.
    if demo_var.get() and not serial_mgr.connected:
        apply_weather_demo_reading()


def _on_fetch_error(request_id, error_msg, show_popup=True, fallback_to_default=False):
    """Handle fetch failure (main thread)."""
    global weather_fetch_in_progress
    if request_id != weather_request_id:
        return
    weather_fetch_in_progress = False

    # Demo Mode keeps running with fallback simulated values when the API fails.
    fetch_btn.config(text="Fetch Weather", state="normal", bg="#2E86DE")
    hide_location_suggestions()
    update_demo_mode_display()

    location_not_found = str(error_msg).startswith("Location '")
    if location_not_found and not fallback_to_default:
        warning_text = (
            f"{error_msg}\n\n"
            f"Using default location: {DEFAULT_LOCATION}"
        )
        if show_popup:
            messagebox.showwarning("Location Not Found", warning_text)
        loc_var.set(DEFAULT_LOCATION)
        fetch_weather_async(
            show_errors=False,
            place_name=DEFAULT_LOCATION,
            fallback_to_default=True
        )
        return

    if show_popup:
        messagebox.showerror("Weather Fetch Failed", error_msg)


def toggle_demo():
    """Toggle demo mode on/off."""
    if demo_var.get():
        # Currently ON → turn OFF
        demo_var.set(False)
        set_demo_button_state(False)
        stop_demo()
    else:
        # Currently OFF → turn ON
        demo_var.set(True)
        set_demo_button_state(True)
        if not serial_mgr.connected:
            start_demo()
    update_demo_mode_display()


def toggle_voice():
    """Toggle voice alerts on/off."""
    global voice_enabled
    if voice_var.get():
        voice_var.set(False)
        voice_enabled = False
        voice_mgr.disable_voice()
        voice_mgr.reset()
        set_voice_button_state(False)
        announcement_val.config(text="🔇 Voice OFF\nAction: Visual alerts only", fg=TEXT_SECONDARY)
    else:
        if not is_voice_backend_available():
            voice_var.set(False)
            voice_enabled = False
            set_voice_button_state(False)
            announcement_val.config(
                text="Voice unavailable\nInstall or configure pyttsx3",
                fg=TEXT_SECONDARY
            )
            return
        voice_var.set(True)
        voice_enabled = True
        set_voice_button_state(True)
        voice_mgr.reset()  # allow immediate alert after re-enable
        announcement_val.config(text="🔊 Voice ON\nAction: Future alerts will be spoken", fg=ORANGE)


def get_local_hour():
    """Read the current local hour from the operating system clock."""
    return time.localtime().tm_hour


def get_time_based_greeting():
    """Return a greeting based on the current local hour."""
    hour = get_local_hour()
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def get_startup_location_context():
    """
    Resolve the current location context for startup.
    Default is Lincoln, NE, USA unless the user changed the location field.
    """
    location_text = loc_var.get().strip()
    return location_text or DEFAULT_LOCATION


def speak_time_based_system_message(activity_text, include_greeting=True):
    """Speak a short system message, with greeting only when explicitly needed."""
    if include_greeting:
        message = f"{get_time_based_greeting()}. {activity_text}"
        display_message = "System active\nVoice ready"
    else:
        message = activity_text
        display_message = activity_text
    if voice_mgr.speak_immediate(message):
        announcement_val.config(text=display_message, fg=ORANGE)
        return True
    return False


def speak_standby_message():
    """Safely announce standby without replaying old critical alerts."""
    voice_mgr.reset()
    if voice_mgr.speak_immediate("Standby mode. Monitoring paused."):
        announcement_val.config(text="Standby Mode\nMonitoring paused", fg=TEXT_SECONDARY)
        return True
    return False


def speak_startup_greeting():
    """
    Speak a startup greeting once only.
    This uses a separate non-blocking path so it does not consume alert cooldown.
    """
    global startup_greeting_done
    if startup_greeting_done:
        return
    startup_greeting_done = True

    # Keep the current location context resolved, even though the spoken
    # sentence stays short and clean.
    _ = get_startup_location_context()
    speak_time_based_system_message(
        "AI Agent for Cattle Comfort Alert System is active.",
        include_greeting=True
    )


# ═══════════════════════════════════════════════════════════════════════════════
#  DARK / LIGHT THEME TOGGLE
# ═══════════════════════════════════════════════════════════════════════════════
def apply_theme(theme_name):
    """
    Apply a theme to ALL widgets and the matplotlib graph.
    theme_name: 'light' or 'dark'
    """
    global current_theme, BG, CARD_BG, HEADER_BG, HEADER_FG
    global ACCENT, TEXT_PRIMARY, TEXT_SECONDARY, BORDER_COLOR
    global STATUS_BG, CONTROL_BG

    current_theme = theme_name
    T = THEMES[theme_name]

    BG             = T["BG"]
    CARD_BG        = T["CARD_BG"]
    HEADER_BG      = T["HEADER_BG"]
    HEADER_FG      = T["HEADER_FG"]
    ACCENT         = T["ACCENT"]
    TEXT_PRIMARY   = T["TEXT_PRIMARY"]
    TEXT_SECONDARY = T["TEXT_SECONDARY"]
    BORDER_COLOR   = T["BORDER_COLOR"]
    STATUS_BG      = T["STATUS_BG"]
    CONTROL_BG     = T["CONTROL_BG"]

    # ── Root ──
    root.configure(bg=BG)

    # ── Header ──
    header_frame.config(bg=HEADER_BG)
    title_frame.config(bg=HEADER_BG)
    logo_lbl.config(bg=HEADER_BG)
    title_lbl.config(bg=HEADER_BG, fg=HEADER_FG)
    mode_lbl.config(bg=HEADER_BG)
    location_lbl.config(bg=HEADER_BG)
    demo_meta_lbl.config(bg=HEADER_BG)

    # ── Cards ──
    cards_frame.config(bg=BG)
    for card_frame in cards_frame.winfo_children():
        card_frame.config(bg=CARD_BG, highlightbackground=BORDER_COLOR)
        for child in card_frame.winfo_children():
            child.config(bg=CARD_BG)
            # Update secondary text colors (labels and units)
            try:
                current_fg = child.cget("fg")
                # If it was a secondary color, update it
                if current_fg in (THEMES["light"]["TEXT_SECONDARY"],
                                  THEMES["dark"]["TEXT_SECONDARY"]):
                    child.config(fg=TEXT_SECONDARY)
            except Exception:
                pass

    # ── Graph ──
    graph_frame.config(bg=CARD_BG, highlightbackground=BORDER_COLOR)
    canvas_widget.config(bg=CARD_BG)
    fig.patch.set_facecolor(CARD_BG)
    ax_left.set_facecolor(CARD_BG)
    apply_graph_readability()

    set_connection_status(conn_status_lbl.cget("text"), connection_status_level)
    update_demo_mode_display()
    canvas.draw_idle()

    # ── Status panel ──
    status_frame.config(bg=STATUS_BG, highlightbackground=BORDER_COLOR)
    for wrapper in status_frame.winfo_children():
        wrapper.config(bg=STATUS_BG)
        for child in wrapper.winfo_children():
            child.config(bg=STATUS_BG)
            try:
                current_fg = child.cget("fg")
                if current_fg in (THEMES["light"]["TEXT_SECONDARY"],
                                  THEMES["dark"]["TEXT_SECONDARY"]):
                    child.config(fg=TEXT_SECONDARY)
            except Exception:
                pass

    # ── Controls ──
    controls_frame.config(bg=CONTROL_BG)
    inner_controls.config(bg=CONTROL_BG)
    com_label.config(bg=CONTROL_BG, fg=TEXT_PRIMARY)
    loc_label.config(bg=CONTROL_BG, fg=TEXT_PRIMARY)
    grp_conn.config(bg=CONTROL_BG, highlightbackground=BORDER_COLOR)
    grp_demo.config(bg=CONTROL_BG, highlightbackground=BORDER_COLOR)
    grp_actions.config(bg=CONTROL_BG, highlightbackground=BORDER_COLOR)
    update_autocomplete_theme()
    apply_marquee_style()

    # Keep switch-style toggles in sync with the current theme and states.
    set_demo_button_state(demo_var.get())
    set_voice_button_state(voice_var.get())
    set_theme_button_state()


def toggle_theme():
    """Switch between dark and light mode."""
    new_theme = "dark" if current_theme == "light" else "light"
    apply_theme(new_theme)


# ═══════════════════════════════════════════════════════════════════════════════
#  CSV SAVING
# ═══════════════════════════════════════════════════════════════════════════════
def csv_saved_flag_update(saved):
    """Update the csv_saved flag."""
    global csv_saved
    csv_saved = saved


def save_csv(filepath=None):
    """
    Save all logged data to a CSV file.
    If filepath is None, show Save As dialog.
    Returns True if saved successfully, False otherwise.
    """
    if not csv_log:
        messagebox.showinfo("No Data", "No data has been recorded yet.")
        return False

    if filepath is None:
        # Generate default filename with timestamp
        default_name = f"cattle_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath = filedialog.asksaveasfilename(
            title="Save CSV Data",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
            initialfile=default_name,
            initialdir=str(get_default_export_directory())
        )

    if not filepath:
        return False  # user cancelled

    try:
        save_path = Path(filepath).expanduser()
        save_path.parent.mkdir(parents=True, exist_ok=True)
        filepath = save_path
        fieldnames = [
            "Reading", "Timestamp", "Temp_C", "Humidity_%",
            "CO2_ppm", "THI", "Comfort", "Alert", "Recommendation",
            "ML_Predicted_Status"
        ]
        with save_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(csv_log)

        csv_saved_flag_update(True)
        messagebox.showinfo(
            "CSV Saved",
            f"Data saved successfully!\n\n"
            f"📁 {filepath}\n"
            f"📊 {len(csv_log)} readings recorded."
        )
        return True

    except Exception as e:
        messagebox.showerror("Save Error", f"Could not save file:\n{e}")
        return False


def save_csv_button_click():
    """Called when user clicks the Save CSV button."""
    save_csv()


# ═══════════════════════════════════════════════════════════════════════════════
#  EXIT POPUP
# ═══════════════════════════════════════════════════════════════════════════════
def on_exit():
    """
    Exit handler with data-loss prevention.
    Shows 3-button popup if data hasn't been saved.
    """
    # If no data or already saved, exit immediately
    if not csv_log or csv_saved:
        _do_exit()
        return

    # Build a custom 3-button exit dialog
    popup = tk.Toplevel(root)
    popup.title("Save Before Closing?")
    popup.configure(bg=BG)
    popup.resizable(False, False)
    popup.grab_set()  # make modal

    # Centre on parent
    popup.update_idletasks()
    pw, ph = 420, 180
    px = root.winfo_x() + (root.winfo_width() - pw) // 2
    py = root.winfo_y() + (root.winfo_height() - ph) // 2
    popup.geometry(f"{pw}x{ph}+{px}+{py}")

    # Message
    msg = tk.Label(
        popup,
        text=(
            "⚠️ Did you save the CSV data before closing?\n\n"
            f"📊 {len(csv_log)} readings will be lost if not saved."
        ),
        font=("Segoe UI", 11), bg=BG, fg=TEXT_PRIMARY,
        justify="center", wraplength=380
    )
    msg.pack(pady=(20, 15))

    # Button frame
    btn_frame = tk.Frame(popup, bg=BG)
    btn_frame.pack(pady=(0, 15))

    def save_and_exit():
        popup.destroy()
        if save_csv():
            _do_exit()

    def exit_no_save():
        popup.destroy()
        _do_exit()

    def cancel_exit():
        popup.destroy()

    tk.Button(
        btn_frame, text="💾 Save and Exit", font=FONT_BUTTON,
        bg=GREEN, fg="#FFF", bd=0, relief="flat",
        width=14, pady=5, cursor="hand2",
        command=save_and_exit
    ).grid(row=0, column=0, padx=6)

    tk.Button(
        btn_frame, text="❌ Exit Without Saving", font=FONT_BUTTON,
        bg=RED, fg="#FFF", bd=0, relief="flat",
        width=18, pady=5, cursor="hand2",
        command=exit_no_save
    ).grid(row=0, column=1, padx=6)

    tk.Button(
        btn_frame, text="Cancel", font=FONT_BUTTON,
        bg="#95A5A6", fg="#FFF", bd=0, relief="flat",
        width=8, pady=5, cursor="hand2",
        command=cancel_exit
    ).grid(row=0, column=2, padx=6)


def _do_exit():
    """Actually close the application."""
    global marquee_after_id
    if marquee_after_id is not None:
        try:
            root.after_cancel(marquee_after_id)
        except Exception:
            pass
        marquee_after_id = None
    stop_demo(announce=False)
    voice_mgr.disable_voice()
    serial_mgr.cleanup()
    keep_awake_mgr.disable()
    plt.close(fig)
    root.destroy()


# ─── Wire up buttons ─────────────────────────────────────────────────────────
loc_entry.bind("<KeyRelease>", schedule_location_autocomplete)
loc_entry.bind("<Down>", move_focus_to_suggestions)
loc_entry.bind("<Return>", handle_location_entry_return)
loc_entry.bind("<FocusOut>", lambda _event: root.after(120, hide_location_suggestions))
suggestions_listbox.bind("<ButtonRelease-1>", apply_location_suggestion)
suggestions_listbox.bind("<Return>", apply_location_suggestion)
suggestions_listbox.bind("<FocusOut>", lambda _event: root.after(120, hide_location_suggestions))

refresh_btn.config(command=refresh_ports)
connect_btn.config(command=toggle_connect)
demo_btn.set_command(toggle_demo)
voice_btn.set_command(toggle_voice)
fetch_btn.config(command=fetch_weather_async)
save_btn.config(command=save_csv_button_click)
theme_btn.set_command(toggle_theme)
exit_btn.config(command=on_exit)

# Handle window close (X button)
root.protocol("WM_DELETE_WINDOW", on_exit)

# Initial port scan
refresh_ports()
set_demo_button_state(demo_var.get())
set_voice_button_state(voice_var.get())
set_theme_button_state()
update_autocomplete_theme()
update_demo_mode_display()
show_standby_status()
reset_empty_graph_view()
start_marquee()
root.after(1200, lambda: fetch_weather_async(show_errors=False))


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN APP START
# ═══════════════════════════════════════════════════════════════════════════════
root.after(700, speak_startup_greeting)
root.mainloop()
