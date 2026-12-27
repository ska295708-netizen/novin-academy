<p align="center">
  <strong>English</strong> · <a href="README.fa.md">فارسی</a>
</p>

<h1 align="center">Novin Academy</h1>

<p align="center">
  <strong>A friendly, self-contained AI tutoring studio with structured JSON state, a local MCP server, and 46 MB offline bilingual (Persian + English) CPU TTS.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/TTS-Offline%20CPU%20(46%20MB)-success" alt="Offline CPU TTS">
  <img src="https://img.shields.io/badge/MCP-stdio%20JSON--RPC%202.0-orange" alt="MCP Server">
  <img src="https://img.shields.io/badge/License-Apache--2.0-lightgrey" alt="License">
</p>

<p align="center">
  <img src="assets/classroom-preview.png" alt="Novin Academy Classroom UI" width="100%">
</p>

> **No GPU. No cloud TTS bills. No technical jargon for learners.**  
> Double-click `start.bat` (or run `./start.sh`), open the cheerful local classroom UI, or connect the zero-dependency MCP server to Claude Code, Codex, Gemini CLI, or Antigravity.

---

## Key Features

- **Cheerful, Beginner-Friendly Web Classroom:** Bright pastel RTL interface with zero developer jargon, clear tabs (**Classroom**, **Teacher Voice**, **How to Use Guide**), progress bars per topic, and full **delete support** (with confirmation) for classes, topics, and active exercises.
- **46 MB Offline Bilingual TTS (`tiny-ava v2`):** Bundled right inside `models/tiny-ava/` — speaks natural Persian, English, and mixed sentences **20–30× faster than real time on CPU**. Choose between 4 voices (`mana`, `parisa`, `en_f2`, `voa_man`) and playback speeds.
- **Structured JSON State Engine (`core/state.py`):** Reliable atomic storage for courses, hint ladder (`H0–H6`), spaced repetition intervals, and **hard exam locks** (prevents leaking hints during independent assessments) plus read-only Obsidian Markdown export.
- **Zero-Dependency MCP Server (`novin_mcp.py`):** 9 ready-to-use stdio JSON-RPC 2.0 tools so any MCP-compatible AI agent can speak aloud and manage course progress safely.
- **One-Click Launch:** `start.bat` (Windows) and `start.sh` (macOS/Linux) check Python, install dependencies only if missing, start the server, and open your browser automatically.

---

## Why Novin Academy?

| Feature | Plain Chat / Prompt Pack | Novin Academy |
| --- | --- | --- |
| **Course & review state** | Manual Markdown edits | Atomic JSON engine (`core/state.py`) + read-only Obsidian export |
| **Exam integrity** | Relies on prompt memory | Hard-coded assessment lock (`PermissionError` on hints during exams) |
| **Voice narration** | Text-only or paid cloud API | Bundled `tiny-ava v2` ONNX (**46 MB**, **20–30× real-time on CPU**, FA + EN) |
| **Agent integration** | Copy/paste prompts | Local **MCP Server** (`novin_mcp.py`, 9 tools, zero extra dependencies) |
| **Non-technical setup** | Terminal commands | One-click `start.bat` / `start.sh` + cheerful web UI with built-in guide |

---

## Quick Start (One Click)

- **Windows:** Double-click **`start.bat`**  
  *(Checks Python, installs `onnxruntime` + `numpy` only if missing, starts the server, and opens `http://127.0.0.1:8090` in your browser.)*
- **macOS / Linux:** Run `./start.sh`

### Manual Run

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python demo_tts.py          # Generates out/mentor_demo_mana.wav offline
python web/server.py --open # Opens http://127.0.0.1:8090
```

> Full setup, MCP configuration, and troubleshooting guide (Persian): **[GUIDE.md](GUIDE.md)**

---

## Connect to AI Agents (MCP Server)

Add this block to your MCP client config (Claude Code, Codex, Gemini CLI, Antigravity, etc.):

```json
{
  "mcpServers": {
    "novin-academy": {
      "command": "python",
      "args": ["/path/to/novin-academy/novin_mcp.py"]
    }
  }
}
```

### Exposed MCP Tools
- `speak_text` — Synthesize Persian, English, or code-switched speech offline with `tiny-ava v2` (`mana`, `parisa`, `en_f2`, `voa_man`), save WAV, and optionally play aloud on Windows.
- `course_list`, `course_init`, `course_status` — Manage courses and inspect next actions / due reviews.
- `course_pause`, `course_record_hint`, `course_switch_to_practice` — Pause tasks safely and enforce hint ladder (`H0–H6`) + exam protection.
- `course_close_session`, `course_export_markdown` — Close sessions, update spaced repetition intervals, and export clean Obsidian-ready Markdown.

### Dual-Output Tutoring Contract (`AGENTS.md`)
When voice mode is enabled, the tutor separates:
- **`display_content`** — full Markdown, code blocks, tables, and formulas on screen.
- **`spoken_script`** — 1–3 natural conversational sentences sent to `speak_text` (no Markdown symbols or noisy code read aloud).

---

## Project Layout

```text
novin-academy/
  assets/classroom-preview.png  # Web UI preview screenshot
  start.bat / start.sh          # One-click launchers
  AGENTS.md                     # Concise tutor protocol (dual text + voice output)
  novin_mcp.py                  # Zero-dependency stdio MCP server
  demo_tts.py                   # Quick offline bilingual TTS test
  core/state.py                 # Structured JSON state + spaced repetition engine
  roles/                        # Mentor & isolated Examiner role specs
  voice/                        # tiny-ava v2 ONNX runtime engine + CLI
  web/                          # Zero-dependency local web server + cheerful RTL UI
  models/tiny-ava/              # Bundled offline TTS + G2P + EN lexicon (~46 MB)
  tests/                        # Unit tests (state engine + MCP lifecycle)
```

---

## License & Third-Party Credits

- **Code License:** Apache-2.0 — see [LICENSE](LICENSE).
- **Bundled TTS Model Weights (`tiny-ava v2`):** CC BY 4.0 — powered by `tiny-ava` (Mehdi Allahyari / OncillaAI). Full credits and upstream notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Pedagogical concepts (hint ladder, spaced repetition, practice/assessment split) inspired in part by [`SenPai Academy`](https://github.com/MatinSenPai/senpai-academy) (Apache-2.0).

---

*Tested a subject, built a voice workflow, or spotted a bug? Please open an Issue or share feedback!*
