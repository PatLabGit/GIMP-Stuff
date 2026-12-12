# Audio-SWARM for GIMP
# Copyright (C) 2026 Patrice Laborda (PixLab)
#
# This is free software: you can redistribute it and/or modify it under the
# terms of the GNU Affero General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
#
# It is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for
# more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

"""Audio-SWARM engine: one audio file -> a sinusoidal wave as a vector path.

Standard library only (plus an ffmpeg executable to read the audio), so it runs
inside GIMP's bundled Python. It knows nothing about GIMP: the plug-in asks for
a ``Wave`` sized to the selection box and turns it into a GIMP path.

Pipeline: audio -> loudness profile -> phase warp (compression) -> base wave
(shape, roundness) -> envelope -> points in a width x height box -> smooth
cubic Bezier anchors.
"""
from __future__ import annotations

import array
import math
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache

SHAPES = ("sine", "triangle", "sawtooth", "square")
ENVELOPES = ("audio", "soft", "sharp", "bell", "edges", "fade_in", "fade_out", "flat")
MODES = ("linear", "circular")

MAX_CYCLES = 1000
MAX_POINTS = 12000          # anchors per path; keeps GIMP responsive
POINTS_PER_CYCLE = 32
MIN_POINTS = 200
MAX_HARMONICS = 24
LEVEL_COUNT = 512           # loudness samples taken from the audio
DECODE_RATE = 4000          # Hz used to measure loudness (plenty for a profile)
LINEAR_MARGIN = 0.98        # keeps the stroke inside the box vertically

_TWO_PI = 2.0 * math.pi


class EngineError(Exception):
    """Base class for errors worth showing to the user."""


class FFmpegNotFoundError(EngineError):
    """No ffmpeg executable could be located."""


class AudioDecodeError(EngineError):
    """The audio file could not be read."""


@dataclass(frozen=True)
class Params:
    """Settings of one wave."""
    mode: str = "linear"
    cycles: int = 24                 # full oscillations along the wave, or around the ring
    amplitude: float = 0.6           # 0.01-1.0, fraction of the available height / ring width
    compression: float = 0.0         # -1.0 (squeezed to the ends) .. 1.0 (squeezed to the centre)
    shape: str = "sine"
    roundness: float = 0.5           # 0.0 sharp peaks .. 1.0 fully rounded peaks
    envelope: str = "audio"
    inner_radius: float = 0.35       # circular only, fraction of the half-box
    outer_radius: float = 0.85       # circular only
    rotation: float = 0.0            # circular only, degrees

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError("mode must be one of: " + ", ".join(MODES) + ".")
        if not 1 <= self.cycles <= MAX_CYCLES:
            raise ValueError(f"cycles must be between 1 and {MAX_CYCLES}.")
        if not 0.01 <= self.amplitude <= 1.0:
            raise ValueError("amplitude must be between 0.01 and 1.0.")
        if not -1.0 <= self.compression <= 1.0:
            raise ValueError("compression must be between -1.0 and 1.0.")
        if self.shape not in SHAPES:
            raise ValueError("shape must be one of: " + ", ".join(SHAPES) + ".")
        if not 0.0 <= self.roundness <= 1.0:
            raise ValueError("roundness must be between 0.0 and 1.0.")
        if self.envelope not in ENVELOPES:
            raise ValueError("envelope must be one of: " + ", ".join(ENVELOPES) + ".")
        if not 0.05 <= self.inner_radius < self.outer_radius <= 0.98:
            raise ValueError("radii must satisfy 0.05 <= inner_radius < outer_radius <= 0.98.")
        if self.outer_radius - self.inner_radius < 0.02:
            raise ValueError("outer_radius must exceed inner_radius by at least 0.02.")


# ---------------------------------------------------------------------------
# Audio -> loudness profile
# ---------------------------------------------------------------------------
def find_ffmpeg(explicit: str | None = None) -> str:
    """Locate ffmpeg: explicit path, AUDIO_SWARM_FFMPEG, ./bin next to this file, then PATH."""
    here = os.path.dirname(os.path.abspath(__file__))
    exe = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"
    candidates = [explicit, os.environ.get("AUDIO_SWARM_FFMPEG"),
                  os.path.join(here, "bin", exe), shutil.which("ffmpeg")]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    raise FFmpegNotFoundError(
        "ffmpeg was not found. Install it (Linux Mint: sudo apt install ffmpeg) "
        "or put the ffmpeg executable in the plug-in's 'bin' folder."
    )


def _host_environment() -> dict:
    """Environment for running the system ffmpeg from inside GIMP.

    AppImage and Flatpak builds of GIMP point the library path at their own bundled
    libraries, which can break a host program such as ffmpeg, so those are dropped.
    """
    env = dict(os.environ)
    for name in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH", "GI_TYPELIB_PATH"):
        env.pop(name, None)
    return env


