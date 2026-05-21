"""Audio loading and validation."""

import sys
import numpy as np
import soundfile as sf


def load_audio(path: str) -> tuple[np.ndarray, int]:
    """Load an audio file at its native sample rate.

    Returns a mono float64 array and the sample rate.
    Stereo inputs are summed to mono with a warning.
    """
    try:
        signal, sr = sf.read(path, dtype="float64", always_2d=False)
    except Exception as exc:
        sys.exit(f"Error reading '{path}': {exc}")

    if signal.ndim == 2:
        channels = signal.shape[1]
        print(
            f"[waver] Warning: input has {channels} channels — summing to mono.",
            file=sys.stderr,
        )
        signal = signal.mean(axis=1)

    if signal.size == 0:
        sys.exit("Error: audio file is empty.")

    duration_s = len(signal) / sr
    print(
        f"[waver] Loaded '{path}' — {sr} Hz, {duration_s:.2f}s, "
        f"{len(signal)} samples",
        file=sys.stderr,
    )
    return signal, sr
