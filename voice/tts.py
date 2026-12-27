from __future__ import annotations

import os
import re
import time
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort

SAMPLE_RATE = 24000
PEAK = 0.99

SYMBOLS = [
    "<pad>", "<bos>", "<eos>", "<sp>", "<unk>",
    ",", ".", "?", "!", ";", ":", '"', "'", "(", ")", "—", "…",
    "p", "b", "t", "d", "k", "ɡ", "f", "v", "θ", "ð", "s", "z", "ʃ", "ʒ", "h",
    "m", "n", "ŋ", "l", "ɹ", "j", "w", "tʃ", "dʒ", "ɾ", "ʔ", "q", "x", "r",
    "ə", "ɐ", "ɚ", "ᵻ", "ɪ", "i", "iː", "ɛ", "æ", "ʌ", "ɑː", "ɔ", "ɔː", "ʊ", "uː", "ɜː",
    "eɪ", "aɪ", "ɔɪ", "oʊ", "aʊ", "iə", "oː",
    "ɑːɹ", "ɔːɹ", "oːɹ", "ɪɹ", "ɛɹ", "ʊɹ", "aɪɚ", "aɪə", "əl", "n̩",
    "a", "e", "o", "u", "ɑ",
]
BOS, EOS, SP, UNK = "<bos>", "<eos>", "<sp>", "<unk>"
PUNCTUATION = set([",", ".", "?", "!", ";", ":", '"', "'", "(", ")", "—", "…"])
SYMBOL_TO_ID = {s: i for i, s in enumerate(SYMBOLS)}
PHONE_SET = set(SYMBOLS[17:])
VOWELS = set(SYMBOLS[46:])

VOICES = ("parisa", "voa_man", "mana", "en_f2")

REPR1_TO_IPA = {
    "a": "a", "A": "ɑ", "e": "e", "o": "o", "i": "i", "u": "u",
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "g": "ɡ", "q": "q", "?": "ʔ",
    "f": "f", "v": "v", "s": "s", "z": "z", "S": "ʃ", "Z": "ʒ", ";": "ʒ", "x": "x", "h": "h",
    "C": "tʃ", "j": "dʒ", "m": "m", "n": "n", "l": "l", "r": "r", "y": "j",
}

CHAR_MAP = {
    "\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0629": "\u0647",
    "\u06c0": "\u0647", "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627",
    "\u0640": "", "\u200b": "", "\u200d": "", "\ufeff": "", "\u00a0": " ",
    "،": ",", "؟": "?", "؛": ";", "«": '"', "»": '"',
    "‘": "'", "’": "'", "“": '"', "”": '"', "–": "—", "―": "—",
}

EN_LETTERS = {
    "a": "ˈeɪ", "b": "b ˈiː", "c": "s ˈiː", "d": "d ˈiː", "e": "ˈiː", "f": "ˈɛ f",
    "g": "dʒ ˈiː", "h": "ˈeɪ tʃ", "i": "ˈaɪ", "j": "dʒ ˈeɪ", "k": "k ˈeɪ", "l": "ˈɛ l",
    "m": "ˈɛ m", "n": "ˈɛ n", "o": "ˈoʊ", "p": "p ˈiː", "q": "k j ˈuː", "r": "ˈɑːɹ",
    "s": "ˈɛ s", "t": "t ˈiː", "u": "j ˈuː", "v": "v ˈiː", "w": "d ˈʌ b əl j uː",
    "x": "ˈɛ k s", "y": "w ˈaɪ", "z": "z ˈiː",
}

FA_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
EN_CHAR_RE = re.compile(r"[A-Za-z]")
EN_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
WORD_OR_NUM_RE = re.compile(r"[\w\u0600-\u06FF]", re.UNICODE)


def default_assets_dir() -> Path:
    env = os.environ.get("TINY_AVA_ASSETS")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1] / "models" / "tiny-ava"