def levels_from_audio(path: str, count: int = LEVEL_COUNT, ffmpeg: str | None = None) -> list[float]:
    """Loudness profile (0.05..1) of an audio file, ``count`` values from start to end."""
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        raise AudioDecodeError(f"Audio file not found: {path}")
    command = [find_ffmpeg(ffmpeg), "-v", "error", "-nostdin", "-i", path, "-vn",
               "-ac", "1", "-ar", str(DECODE_RATE), "-f", "s16le", "-"]
    extra = {"env": _host_environment()}
    if sys.platform.startswith("win"):
        extra["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    try:
        result = subprocess.run(command, capture_output=True, check=False, **extra)
    except OSError as error:
        raise AudioDecodeError(f"Could not run ffmpeg: {error}") from error
    if result.returncode != 0 or not result.stdout:
        message = result.stderr.decode("utf-8", "replace").strip().splitlines()
        raise AudioDecodeError("Could not read audio: " + (message[-1] if message else "no audio stream found"))
    samples = array.array("h")
    samples.frombytes(result.stdout[: len(result.stdout) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    return levels_from_samples(samples, count)


def levels_from_samples(samples, count: int = LEVEL_COUNT) -> list[float]:
    """Peak of each of ``count`` equal chunks, scaled to the loudest chunk."""
    total = len(samples)
    if total == 0:
        return [1.0]
    count = min(count, total)
    levels = []
    for index in range(count):
        chunk = samples[index * total // count:(index + 1) * total // count]
        levels.append(float(max(max(chunk), -min(chunk))) if len(chunk) else 0.0)
    peak = max(levels)
    return normalize_levels([value / peak for value in levels] if peak > 0 else levels)


def normalize_levels(levels) -> list[float]:
    """Clamp to 0.05..1 after a light 5-point smoothing."""
    values = [min(1.0, max(0.0, float(v))) for v in levels]
    if len(values) >= 5:
        values = _smooth(values, 5)
    return [min(1.0, max(0.05, v)) for v in values]


# ---------------------------------------------------------------------------
# Signal
# ---------------------------------------------------------------------------
def _smooth(values: list[float], window: int) -> list[float]:
    """Moving average with edge padding (odd window)."""
    window |= 1
    if window == 1 or len(values) < 3:
        return values
    window = min(window, (len(values) // 2) * 2 - 1) or 1
    half = window // 2
    padded = [values[0]] * half + values + [values[-1]] * half
    total = sum(padded[:window])
    result = [total / window]
    for index in range(window, len(padded)):
        total += padded[index] - padded[index - window]
        result.append(total / window)
    return result


def _interp(values: list[float], t: float) -> float:
    if len(values) < 2:
        return values[0]
    position = min(max(t, 0.0), 1.0) * (len(values) - 1)
    index = min(int(position), len(values) - 2)
    fraction = position - index
    return values[index] * (1.0 - fraction) + values[index + 1] * fraction


def warp_phase(t: float, compression: float) -> float:
    """Remap 0..1 so cycles bunch toward the centre (+) or the ends (-)."""
    if compression == 0.0:
        return t
    s = 2.0 * t - 1.0
    return 0.5 + 0.5 * math.copysign(abs(s) ** (2.0 ** (-2.0 * compression)), s)


def _harmonics(roundness: float) -> int:
    return 1 + int(round((1.0 - roundness) * (MAX_HARMONICS - 1)))


def _fourier(theta: float, shape: str, harmonics: int) -> float:
    total = 0.0
    if shape == "sawtooth":
        for n in range(1, harmonics + 1):
            total += ((-1) ** (n + 1)) * math.sin(n * theta) / n
    elif shape == "square":
        for n in range(1, 2 * harmonics, 2):
            total += math.sin(n * theta) / n
    else:  # triangle
        for k in range(harmonics):
            n = 2 * k + 1
            total += ((-1) ** k) * math.sin(n * theta) / (n * n)
    return total


@lru_cache(maxsize=None)
def _fourier_peak(shape: str, harmonics: int) -> float:
    steps = 4096
    peak = max(abs(_fourier(_TWO_PI * i / steps, shape, harmonics)) for i in range(steps))
    return peak or 1.0


def base_wave(theta: float, shape: str, roundness: float) -> float:
    """A -1..1 wave at phase ``theta`` (radians). Roundness 1 on 'sine' is a pure sine."""
    if shape == "sine":
        triangle = (2.0 / math.pi) * math.asin(math.sin(theta))
        return roundness * math.sin(theta) + (1.0 - roundness) * triangle
    harmonics = _harmonics(roundness)
    return max(-1.0, min(1.0, _fourier(theta, shape, harmonics) / _fourier_peak(shape, harmonics)))


def envelope_function(envelope: str, levels):
    """Return ``f(t) -> 0..1``. Everything except 'flat' is driven by the audio levels."""
    if envelope == "flat":
        return lambda t: 1.0
    base = [float(v) for v in levels] if levels is not None and len(levels) >= 2 else [1.0]
    if envelope == "soft":
        base = [min(1.0, max(0.05, v ** 0.6)) for v in _smooth(base, max(5, len(base) // 12))]
    elif envelope == "sharp":
        low, high = min(base), max(base)
        span = high - low
        base = [min(1.0, max(0.03, ((v - low) / span if span > 1e-6 else v) ** 2.0)) for v in base]
    if envelope == "bell":
        return lambda t: _interp(base, t) * math.sin(math.pi * t) ** 1.5
    if envelope == "edges":
        return lambda t: _interp(base, t) * abs(2.0 * t - 1.0)
    if envelope == "fade_in":
        return lambda t: _interp(base, t) * t
    if envelope == "fade_out":
        return lambda t: _interp(base, t) * (1.0 - t)
    return lambda t: _interp(base, t)


def point_count(params: Params) -> int:
    """Enough points for smooth cycles; compression bunches cycles, so it asks for more."""
    density = 1.0 + 6.0 * abs(params.compression)
    return int(min(MAX_POINTS, max(MIN_POINTS, params.cycles * POINTS_PER_CYCLE * density)))


def compute_signal(params: Params, levels=None) -> tuple[list[float], list[float]]:
    """Return ``(t, signal)``: positions 0..1 and the enveloped wave (-amplitude..amplitude)."""
    count = point_count(params)
    envelope = envelope_function(params.envelope, levels)
    t_values, signal = [], []
    for index in range(count):
        t = index / (count - 1)
        theta = _TWO_PI * params.cycles * warp_phase(t, params.compression)
        t_values.append(t)
        signal.append(params.amplitude * envelope(t) * base_wave(theta, params.shape, params.roundness))
    return t_values, signal


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Wave:
    """A smooth path inside a ``width`` x ``height`` box (pixels, origin top-left)."""
    points: tuple          # ((x, y), ...)
    closed: bool
    width: float
    height: float

    def anchors(self):
        """Cubic Bezier anchors ``(handle_in, point, handle_out)`` through the points (Catmull-Rom)."""
        points, count = self.points, len(self.points)
        anchors = []
        for index, (x, y) in enumerate(points):
            if self.closed:
                previous, following = points[index - 1], points[(index + 1) % count]
                scale = 6.0
            else:
                previous = points[index - 1] if index > 0 else (x, y)
                following = points[index + 1] if index < count - 1 else (x, y)
                scale = 6.0 if 0 < index < count - 1 else 3.0
            dx, dy = (following[0] - previous[0]) / scale, (following[1] - previous[1]) / scale
            anchors.append(((x - dx, y - dy), (x, y), (x + dx, y + dy)))
        return anchors

    def control_points(self, offset_x: float = 0.0, offset_y: float = 0.0) -> list[float]:
        """Flat list ``[in_x, in_y, x, y, out_x, out_y, ...]`` as GIMP's Bezier strokes expect,
        moved by the given offset (the selection's top-left corner in image coordinates)."""
        flat = []
        for handle_in, point, handle_out in self.anchors():
            for x, y in (handle_in, point, handle_out):
                flat.extend((x + offset_x, y + offset_y))
        return flat

    def svg_path(self) -> str:
        """The same path as SVG path data, for previews and tests."""
        anchors = self.anchors()
        parts = [f"M {anchors[0][1][0]:.2f} {anchors[0][1][1]:.2f}"]
        pairs = list(zip(anchors, anchors[1:]))
        if self.closed:
            pairs.append((anchors[-1], anchors[0]))
        for current, following in pairs:
            parts.append("C {:.2f} {:.2f} {:.2f} {:.2f} {:.2f} {:.2f}".format(
                *current[2], *following[0], *following[1]))
        if self.closed:
            parts.append("Z")
        return " ".join(parts)


def build_wave(params: Params, levels, width: float, height: float) -> Wave:
    """Place the wave inside a ``width`` x ``height`` box (the selection's bounding box)."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive.")
    t_values, signal = compute_signal(params, levels)
    points = []
    if params.mode == "circular":
        middle = (params.inner_radius + params.outer_radius) / 2.0
        half_width = (params.outer_radius - params.inner_radius) / 2.0
        rotation = math.radians(params.rotation) - math.pi / 2.0
        for t, value in zip(t_values, signal):
            radius = min(0.99, max(0.02, middle + half_width * value))
            angle = _TWO_PI * t + rotation
            points.append((width / 2.0 + radius * math.cos(angle) * width / 2.0,
                           height / 2.0 + radius * math.sin(angle) * height / 2.0))
        points.pop()  # the last point repeats the first; the path is closed instead
        return Wave(tuple(points), True, width, height)
    for t, value in zip(t_values, signal):
        points.append((t * width, height / 2.0 - value * LINEAR_MARGIN * height / 2.0))
    return Wave(tuple(points), False, width, height)
