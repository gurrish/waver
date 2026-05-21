"""DSP pipeline for simulating a double-tracked guitar take."""

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import sosfilt
import librosa


@dataclass
class DoubleTrackParams:
    """Parameters controlling the simulation."""

    delay_ms: float = 22.0          # base timing offset between takes
    drift_depth_ms: float = 1.8     # RMS depth of random timing drift
    pitch_cents: float = 8.0        # detune of B track (positive = slightly sharp)
    level_offset_db: float = -1.5   # B track is slightly quieter than A
    eq_tilt: bool = True            # subtle high-shelf cut on B track
    eq_gain_db: float = -2.5        # dB cut for high shelf on B track
    eq_freq_hz: float = 4000.0      # shelf frequency
    swap_lr: bool = False           # swap which take goes to L vs R
    seed: int = 42                  # reproducible random drift


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------

def _high_shelf_sos(gain_db: float, freq_hz: float, sr: int) -> np.ndarray:
    """Design a high-shelf biquad using the Audio EQ Cookbook formulas."""
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * freq_hz / sr
    cos_w0 = np.cos(w0)
    sin_w0 = np.sin(w0)
    # shelf slope S=1 gives maximally steep shelf without resonance
    alpha = sin_w0 / 2.0 * np.sqrt((A + 1.0 / A) * (1.0 / 1.0 - 1.0) + 2.0)

    b0 =       A * ((A + 1) - (A - 1) * cos_w0 + 2 * np.sqrt(A) * alpha)
    b1 =   2 * A * ((A - 1) - (A + 1) * cos_w0)
    b2 =       A * ((A + 1) - (A - 1) * cos_w0 - 2 * np.sqrt(A) * alpha)
    a0 =            (A + 1) + (A - 1) * cos_w0 + 2 * np.sqrt(A) * alpha
    a1 =      -2 * ((A - 1) + (A + 1) * cos_w0)
    a2 =            (A + 1) + (A - 1) * cos_w0 - 2 * np.sqrt(A) * alpha

    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def apply_variable_delay(
    signal: np.ndarray,
    sr: int,
    base_ms: float,
    drift_depth_ms: float,
    seed: int = 42,
) -> np.ndarray:
    """Apply a base delay plus a slow random-walk timing drift.

    Uses vectorised linear interpolation — no Python loops.
    The drift uses smoothed Gaussian noise (not a periodic LFO) to avoid
    the chorus/flanger artefact of regular modulation.
    """
    N = len(signal)
    base_samples = base_ms * sr / 1000.0
    drift_rms_samples = drift_depth_ms * sr / 1000.0

    # Smoothed random walk: sigma of 500 ms gives very slow, organic drift
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(N)
    smoothed = gaussian_filter1d(noise, sigma=sr * 0.5)
    std = smoothed.std()
    if std > 1e-8:
        smoothed = smoothed / std * drift_rms_samples
    # Total delay curve in fractional samples
    delay_curve = base_samples + smoothed

    # Read positions: output[i] comes from signal[i - delay_curve[i]]
    positions = np.arange(N, dtype=np.float64) - delay_curve

    idx = np.floor(positions).astype(np.int64)
    frac = positions - idx

    valid = idx >= 0
    idx_safe = np.clip(idx, 0, N - 1)
    idx_next = np.clip(idx + 1, 0, N - 1)

    interpolated = signal[idx_safe] * (1.0 - frac) + signal[idx_next] * frac
    return np.where(valid, interpolated, 0.0)


# ---------------------------------------------------------------------------
# Main simulation
# ---------------------------------------------------------------------------

def simulate_double_track(
    signal: np.ndarray,
    sr: int,
    params: DoubleTrackParams,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (track_a, track_b) as float64 mono arrays ready for stereo assembly.

    track_a is the dry original, track_b is the simulated second take.
    """
    import sys

    # --- Track B: pitch shift ---
    n_steps = params.pitch_cents / 100.0
    print(
        f"[waver] Pitch-shifting B track by {params.pitch_cents:+.1f} cents …",
        file=sys.stderr,
    )
    track_b = librosa.effects.pitch_shift(
        signal.astype(np.float32), sr=sr, n_steps=n_steps
    ).astype(np.float64)

    # --- Track B: variable delay ---
    print(
        f"[waver] Applying variable delay "
        f"(base={params.delay_ms}ms, drift±{params.drift_depth_ms}ms) …",
        file=sys.stderr,
    )
    track_b = apply_variable_delay(
        track_b, sr,
        base_ms=params.delay_ms,
        drift_depth_ms=params.drift_depth_ms,
        seed=params.seed,
    )

    # --- Track B: level mismatch ---
    track_b = track_b * (10.0 ** (params.level_offset_db / 20.0))

    # --- Track B: EQ tilt ---
    if params.eq_tilt:
        sos = _high_shelf_sos(params.eq_gain_db, params.eq_freq_hz, sr)
        track_b = sosfilt(sos, track_b)

    track_a = signal.copy()

    if params.swap_lr:
        return track_b, track_a
    return track_a, track_b