def normalize_text(text: str) -> str:
    s = unicodedata.normalize("NFC", text)
    s = "".join(CHAR_MAP.get(ch, ch) for ch in s)
    s = re.sub(r"[\u064b-\u064d\u0652-\u065f\u0670]", "", s)
    s = re.sub(r"\.{3,}", "…", s)
    s = re.sub(r"-{2,}|\s-\s", "—", s)
    s = re.sub(r"\u200c+", "\u200c", s)
    s = re.sub(r"\s+\u200c|\u200c\s+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def split_sentences(text: str) -> list[str]:
    cleaned = re.sub(r"[\s\ufeff]+", " ", text).strip()
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!؟?…])\s+", cleaned)
    # Handle optional closing quote/bracket directly after sentence punctuation
    merged: list[str] = []
    for part in parts:
        p = part.strip()
        if not p:
            continue
        if merged and re.match(r"^[\"')\]»]\s*", p) and len(p) == 1:
            merged[-1] += p
        else:
            merged.append(p)
    raw = [s for s in merged if WORD_OR_NUM_RE.search(s)]
    out: list[str] = []
    for s in raw:
        if len(s) <= 95:
            out.append(s)
            continue
        clauses = [
            c.strip()
            for c in re.split(r"(?<=[،,؛;:—])\s+", s)
            if c.strip() and WORD_OR_NUM_RE.search(c)
        ]
        out.extend(clauses if len(clauses) > 1 else [s])
    return out


def ensure_mark(text: str) -> str:
    s = text.strip()
    if not s:
        return s
    return s if s[-1] in ".!؟?…،,;؛:" else s + "."


def split_punct_chunks(text: str) -> list[tuple[bool, str]]:
    pieces: list[tuple[bool, str]] = []
    start = 0
    for i, ch in enumerate(text):
        if ch not in PUNCTUATION:
            continue
        prev = text[i - 1] if i > 0 else ""
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if ch == "'" and prev.isalnum() and nxt.isalnum():
            continue
        if ch in ".,:" and prev.isdigit() and nxt.isdigit():
            continue
        seg = text[start:i].strip()
        if seg:
            pieces.append((False, seg))
        pieces.append((True, ch))
        start = i + 1
    tail = text[start:].strip()
    if tail:
        pieces.append((False, tail))
    return pieces


def split_lang_spans(piece: str) -> list[tuple[str, str]]:
    has_fa = bool(FA_CHAR_RE.search(piece))
    has_en = bool(EN_CHAR_RE.search(piece))
    if has_fa and not has_en:
        return [("fa", piece)]
    if has_en and not has_fa:
        return [("en", piece)]
    if not has_fa and not has_en:
        return [("fa", piece)]
    spans: list[tuple[str, str]] = []
    cur: str | None = None
    buf: list[str] = []
    for tok in piece.split():
        if FA_CHAR_RE.search(tok):
            lang = "fa"
        elif EN_CHAR_RE.search(tok):
            lang = "en"
        else:
            lang = cur or "fa"
        if cur and lang != cur:
            spans.append((cur, " ".join(buf)))
            buf = []
        cur = lang
        buf.append(tok)
    if buf and cur:
        spans.append((cur, " ".join(buf)))
    return spans


def byt5_encode(text: str) -> np.ndarray:
    data = text.encode("utf-8")
    arr = np.empty(len(data) + 1, dtype=np.int64)
    for i, b in enumerate(data):
        arr[i] = b + 3
    arr[-1] = 1
    return arr


def byt5_decode(ids: list[int]) -> str:
    raw = bytes(i - 3 for i in ids if 3 <= i <= 258)
    return raw.decode("utf-8", errors="replace").strip()


def repr1_to_words(repr1: str) -> list[list[tuple[str, int]]]:
    words: list[list[tuple[str, int]]] = []
    for raw_w in repr1.strip().split():
        if not raw_w:
            continue
        m = re.match(r"^(.*?)-(ye|e)$", raw_w)
        if m and m.group(1):
            stem = m.group(1).replace("-", "")
            ez = m.group(2)
        else:
            stem = raw_w.replace("-", "")
            ez = ""
        if len(stem) >= 2 and stem[0] == "?" and stem[1] in "aAeoiu":
            stem = stem[1:]
        phones: list[list] = []
        i = 0
        while i < len(stem):
            if i + 1 < len(stem) and stem[i] == "z" and stem[i + 1] == "h":
                phones.append(["ʒ", 0])
                i += 2
                continue
            ipa = REPR1_TO_IPA.get(stem[i])
            if ipa:
                phones.append([ipa, 0])
            i += 1
        for idx in range(len(phones) - 1, -1, -1):
            if phones[idx][0] in VOWELS:
                phones[idx][1] = 1
                break
        if ez:
            for ch in ez:
                ipa = REPR1_TO_IPA.get(ch)
                if ipa:
                    phones.append([ipa, 2 if ipa in VOWELS else 0])
        if phones:
            words.append([(p, s) for p, s in phones])
    return words


