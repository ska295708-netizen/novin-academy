"""Zero-dependency local web server for Novin Academy (State UI + tiny-ava TTS).

Run:
    python web/server.py
Then open http://127.0.0.1:8090
"""
from __future__ import annotations

import io
import json
import sys
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.state import AttemptRecord, CourseState, PendingTask, validate_course_id
from voice.tts import SAMPLE_RATE, VOICES, TinyAvaTTS

STATIC_DIR = Path(__file__).resolve().parent / "static"
COURSES_DIR = ROOT / "data" / "courses"

_tts_engine: TinyAvaTTS | None = None


def get_tts() -> TinyAvaTTS:
    global _tts_engine
    if _tts_engine is None:
        _tts_engine = TinyAvaTTS()
    return _tts_engine


def wav_bytes(audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    pcm = np.clip(audio, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


def ensure_sample_course() -> None:
    COURSES_DIR.mkdir(parents=True, exist_ok=True)
    if any(COURSES_DIR.glob("*.json")):
        return
    c = CourseState(
        course_id="python-demo",
        title="دوره نمونه پایتون",
        goal="نوشتن اسکریپت برای مرتب‌سازی فایل‌ها و عکس‌ها",
        mentor_voice="mana",
    )
    c.pause(
        PendingTask(
            mode="practice",
            attempt_id="att-1",
            skill_id="variables",
            prompt="در خط `photos = ['a.jpg', 'b.png']`، کدام قسمت نام متغیر است و کدام قسمت مقدار؟",
            criterion="نام متغیر (`photos`) و لیست مقادیر را به‌درستی تفکیک کند.",
            highest_hint=0,
            last_move="هنوز پاسخی ثبت نشده.",
        )
    )
    c.save(COURSES_DIR / "python-demo.json")


def list_courses_payload() -> list[dict[str, Any]]:
    COURSES_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(COURSES_DIR.glob("*.json")):
        c = CourseState.load(p)
        out.append(
            {
                "course_id": c.course_id,
                "title": c.title,
                "status": c.status,
                "closed_sessions": c.closed_sessions,
                "check_due": c.check_due,
                "has_pending": c.pending is not None,
            }
        )
    return out


class NovinHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b"{}"
        return json.loads(body.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            html = (STATIC_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/health":
            self._send_json(200, {"ok": True, "voices": list(VOICES)})
            return

        if path == "/api/courses":
            self._send_json(200, {"courses": list_courses_payload()})
            return

        if path.startswith("/api/courses/") and path.endswith("/markdown"):
            cid = path.split("/")[3]
            p = COURSES_DIR / f"{validate_course_id(cid)}.json"
            if not p.exists():
                self._send_json(404, {"error": "Course not found"})
                return
            c = CourseState.load(p)
            self._send_json(200, {"markdown": c.export_markdown()})
            return

        if path.startswith("/api/courses/"):
            cid = path.split("/")[3]
            try:
                p = COURSES_DIR / f"{validate_course_id(cid)}.json"
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            if not p.exists():
                self._send_json(404, {"error": "Course not found"})
                return
            c = CourseState.load(p)
            self._send_json(
                200,
                {
                    "course": c.to_dict(),
                    "next_action": c.next_action_summary(),
                    "due_reviews": [s.__dict__ for s in c.due_reviews()],
                    "markdown": c.export_markdown(),
                },
            )
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            data = self._read_json()

            if path == "/api/tts":
                text = str(data.get("text", "")).strip()
                voice = str(data.get("voice", "mana"))
                speed = float(data.get("speed", 1.0))
                if not text:
                    self._send_json(400, {"error": "متن صوتی خالی است."})
                    return
                res = get_tts().synthesize(text, voice=voice, speed=speed)
                payload = wav_bytes(res.audio, res.sample_rate)
                speedup = (res.audio_sec / res.elapsed_sec) if res.elapsed_sec > 0 else 0.0
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("X-Audio-Sec", f"{res.audio_sec:.2f}")
                self.send_header("X-Gen-Sec", f"{res.elapsed_sec:.2f}")
                self.send_header("X-Speedup-RT", f"{speedup:.1f}")
                self.end_headers()
                self.wfile.write(payload)
                return

            if path == "/api/courses":
                import time

                raw_id = str(data.get("course_id", "")).strip()
                if not raw_id:
                    raw_id = f"class-{int(time.time())}"
                cid = validate_course_id(raw_id)
                c = CourseState(
                    course_id=cid,
                    title=str(data["title"]).strip(),
                    goal=str(data.get("goal", "")).strip() or "یادگیری گام‌به‌گام",
                    mentor_voice=str(data.get("mentor_voice", "mana")),
                )
                c.save(COURSES_DIR / f"{cid}.json")
                self._send_json(201, {"course": c.to_dict()})
                return

            parts = [p for p in path.split("/") if p]
            if len(parts) == 4 and parts[:2] == ["api", "courses"]:
                cid = validate_course_id(parts[2])
                action = parts[3]
                p = COURSES_DIR / f"{cid}.json"
                if not p.exists():
                    self._send_json(404, {"error": "Course not found"})
                    return
                c = CourseState.load(p)

                if action == "hint":
                    c.record_hint(int(data["level"]))
                elif action == "switch-practice":
                    c.switch_pending_to_practice()
                elif action == "clear-pending":
                    c.clear_pending()
                elif action == "pause":
                    c.pause(
                        PendingTask(
                            mode=data.get("mode", "practice"),
                            attempt_id=str(data.get("attempt_id") or f"att-{c.closed_sessions + 1}"),
                            skill_id=str(data["skill_id"]).strip(),
                            prompt=str(data["prompt"]).strip(),
                            criterion=str(data.get("criterion", "پاسخ صحیح همراه با استدلال کوتاه")).strip(),
                            highest_hint=int(data.get("highest_hint", 0)),
                            last_move=str(data.get("last_move", "")),
                        )
                    )
                elif action == "close":
                    assessment = data.get("assessment", "practice")
                    att = AttemptRecord(
                        attempt_id=str(data.get("attempt_id") or f"att-{c.closed_sessions + 1}"),
                        skill_id=str(data["skill_id"]).strip(),
                        mode="assessment" if assessment in ("solo", "peer") else "practice",
                        prompt=str(data["prompt"]).strip(),
                        criterion=str(data.get("criterion", "معیار جلسه")).strip(),
                        response=str(data.get("response", "")),
                        highest_hint=int(data.get("highest_hint", 0)),
                        level=int(data.get("level", 2)),
                        verdict=str(data.get("verdict", "pass")),
                    )
                    c.close_session(
                        goal=str(data.get("goal") or f"جلسه {c.closed_sessions + 1}").strip(),
                        assessment=assessment,
                        attempts=[att],
                        reflection=str(data.get("reflection", "")),
                    )
                else:
                    self._send_json(404, {"error": f"Unknown action: {action}"})
                    return

                c.save(p)
                self._send_json(
                    200,
                    {
                        "course": c.to_dict(),
                        "next_action": c.next_action_summary(),
                        "due_reviews": [s.__dict__ for s in c.due_reviews()],
                        "markdown": c.export_markdown(),
                    },
                )
                return

            self._send_json(404, {"error": "Not found"})
        except Exception as exc:
            self._send_json(400, {"error": str(exc)})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        parts = [unquote(p) for p in parsed.path.split("/") if p]
        try:
            # DELETE /api/courses/<course_id>
            if len(parts) == 3 and parts[:2] == ["api", "courses"]:
                cid = validate_course_id(parts[2])
                p = COURSES_DIR / f"{cid}.json"
                if not p.exists():
                    self._send_json(404, {"error": "این کلاس پیدا نشد."})
                    return
                p.unlink()
                self._send_json(200, {"ok": True, "deleted": cid})
                return

            # DELETE /api/courses/<course_id>/pending
            if len(parts) == 4 and parts[:2] == ["api", "courses"] and parts[3] == "pending":
                cid = validate_course_id(parts[2])
                p = COURSES_DIR / f"{cid}.json"
                if not p.exists():
                    self._send_json(404, {"error": "این کلاس پیدا نشد."})
                    return
                c = CourseState.load(p)
                c.clear_pending()
                c.save(p)
                self._send_json(
                    200,
                    {
                        "course": c.to_dict(),
                        "next_action": c.next_action_summary(),
                        "due_reviews": [s.__dict__ for s in c.due_reviews()],
                        "markdown": c.export_markdown(),
                    },
                )
                return

            # DELETE /api/courses/<course_id>/skills/<skill_id>
            if len(parts) == 5 and parts[:2] == ["api", "courses"] and parts[3] == "skills":
                cid = validate_course_id(parts[2])
                skill_id = parts[4]
                p = COURSES_DIR / f"{cid}.json"
                if not p.exists():
                    self._send_json(404, {"error": "این کلاس پیدا نشد."})
                    return
                c = CourseState.load(p)
                c.delete_skill(skill_id)
                c.save(p)
                self._send_json(
                    200,
                    {
                        "course": c.to_dict(),
                        "next_action": c.next_action_summary(),
                        "due_reviews": [s.__dict__ for s in c.due_reviews()],
                        "markdown": c.export_markdown(),
                    },
                )
                return

            self._send_json(404, {"error": "مسیر پیدا نشد."})
        except Exception as exc:
            self._send_json(400, {"error": str(exc)})

    def log_message(self, format: str, *args: Any) -> None:
        return


def main(host: str = "127.0.0.1", port: int = 8090, open_browser: bool = False) -> None:
    import threading
    import webbrowser

    ensure_sample_course()
    server = ThreadingHTTPServer((host, port), NovinHandler)
    url = f"http://{host}:{port}"
    print(f"Novin Academy web UI running at {url}", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Novin Academy server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main(open_browser="--open" in sys.argv)
