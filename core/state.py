from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal

Mode = Literal["practice", "assessment", "evaluated"]
CourseStatus = Literal["active", "completed", "maintenance"]

INITIAL_INTERVALS: dict[int, int] = {
    0: 1,
    1: 1,
    2: 1,
    3: 2,
    4: 4,
}
MAX_INTERVAL = 8
COURSE_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def validate_course_id(course_id: str) -> str:
    if not course_id or len(course_id) > 64 or not COURSE_ID_RE.match(course_id):
        raise ValueError(
            f"Invalid course_id {course_id!r}. Use lowercase ASCII letters, digits, and single hyphens."
        )
    return course_id


def compute_next_interval(
    prev_level: int | None,
    curr_level: int,
    prev_interval: int | None,
    has_open_error: bool,
) -> int:
    if curr_level not in INITIAL_INTERVALS:
        raise ValueError(f"Skill level must be 0..4, got {curr_level}")
    if has_open_error:
        return 1
    base = INITIAL_INTERVALS[curr_level]
    if prev_level is not None and prev_level >= 3 and curr_level >= 3 and prev_interval:
        return min(MAX_INTERVAL, max(base, prev_interval * 2))
    return base


@dataclass
class SkillState:
    skill_id: str
    label: str
    level: int = 0
    highest_hint: int = 0
    interval: int = 1
    due_session: int = 1
    last_session: int = 0
    open_error: str | None = None
    retest_prompt: str | None = None


@dataclass
class AttemptRecord:
    attempt_id: str
    skill_id: str
    mode: Mode
    prompt: str
    criterion: str
    response: str = ""
    highest_hint: int = 0
    level: int | None = None
    verdict: str | None = None
    evidence: str = ""
    spoken_summary: str = ""


@dataclass
class PendingTask:
    mode: Mode
    attempt_id: str
    skill_id: str
    prompt: str
    criterion: str
    highest_hint: int = 0
    last_move: str = ""
    allowed_aids: list[str] = field(default_factory=list)


@dataclass
class SessionRecord:
    session_number: int
    date_iso: str
    goal: str
    assessment: Literal["practice", "solo", "peer"]
    attempts: list[AttemptRecord] = field(default_factory=list)
    reflection: str = ""