def en_rule_fallback(word: str) -> str:
    mapping = {
        "a": "æ", "b": "b", "c": "k", "d": "d", "e": "ɛ", "f": "f", "g": "ɡ", "h": "h",
        "i": "ɪ", "j": "dʒ", "k": "k", "l": "l", "m": "m", "n": "n", "o": "ɑː", "p": "p",
        "q": "k", "r": "ɹ", "s": "s", "t": "t", "u": "ʌ", "v": "v", "w": "w", "x": "k s",
        "y": "j", "z": "z",
    }
    out: list[str] = []
    i = 0
    while i < len(word):
        r = word[i:]
        if r.startswith("tion"):
            out.extend(["ʃ", "ə", "n"])
            i += 4
        elif r.startswith("ch"):
            out.append("tʃ")
            i += 2
        elif r.startswith("sh"):
            out.append("ʃ")
            i += 2
        elif r.startswith("th"):
            out.append("θ")
            i += 2
        elif r.startswith("ph"):
            out.append("f")
            i += 2
        elif r.startswith("ng"):
            out.append("ŋ")
            i += 2
        elif r.startswith("ee") or r.startswith("ea"):
            out.append("iː")
            i += 2
        elif r.startswith("oo"):
            out.append("uː")
            i += 2
        elif r.startswith("ou") or r.startswith("ow"):
            out.append("aʊ")
            i += 2
        elif r.startswith("ai") or r.startswith("ay"):
            out.append("eɪ")
            i += 2
        elif r.startswith("ck"):
            out.append("k")
            i += 2
        else:
            m = mapping.get(word[i])
            if m:
                out.extend(m.split())
            i += 1
    return " ".join(out)


def limit_peak(wave_arr: np.ndarray) -> np.ndarray:
    peak = float(np.max(np.abs(wave_arr))) if wave_arr.size else 0.0
    if peak <= PEAK or peak == 0.0:
        return wave_arr.astype(np.float32, copy=False)
    return (wave_arr * (PEAK / peak)).astype(np.float32)


