from __future__ import annotations

import argparse
import sys
from pathlib import Path

from voice.tts import TinyAvaTTS, VOICES, write_wav


def play_wav_windows(wav_path: Path) -> None:
    if sys.platform != "win32":
        print(f"Auto-play is only implemented for Windows; saved to {wav_path}")
        return
    import winsound

    winsound.PlaySound(str(wav_path), winsound.SND_FILENAME)


def main() -> None:
    parser = argparse.ArgumentParser(description="Novin Academy offline bilingual TTS (tiny-ava v2)")
    parser.add_argument("--text", required=True, help="Persian/English text to speak")
    parser.add_argument("--voice", default="mana", choices=VOICES, help="Speaker voice")
    parser.add_argument("--speed", type=float, default=1.0, help="Speech speed")
    parser.add_argument("--out", default="tutor_voice.wav", help="Output WAV path")
    parser.add_argument("--play", action="store_true", help="Play WAV after generation (Windows)")
    args = parser.parse_args()

    engine = TinyAvaTTS()
    res = engine.synthesize(args.text, voice=args.voice, speed=args.speed)
    out_path = write_wav(args.out, res.audio, res.sample_rate)
    speedup = (res.audio_sec / res.elapsed_sec) if res.elapsed_sec > 0 else 0.0
    print(
        f"Saved {out_path} | voice={res.voice} | audio={res.audio_sec:.2f}s | "
        f"gen={res.elapsed_sec:.2f}s ({speedup:.1f}x RT)"
    )
    if args.play:
        play_wav_windows(out_path)


if __name__ == "__main__":
    main()
