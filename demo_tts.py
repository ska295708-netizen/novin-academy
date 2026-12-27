"""Quick PoC: synthesize a bilingual Persian + English tutor message with tiny-ava v2."""
from pathlib import Path

from voice.tts import TinyAvaTTS, write_wav


def main() -> None:
    text = (
        "سلام! به نوین آکادمی خوش آمدی. "
        "امروز قرار است مفهوم loop را در Python با یک مثال کوتاه یاد بگیریم. "
        "آماده‌ای قدم اول را خودت امتحان کنی؟"
    )
    out_file = Path(__file__).resolve().parent / "out" / "mentor_demo_mana.wav"
    engine = TinyAvaTTS()
    res = engine.synthesize(text, voice="mana", speed=1.0)
    write_wav(out_file, res.audio, res.sample_rate)
    speedup = (res.audio_sec / res.elapsed_sec) if res.elapsed_sec > 0 else 0.0
    print(f"Generated: {out_file}")
    print(f"Voice: {res.voice} | Sentences: {res.sentences}")
    print(f"Audio duration: {res.audio_sec:.2f}s | Generation time: {res.elapsed_sec:.2f}s ({speedup:.1f}x real-time)")


if __name__ == "__main__":
    main()
