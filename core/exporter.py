"""Stereo assembly, normalisation, and export."""

import sys
import numpy as np
import soundfile as sf


def assemble_stereo(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    """Stack two mono arrays into a (N, 2) stereo array.

    Both arrays must have the same length; the shorter one is zero-padded.
    """
    length = max(len(left), len(right))
    stereo = np.zeros((length, 2), dtype=np.float64)
    stereo[: len(left), 0] = left
    stereo[: len(right), 1] = right
    return stereo


def normalize_stereo(stereo: np.ndarray, headroom_db: float = -0.3) -> np.ndarray:
    """Peak-normalise the stereo pair using a single shared gain factor.

    A shared gain preserves the relative level relationship between channels.
    """
    peak = np.abs(stereo).max()
    if peak < 1e-8:
        print("[waver] Warning: signal is near-silent, skipping normalisation.", file=sys.stderr)
        return stereo
    target = 10.0 ** (headroom_db / 20.0)
    return stereo * (target / peak)


def export_audio(
    stereo: np.ndarray,
    sr: int,
    path: str,
    subtype: str = "PCM_24",
) -> None:
    """Write a (N, 2) float64 array to a WAV file."""
    # Guard against clipping before integer conversion
    if np.abs(stereo).max() > 1.0:
        print("[waver] Warning: clipping detected — applying hard limit.", file=sys.stderr)
        stereo = np.clip(stereo, -1.0, 1.0)

    try:
        sf.write(path, stereo, sr, subtype=subtype)
    except Exception as exc:
        sys.exit(f"Error writing '{path}': {exc}")

    duration_s = stereo.shape[0] / sr
    print(
        f"[waver] Written '{path}' — stereo {sr} Hz, {duration_s:.2f}s, {subtype}",
        file=sys.stderr,
    )