@dataclass
class CourseState:
    course_id: str
    title: str
    goal: str
    teaching_language: str = "fa"
    voice_enabled: bool = True
    mentor_voice: str = "mana"
    status: CourseStatus = "active"
    closed_sessions: int = 0
    cadence: int = 4
    last_considered: int = 0
    check_due: bool = False
    skills: dict[str, SkillState] = field(default_factory=dict)
    pending: PendingTask | None = None
    sessions: list[SessionRecord] = field(default_factory=list)

    def is_assessment_protected(self) -> bool:
        return self.pending is not None and self.pending.mode == "assessment"

    def record_hint(self, level: int) -> None:
        if not (0 <= level <= 6):
            raise ValueError(f"Hint level must be 0..6, got {level}")
        if self.pending is None:
            raise RuntimeError("No active pending task to attach a hint to.")
        if self.pending.mode == "assessment" and level > 0:
            raise PermissionError(
                "Cannot record instructional hint during an active independent assessment. "
                "Switch to practice explicitly first."
            )
        self.pending.highest_hint = max(self.pending.highest_hint, level)

    def switch_pending_to_practice(self) -> None:
        if self.pending is None:
            raise RuntimeError("No active pending task.")
        if self.pending.mode == "assessment":
            self.pending.mode = "practice"
            self.check_due = True

    def clear_pending(self) -> None:
        self.pending = None

    def delete_skill(self, skill_id: str) -> bool:
        removed = self.skills.pop(skill_id, None) is not None
        if self.pending and self.pending.skill_id == skill_id:
            self.pending = None
        return removed

    def pause(self, task: PendingTask) -> None:
        if task.mode == "assessment" and task.highest_hint > 0:
            raise ValueError("An assessment task cannot start with highest_hint > 0.")
        self.pending = task

    def close_session(
        self,
        goal: str,
        assessment: Literal["practice", "solo", "peer"],
        attempts: list[AttemptRecord],
        reflection: str = "",
        today_iso: str | None = None,
    ) -> SessionRecord:
        if not attempts:
            raise ValueError("Cannot close a session without at least one attempt.")
        if assessment in ("solo", "peer"):
            for att in attempts:
                if att.highest_hint > 0:
                    raise ValueError(
                        f"Attempt {att.attempt_id!r} has highest_hint={att.highest_hint} "
                        "and cannot be closed as an independent assessment."
                    )

        next_num = self.closed_sessions + 1
        rec = SessionRecord(
            session_number=next_num,
            date_iso=today_iso or date.today().isoformat(),
            goal=goal,
            assessment=assessment,
            attempts=attempts,
            reflection=reflection,
        )

        # Update skill states deterministically
        for att in attempts:
            if att.level is None:
                continue
            prev = self.skills.get(att.skill_id)
            prev_level = prev.level if prev else None
            prev_interval = prev.interval if prev else None
            open_err = prev.open_error if prev else None
            retest = prev.retest_prompt if prev else None

            if att.verdict == "pass" and att.highest_hint == 0 and att.level >= 3:
                open_err = None
                retest = None

            interval = compute_next_interval(prev_level, att.level, prev_interval, bool(open_err))
            self.skills[att.skill_id] = SkillState(
                skill_id=att.skill_id,
                label=prev.label if prev else att.skill_id,
                level=att.level,
                highest_hint=att.highest_hint,
                interval=interval,
                due_session=next_num + interval,
                last_session=next_num,
                open_error=open_err,
                retest_prompt=retest,
            )

        self.sessions.append(rec)
        self.closed_sessions = next_num
        self.pending = None
        if assessment in ("solo", "peer"):
            self.check_due = False
            self.last_considered = next_num
        elif (self.closed_sessions - self.last_considered) >= self.cadence:
            self.check_due = True
        return rec

    def due_reviews(self) -> list[SkillState]:
        if self.status != "active":
            return []
        target = self.closed_sessions + 1
        due = [s for s in self.skills.values() if s.due_session <= target]
        due.sort(key=lambda s: (0 if s.open_error else 1, s.due_session, s.skill_id))
        return due

    def next_action_summary(self) -> dict[str, Any]:
        if self.pending is not None:
            return {
                "action": "resume",
                "mode": self.pending.mode,
                "skill_id": self.pending.skill_id,
                "prompt": self.pending.prompt,
                "highest_hint": self.pending.highest_hint,
            }
        if self.check_due:
            return {
                "action": "offer_assessment",
                "closed_sessions": self.closed_sessions,
            }
        due = self.due_reviews()
        if due:
            top = due[0]
            return {
                "action": "review",
                "skill_id": top.skill_id,
                "due_session": top.due_session,
                "has_open_error": bool(top.open_error),
            }
        return {
            "action": "teach_next",
            "closed_sessions": self.closed_sessions,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CourseState:
        skills = {
            k: SkillState(**v) for k, v in data.get("skills", {}).items()
        }
        pending = PendingTask(**data["pending"]) if data.get("pending") else None
        sessions = [
            SessionRecord(
                session_number=s["session_number"],
                date_iso=s["date_iso"],
                goal=s["goal"],
                assessment=s["assessment"],
                attempts=[AttemptRecord(**a) for a in s.get("attempts", [])],
                reflection=s.get("reflection", ""),
            )
            for s in data.get("sessions", [])
        ]
        return cls(
            course_id=validate_course_id(data["course_id"]),
            title=data["title"],
            goal=data["goal"],
            teaching_language=data.get("teaching_language", "fa"),
            voice_enabled=data.get("voice_enabled", True),
            mentor_voice=data.get("mentor_voice", "mana"),
            status=data.get("status", "active"),
            closed_sessions=data.get("closed_sessions", 0),
            cadence=data.get("cadence", 4),
            last_considered=data.get("last_considered", 0),
            check_due=data.get("check_due", False),
            skills=skills,
            pending=pending,
            sessions=sessions,
        )

    def save(self, path: str | Path) -> Path:
        dest = Path(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n"
        fd, tmp_name = tempfile.mkstemp(dir=str(dest.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
            os.replace(tmp_name, dest)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        return dest

    @classmethod
    def load(cls, path: str | Path) -> CourseState:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(raw)

    def export_markdown(self) -> str:
        """Render a read-only Obsidian-friendly Markdown overview."""
        lines = [
            f"# {self.title}",
            "",
            f"- **Course ID:** `{self.course_id}`",
            f"- **Status:** `{self.status}`",
            f"- **Goal:** {self.goal}",
            f"- **Closed sessions:** {self.closed_sessions}",
            f"- **Voice:** {'on' if self.voice_enabled else 'off'} (`{self.mentor_voice}`)",
            f"- **Assessment due:** {'yes' if self.check_due else 'no'}",
            "",
            "## Skills",
            "",
            "| Skill | Level | Highest Hint | Interval | Due Session | Open Error |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
        if self.skills:
            for s in sorted(self.skills.values(), key=lambda x: x.skill_id):
                err = s.open_error or "—"
                lines.append(
                    f"| `{s.skill_id}` ({s.label}) | L{s.level} | H{s.highest_hint} | {s.interval} | {s.due_session} | {err} |"
                )
        else:
            lines.append("| — | — | — | — | — | — |")

        if self.pending:
            lines.extend(
                [
                    "",
                    "## Unfinished Task",
                    "",
                    f"- **Mode:** `{self.pending.mode}`",
                    f"- **Skill:** `{self.pending.skill_id}`",
                    f"- **Highest Hint:** `H{self.pending.highest_hint}`",
                    f"- **Prompt:** {self.pending.prompt}",
                ]
            )
            if self.pending.last_move:
                lines.append(f"- **Last move:** {self.pending.last_move}")

        return "\n".join(lines) + "\n"
