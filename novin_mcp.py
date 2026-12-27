"""Zero-dependency local MCP server (JSON-RPC 2.0 over stdio) for Novin Academy.

Exposes tiny-ava bilingual TTS and structured course state tools so any
MCP-compatible agent (Claude Code, Codex, Gemini CLI, Antigravity) can speak
to the learner and manage course state reliably.

Run:
    python novin_mcp.py
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path
from typing import Any

from core.state import AttemptRecord, CourseState, PendingTask, validate_course_id
from voice.cli import play_wav_windows
from voice.tts import VOICES, TinyAvaTTS, write_wav

BASE_DIR = Path(__file__).resolve().parent
COURSES_DIR = BASE_DIR / "data" / "courses"
AUDIO_OUT_DIR = BASE_DIR / "out"

_tts_engine: TinyAvaTTS | None = None


def get_tts() -> TinyAvaTTS:
    global _tts_engine
    if _tts_engine is None:
        _tts_engine = TinyAvaTTS()
    return _tts_engine


def course_path(course_id: str) -> Path:
    cid = validate_course_id(course_id)
    return COURSES_DIR / f"{cid}.json"


def load_course(course_id: str) -> CourseState:
    p = course_path(course_id)
    if not p.exists():
        raise FileNotFoundError(f"Course {course_id!r} not found at {p}")
    return CourseState.load(p)


TOOLS: list[dict[str, Any]] = [
    {
        "name": "speak_text",
        "description": (
            "Synthesize Persian, English, or mixed bilingual speech using offline tiny-ava v2 ONNX, "
            "save to a WAV file, and optionally play it aloud on Windows."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Short natural spoken_script to synthesize."},
                "voice": {
                    "type": "string",
                    "enum": list(VOICES),
                    "default": "mana",
                    "description": "mana (studio Persian), parisa (Persian), en_f2 (English).",
                },
                "speed": {"type": "number", "default": 1.0, "minimum": 0.6, "maximum": 1.6},
                "filename": {"type": "string", "default": "mcp_tutor.wav"},
                "play": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
    },
    {
        "name": "course_list",
        "description": "List all saved courses in data/courses/.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "course_init",
        "description": "Create and save a new Novin Academy course with structured JSON state.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string", "description": "Lowercase slug, e.g. python-basics."},
                "title": {"type": "string"},
                "goal": {"type": "string"},
                "mentor_voice": {"type": "string", "enum": list(VOICES), "default": "mana"},
                "voice_enabled": {"type": "boolean", "default": True},
            },
            "required": ["course_id", "title", "goal"],
        },
    },
    {
        "name": "course_status",
        "description": "Return course state, skills, due reviews, pending task, and recommended next action.",
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string"}},
            "required": ["course_id"],
        },
    },
    {
        "name": "course_pause",
        "description": "Pause an active practice or independent assessment task without advancing session count.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string"},
                "mode": {"type": "string", "enum": ["practice", "assessment", "evaluated"]},
                "attempt_id": {"type": "string"},
                "skill_id": {"type": "string"},
                "prompt": {"type": "string"},
                "criterion": {"type": "string"},
                "highest_hint": {"type": "integer", "minimum": 0, "maximum": 6, "default": 0},
                "last_move": {"type": "string", "default": ""},
            },
            "required": ["course_id", "mode", "attempt_id", "skill_id", "prompt", "criterion"],
        },
    },
    {
        "name": "course_record_hint",
        "description": "Record a hint level (0-6) on the pending task. Rejects hints > 0 during active assessment.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string"},
                "level": {"type": "integer", "minimum": 0, "maximum": 6},
            },
            "required": ["course_id", "level"],
        },
    },
    {
        "name": "course_switch_to_practice",
        "description": "Switch a pending independent assessment task to practice after learner consent.",
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string"}},
            "required": ["course_id"],
        },
    },
    {
        "name": "course_close_session",
        "description": "Close a session with observed attempt(s), update spaced repetition, and save state.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string"},
                "goal": {"type": "string"},
                "assessment": {"type": "string", "enum": ["practice", "solo", "peer"], "default": "practice"},
                "attempt_id": {"type": "string"},
                "skill_id": {"type": "string"},
                "prompt": {"type": "string"},
                "criterion": {"type": "string"},
                "response": {"type": "string", "default": ""},
                "highest_hint": {"type": "integer", "minimum": 0, "maximum": 6, "default": 0},
                "level": {"type": "integer", "minimum": 0, "maximum": 4},
                "verdict": {"type": "string", "default": "pass"},
                "reflection": {"type": "string", "default": ""},
            },
            "required": ["course_id", "goal", "attempt_id", "skill_id", "prompt", "criterion", "level"],
        },
    },
    {
        "name": "course_export_markdown",
        "description": "Export a read-only Obsidian-compatible Markdown overview of the course.",
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string"}},
            "required": ["course_id"],
        },
    },
]


def call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "speak_text":
        text = str(args["text"])
        voice = str(args.get("voice", "mana"))
        speed = float(args.get("speed", 1.0))
        filename = Path(str(args.get("filename", "mcp_tutor.wav"))).name
        if not filename.endswith(".wav"):
            filename += ".wav"
        play = bool(args.get("play", False))
        res = get_tts().synthesize(text, voice=voice, speed=speed)
        out_path = write_wav(AUDIO_OUT_DIR / filename, res.audio, res.sample_rate)
        if play:
            play_wav_windows(out_path)
        return {
            "wav_path": str(out_path),
            "voice": res.voice,
            "audio_sec": round(res.audio_sec, 2),
            "elapsed_sec": round(res.elapsed_sec, 2),
            "speedup_rt": round(res.audio_sec / res.elapsed_sec, 1) if res.elapsed_sec > 0 else 0.0,
            "played": play,
        }

    if name == "course_list":
        COURSES_DIR.mkdir(parents=True, exist_ok=True)
        items = []
        for p in sorted(COURSES_DIR.glob("*.json")):
            c = CourseState.load(p)
            items.append(
                {
                    "course_id": c.course_id,
                    "title": c.title,
                    "status": c.status,
                    "closed_sessions": c.closed_sessions,
                    "check_due": c.check_due,
                    "has_pending": c.pending is not None,
                }
            )
        return {"courses": items}

    if name == "course_init":
        cid = validate_course_id(str(args["course_id"]))
        c = CourseState(
            course_id=cid,
            title=str(args["title"]),
            goal=str(args["goal"]),
            mentor_voice=str(args.get("mentor_voice", "mana")),
            voice_enabled=bool(args.get("voice_enabled", True)),
        )
        p = c.save(course_path(cid))
        return {"saved_to": str(p), "course": c.to_dict()}

    if name == "course_status":
        c = load_course(str(args["course_id"]))
        return {
            "next_action": c.next_action_summary(),
            "due_reviews": [s.__dict__ for s in c.due_reviews()],
            "course": c.to_dict(),
        }

    if name == "course_pause":
        c = load_course(str(args["course_id"]))
        task = PendingTask(
            mode=args["mode"],
            attempt_id=str(args["attempt_id"]),
            skill_id=str(args["skill_id"]),
            prompt=str(args["prompt"]),
            criterion=str(args["criterion"]),
            highest_hint=int(args.get("highest_hint", 0)),
            last_move=str(args.get("last_move", "")),
        )
        c.pause(task)
        c.save(course_path(c.course_id))
        return {"ok": True, "next_action": c.next_action_summary()}

    if name == "course_record_hint":
        c = load_course(str(args["course_id"]))
        c.record_hint(int(args["level"]))
        c.save(course_path(c.course_id))
        return {"ok": True, "highest_hint": c.pending.highest_hint if c.pending else 0}

    if name == "course_switch_to_practice":
        c = load_course(str(args["course_id"]))
        c.switch_pending_to_practice()
        c.save(course_path(c.course_id))
        return {"ok": True, "next_action": c.next_action_summary(), "check_due": c.check_due}

    if name == "course_close_session":
        c = load_course(str(args["course_id"]))
        assessment = args.get("assessment", "practice")
        att = AttemptRecord(
            attempt_id=str(args["attempt_id"]),
            skill_id=str(args["skill_id"]),
            mode="assessment" if assessment in ("solo", "peer") else "practice",
            prompt=str(args["prompt"]),
            criterion=str(args["criterion"]),
            response=str(args.get("response", "")),
            highest_hint=int(args.get("highest_hint", 0)),
            level=int(args["level"]),
            verdict=str(args.get("verdict", "pass")),
        )
        rec = c.close_session(
            goal=str(args["goal"]),
            assessment=assessment,
            attempts=[att],
            reflection=str(args.get("reflection", "")),
        )
        c.save(course_path(c.course_id))
        return {
            "session_number": rec.session_number,
            "next_action": c.next_action_summary(),
            "markdown": c.export_markdown(),
        }

    if name == "course_export_markdown":
        c = load_course(str(args["course_id"]))
        return {"markdown": c.export_markdown()}

    raise ValueError(f"Unknown tool: {name!r}")


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "novin-academy-mcp", "version": "0.1.0"},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        t_name = str(params.get("name", ""))
        t_args = params.get("arguments") or {}
        try:
            payload = call_tool(t_name, t_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": f"Error: {exc}\n{traceback.format_exc(limit=3)}",
                        }
                    ],
                    "isError": True,
                },
            }

    if req_id is None:
        return None

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