def write_wav(path: str | Path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Path:
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(audio, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(dest), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return dest


@dataclass
class SynthesisResult:
    audio: np.ndarray
    sample_rate: int
    audio_sec: float
    elapsed_sec: float
    rtf: float
    voice: str
    sentences: int
    phones: str


class TinyAvaTTS:
    def __init__(self, assets_dir: str | Path | None = None, intra_threads: int = 4) -> None:
        self.assets_dir = Path(assets_dir) if assets_dir else default_assets_dir()
        enc_path = self.assets_dir / "g2p" / "g2p_encoder.onnx"
        dec_path = self.assets_dir / "g2p" / "g2p_decoder.onnx"
        lex_path = self.assets_dir / "lexicon_en.tsv"
        tts_path = self.assets_dir / "tiny-ava-v2.onnx"

        for req in (enc_path, dec_path, lex_path, tts_path):
            if not req.exists():
                raise FileNotFoundError(f"Missing tiny-ava asset: {req}")

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = intra_threads
        providers = ["CPUExecutionProvider"]

        self.g2p_enc = ort.InferenceSession(str(enc_path), sess_options=opts, providers=providers)
        self.g2p_dec = ort.InferenceSession(str(dec_path), sess_options=opts, providers=providers)
        self.tts = ort.InferenceSession(str(tts_path), sess_options=opts, providers=providers)

        self.en_lex: dict[str, str] = {}
        with lex_path.open("r", encoding="utf-8") as f:
            for line in f:
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    self.en_lex[k] = v.strip()

    def run_fa_g2p(self, clause: str, max_len: int = 256) -> str:
        in_ids = byt5_encode(clause)[None, :]
        attn = np.ones_like(in_ids, dtype=np.int64)
        enc_hidden = self.g2p_enc.run(None, {"input_ids": in_ids, "attention_mask": attn})[0]
        dec_ids = [0]
        for _ in range(max_len):
            d_tensor = np.array([dec_ids], dtype=np.int64)
            logits = self.g2p_dec.run(
                None,
                {
                    "decoder_input_ids": d_tensor,
                    "encoder_hidden_states": enc_hidden,
                    "encoder_attention_mask": attn,
                },
            )[0]
            best_id = int(np.argmax(logits[0, -1, :]))
            if best_id == 1:
                break
            dec_ids.append(best_id)
        return byt5_decode(dec_ids[1:])

    def english_to_words(self, span: str) -> list[list[tuple[str, int]]]:
        spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", span)
        words: list[list[tuple[str, int]]] = []
        for m in EN_WORD_RE.finditer(spaced):
            w = m.group(0)
            low = w.lower()
            ipa_str = self.en_lex.get(low)
            if not ipa_str:
                if (2 <= len(w) <= 4 and w.isupper() and not re.search(r"[AEIOU]", w)) or w in {
                    "AI", "UI", "UX", "ID", "OS", "TV", "PC", "OK", "FT",
                }:
                    ipa_str = " ".join(EN_LETTERS.get(c, "") for c in low if c in EN_LETTERS)
                elif low.endswith("s") and low[:-1] in self.en_lex:
                    ipa_str = self.en_lex[low[:-1]] + " z"
                elif low.endswith("ing") and (low[:-3] in self.en_lex or low[:-3] + "e" in self.en_lex):
                    base = self.en_lex.get(low[:-3]) or self.en_lex[low[:-3] + "e"]
                    ipa_str = base + " ɪ ŋ"
                elif low.endswith("ed") and (low[:-2] in self.en_lex or low[:-2] + "e" in self.en_lex):
                    base = self.en_lex.get(low[:-2]) or self.en_lex[low[:-2] + "e"]
                    ipa_str = base + " d"
                else:
                    ipa_str = en_rule_fallback(low)
            units: list[tuple[str, int]] = []
            for u in ipa_str.split():
                lvl = 0
                if u.startswith("ˈ"):
                    lvl = 1
                    u = u[1:]
                elif u.startswith("ˌ"):
                    lvl = 2
                    u = u[1:]
                if u in PHONE_SET:
                    units.append((u, lvl))
            if units:
                words.append(units)
        return words

    def phonemize_sentence(self, sentence: str) -> tuple[list[str], list[int], list[int]] | None:
        norm = normalize_text(ensure_mark(sentence))
        syms = [BOS]
        stress = [0]
        for is_punct, val in split_punct_chunks(norm):
            if is_punct:
                if syms[-1] != val and val in SYMBOL_TO_ID:
                    syms.append(val)
                    stress.append(0)
                continue
            for lang, span in split_lang_spans(val):
                words = repr1_to_words(self.run_fa_g2p(span)) if lang == "fa" else self.english_to_words(span)
                for w in words:
                    if syms[-1] in PHONE_SET or syms[-1] == UNK:
                        syms.append(SP)
                        stress.append(0)
                    for ph, lvl in w:
                        if ph in PHONE_SET:
                            syms.append(ph)
                            stress.append(lvl)
                        else:
                            syms.append(UNK)
                            stress.append(0)
        syms.append(EOS)
        stress.append(0)
        if not any(s in PHONE_SET for s in syms):
            return None
        ids = [SYMBOL_TO_ID[s] for s in syms]
        return syms, ids, stress

    def synthesize(
        self,
        text: str,
        voice: str = "mana",
        speed: float = 1.0,
        pitch_shift: float = 0.0,
        pitch_range: float = 1.05,
    ) -> SynthesisResult:
        if voice not in VOICES:
            raise ValueError(f"Unknown voice {voice!r}. Choose from {VOICES}.")
        voice_id = np.array([VOICES.index(voice)], dtype=np.int64)
        sents = split_sentences(text)
        if not sents:
            raise ValueError("No speakable sentences found in text.")

        t0 = time.perf_counter()
        waves: list[np.ndarray] = []
        all_phones: list[str] = []
        gap = np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32)

        for sent in sents:
            ph = self.phonemize_sentence(sent)
            if ph is None:
                continue
            syms, ids, stress = ph
            audio_out = self.tts.run(
                None,
                {
                    "tokens": np.array([ids], dtype=np.int64),
                    "stress": np.array([stress], dtype=np.int64),
                    "voice": voice_id,
                    "speed": np.array([speed], dtype=np.float32),
                    "pitch_shift": np.array([pitch_shift], dtype=np.float32),
                    "pitch_range": np.array([pitch_range], dtype=np.float32),
                },
            )[0]
            clean = limit_peak(np.asarray(audio_out).reshape(-1))
            waves.append(clean)
            all_phones.append(" ".join(syms))

        if not waves:
            raise ValueError("Nothing pronounceable found in text.")

        chunks: list[np.ndarray] = []
        for idx, w in enumerate(waves):
            chunks.append(w)
            if idx < len(waves) - 1:
                chunks.append(gap)
        full = np.concatenate(chunks)
        elapsed = time.perf_counter() - t0
        audio_sec = full.size / SAMPLE_RATE
        return SynthesisResult(
            audio=full,
            sample_rate=SAMPLE_RATE,
            audio_sec=audio_sec,
            elapsed_sec=elapsed,
            rtf=elapsed / audio_sec if audio_sec > 0 else 0.0,
            voice=voice,
            sentences=len(waves),
            phones="\n".join(all_phones),
        )
