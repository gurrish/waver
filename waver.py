#!/usr/bin/env python3
"""waver — simulate a double-tracked electric guitar for stereo L+R panning.

Usage:
    python waver.py input.wav output.wav [options]

The original take is placed on the left channel; a processed simulation of a
second take is placed on the right channel.  Together they recreate the wide,
full sound of a properly double-tracked guitar without the extra studio time.
"""

import argparse
import sys

from core.loader import load_audio
from core.processor import DoubleTrackParams, simulate_double_track
from core.exporter import assemble_stereo, normalize_stereo, export_audio


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="waver",
        description=(
            "Simulate a double-tracked electric guitar: "
            "original → left, processed simulation → right."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("input", help="Input audio file (WAV, FLAC, AIFF, …)")
    p.add_argument("output", help="Output stereo WAV file")

    g = p.add_argument_group("Double-tracking parameters")
    g.add_argument(
        "--delay-ms",
        type=float,
        default=22.0,
        metavar="MS",
        help="Base timing offset of the simulated take (ms)",
    )
    g.add_argument(
        "--drift-ms",
        type=float,
        default=1.8,
        metavar="MS",
        help="RMS depth of slow random timing drift (ms)",
    )
    g.add_argument(
        "--pitch-cents",
        type=float,
        default=8.0,
        metavar="CENTS",
        help="Pitch offset of the simulated take in cents (positive = slightly sharp)",
    )
    g.add_argument(
        "--level-db",
        type=float,
        default=-1.5,
        metavar="DB",
        help="Level offset of the simulated take relative to the original (dB)",
    )
    g.add_argument(
        "--no-eq",
        action="store_true",
        default=False,
        help="Disable the subtle high-shelf EQ tilt on the simulated take",
    )
    g.add_argument(
        "--eq-gain-db",
        type=float,
        default=-2.5,
        metavar="DB",
        help="High-shelf gain on the simulated take (dB, negative = cut)",
    )
    g.add_argument(
        "--eq-freq-hz",
        type=float,
        default=4000.0,
        metavar="HZ",
        help="High-shelf frequency (Hz)",
    )
    g.add_argument(
        "--swap",
        action="store_true",
        default=False,
        help="Swap L/R: place the simulated take on the left channel",
    )
    g.add_argument(
        "--seed",
        type=int,
        default=42,
        metavar="N",
        help="Random seed for the timing drift (change for a different 'feel')",
    )
    g.add_argument(
        "--headroom-db",
        type=float,
        default=-0.3,
        metavar="DB",
        help="Output peak level after normalisation (dB, 0 = full scale)",
    )
    g.add_argument(
        "--subtype",
        type=str,
        default="PCM_24",
        metavar="FMT",
        help="Output WAV bit-depth: PCM_16, PCM_24, PCM_32, FLOAT",
    )
    return p


def validate_args(args: argparse.Namespace) -> None:
    errors = []
    if args.delay_ms < 0:
        errors.append("--delay-ms must be >= 0")
    if args.drift_ms < 0:
        errors.append("--drift-ms must be >= 0")
    if not (-100 <= args.pitch_cents <= 100):
        errors.append("--pitch-cents must be between -100 and 100")
    if args.level_db > 6:
        errors.append("--level-db above +6 dB is probably not what you want")
    if args.subtype not in {"PCM_16", "PCM_24", "PCM_32", "FLOAT"}:
        errors.append(f"Unknown --subtype '{args.subtype}'; choose PCM_16/PCM_24/PCM_32/FLOAT")
    if errors:
        for e in errors:
            print(f"[waver] Error: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    validate_args(args)

    params = DoubleTrackParams(
        delay_ms=args.delay_ms,
        drift_depth_ms=args.drift_ms,
        pitch_cents=args.pitch_cents,
        level_offset_db=args.level_db,
        eq_tilt=not args.no_eq,
        eq_gain_db=args.eq_gain_db,
        eq_freq_hz=args.eq_freq_hz,
        swap_lr=args.swap,
        seed=args.seed,
    )

    signal, sr = load_audio(args.input)
    left, right = simulate_double_track(signal, sr, params)
    stereo = assemble_stereo(left, right)
    stereo = normalize_stereo(stereo, headroom_db=args.headroom_db)
    export_audio(stereo, sr, args.output, subtype=args.subtype)


if __name__ == "__main__":
    main()
