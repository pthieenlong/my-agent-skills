#!/usr/bin/env python3
"""Rút gọn transcript Claude Code + git log của một ngày cho skill daily-report.

    collect.py [YYYY-MM-DD | DD/MM/YYYY]   in JSON gọn ra stdout (mặc định: hôm nay)
    collect.py --list-projects             liệt kê thư mục transcript để chọn allowlist
    collect.py --self-test                 chạy kiểm tra trên dữ liệu giả

Chỉ dùng thư viện chuẩn. Dòng hỏng / field lạ bị bỏ qua và đếm vào "skipped".
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECTS_DIR = Path.home() / ".claude" / "projects"
CONFIG_PATH = Path(os.environ.get("DAILY_REPORT_CONFIG", Path.home() / ".config" / "daily-report" / "config.json"))
DEFAULT_TZ = "Asia/Ho_Chi_Minh"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
PROMPT_MAX, ANSWER_MAX = 600, 500

# Khối do harness chèn vào prompt, không phải lời người dùng.
NOISE_RE = re.compile(
    r"<(system-reminder|browser_instruction|ide_selection|ide_opened_file|ide_diagnostics)\b[^>]*>.*?</\1\s*>",
    re.S,
)
PASTE_TAG_RE = re.compile(r"</?pasted_content\b[^>]*>")
NON_HUMAN_PREFIXES = ("<local-command", "<task-notification", "<command-message", "This session is being continued",
                      "[Request interrupted")
# Lệnh của harness, không nói gì về công việc.
HARNESS_COMMANDS = {"/clear", "/compact", "/model", "/mcp", "/config", "/cost", "/status", "/resume", "/login",
                    "/logout", "/help", "/fast", "/effort", "/context", "/memory", "/permissions", "/exit"}
COMMAND_RE = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)

REDACTIONS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[PRIVATE_KEY]"),
    (re.compile(r"\b([a-z][a-z0-9+.-]*://)[^\s:@/]+:[^\s@/]+@"), r"\1***:***@"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{10,}"), "Bearer [REDACTED]"),
    (re.compile(r"\beyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]{5,}"), "[JWT]"),
    (re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|xox[abprs]-[A-Za-z0-9-]{10,}"
                r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,})"), "[TOKEN]"),
    (re.compile(r"(?i)\b([\w.-]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key)[\w.-]*"
                r"[\"']?\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\S+)"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(mật khẩu|mat khau|pass)(\s*(?:là|:|=)\s*)`?[^\s`]+`?"), r"\1\2[REDACTED]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+84|0)\d{9,10}(?!\d)"), "[PHONE]"),
]


def redact(text):
    for pattern, repl in REDACTIONS:
        text = pattern.sub(repl, text)
    return text


def clip(text, limit):
    text = redact(text.strip())
    return text if len(text) <= limit else text[:limit].rstrip() + " …"


def parse_ts(value):
    if not isinstance(value, str):
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo else None


def parse_day(value, tz):
    if not value:
        return datetime.now(tz).date()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise SystemExit(f"Ngày không hợp lệ: {value!r} (dùng YYYY-MM-DD hoặc DD/MM/YYYY)")


def read_jsonl(path, stats):
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        stats["unreadable_files"] += 1
        return
    with f:
        for line in f:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                stats["bad_lines"] += 1
                continue
            if isinstance(d, dict):
                yield d
            else:
                stats["bad_lines"] += 1


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content
                         if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
    return ""


def human_prompt(d):
    """Trả về lời người dùng gõ, hoặc None nếu là tool result / meta / do harness sinh ra."""
    if d.get("isMeta") or d.get("isCompactSummary") or d.get("isVisibleInTranscriptOnly"):
        return None
    origin = d.get("origin")
    if isinstance(origin, dict) and origin.get("kind") != "human":
        return None
    msg = d.get("message")
    text = text_of(msg.get("content") if isinstance(msg, dict) else None)
    text = PASTE_TAG_RE.sub("", NOISE_RE.sub("", text)).strip()
    if not text:
        return None
    cmd = COMMAND_RE.search(text)
    if cmd:  # slash command: giữ dạng "/ten args"
        if cmd.group(1).strip() in HARNESS_COMMANDS:
            return None
        args = COMMAND_ARGS_RE.search(text)
        return f"{cmd.group(1).strip()} {args.group(1).strip() if args else ''}".strip()
    if text.startswith(NON_HUMAN_PREFIXES):
        return None
    return text


def classify_file(path, cwd):
    if "/.claude/projects/" in path and "/memory/" in path:
        return "memory", Path(path).name
    if path.startswith(("/tmp/", "/private/tmp/", "/var/folders/")) or "/scratchpad/" in path:
        return None, None
    if cwd and path.startswith(cwd.rstrip("/") + "/"):
        return "files", path[len(cwd.rstrip("/")) + 1:]
    return "files", path


def collect_session(path, start, end, tz, seen, stats):
    turns, cur, title, cwd = [], None, None, None
    for d in read_jsonl(path, stats):
        kind = d.get("type")
        if kind == "ai-title" and isinstance(d.get("aiTitle"), str):
            title = d["aiTitle"]
            continue
        if kind not in ("user", "assistant") or d.get("isSidechain"):
            continue
        uid = d.get("uuid")
        if uid in seen:  # session resume/fork chép lại message cũ sang file mới
            continue
        if uid:
            seen.add(uid)
        if kind == "user":
            prompt = human_prompt(d)
            if prompt is None:
                continue
            ts = parse_ts(d.get("timestamp"))
            # shortcut: cả turn tính theo giờ của prompt; câu trả lời chạy qua nửa đêm vẫn thuộc ngày của prompt.
            if ts is None or not (start <= ts < end):
                cur = None
                continue
            if cwd is None and isinstance(d.get("cwd"), str):
                cwd = d["cwd"]
            cur = {"time": ts.astimezone(tz).strftime("%H:%M"), "prompt": prompt, "final_answer": "",
                   "files": [], "memory": []}
            turns.append(cur)
            continue
        msg = d.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if cur is None or not isinstance(content, list):
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and isinstance(b.get("text"), str) and b["text"].strip():
                cur["final_answer"] = b["text"]  # text cuối cùng của turn thắng
            elif b.get("type") == "tool_use" and b.get("name") in EDIT_TOOLS:
                inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                p = inp.get("file_path") or inp.get("notebook_path")
                if isinstance(p, str):
                    bucket, shown = classify_file(p, cwd)
                    if bucket and shown not in cur[bucket]:
                        cur[bucket].append(shown)
    if not turns:
        return None
    for t in turns:
        t["prompt"] = clip(t["prompt"], PROMPT_MAX)
        t["final_answer"] = clip(t["final_answer"], ANSWER_MAX)
        for key in ("files", "memory"):
            if not t[key]:
                del t[key]
    return {"session": path.stem, "title": clip(title or "", 120), "cwd": cwd, "turns": turns}


def first_cwd(path, stats):
    for d in read_jsonl(path, stats):
        if isinstance(d.get("cwd"), str):
            return d["cwd"]
    return None


def git(args, cwd, env=None):
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=20, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def git_commits(root, start, end, tz_name):
    authors = [a for a in (git(["config", "user.email"], root), git(["config", "user.name"], root)) if a]
    if not authors:
        return {"repo": root, "error": "repo chưa có git config user.email/user.name"}
    env = dict(os.environ, TZ=tz_name)
    out = git(["log", "--all", "--fixed-strings", *[f"--author={a}" for a in authors],
               f"--since={start.isoformat()}", f"--until={end.isoformat()}",
               "--date=format-local:%H:%M", "--format=%h%x09%ad%x09%s"], root, env)
    if out is None:
        return {"repo": root, "error": "git log lỗi"}
    commits = []
    for line in out.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            commits.append({"hash": parts[0], "time": parts[1], "subject": clip(parts[2], 200)})
    return {"repo": root, "commits": commits}


def collect(day, tz_name, projects, projects_dir, exclude_session):
    tz = ZoneInfo(tz_name)
    start = datetime.combine(day, time.min, tz)
    end = start + timedelta(days=1)
    stats = Counter()
    result = {"date": day.isoformat(), "timezone": tz_name, "excluded_session": exclude_session, "projects": []}
    for name in projects:
        pdir = projects_dir / name
        if not pdir.is_dir():
            result["projects"].append({"project": name, "error": "không tìm thấy thư mục transcript"})
            continue
        files = sorted(pdir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
        seen, sessions = set(), []
        for f in files:
            if f.stem == exclude_session:
                continue
            s = collect_session(f, start, end, tz, seen, stats)
            if s:
                sessions.append(s)
        sessions.sort(key=lambda s: s["turns"][0]["time"])
        cwds = {s["cwd"] for s in sessions if s["cwd"]}
        if files:  # để vẫn lấy được commit ngày không mở Claude Code
            c = first_cwd(files[-1], stats)
            if c:
                cwds.add(c)
        roots = sorted({r for c in cwds if Path(c).is_dir() for r in [git(["rev-parse", "--show-toplevel"], c)] if r})
        result["projects"].append({"project": name, "sessions": sessions,
                                   "git": [git_commits(r, start, end, tz_name) for r in roots]})
    result["skipped"] = dict(stats)
    return result


def list_projects(projects_dir):
    rows = []
    for pdir in projects_dir.iterdir() if projects_dir.is_dir() else []:
        files = list(pdir.glob("*.jsonl")) if pdir.is_dir() else []
        if files:
            last = max(f.stat().st_mtime for f in files)
            rows.append({"project": pdir.name, "sessions": len(files),
                         "last_active": datetime.fromtimestamp(last).strftime("%Y-%m-%d")})
    return sorted(rows, key=lambda r: r["last_active"], reverse=True)


def load_config():
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def self_test():
    def line(**kw):
        return json.dumps(kw)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        proj = root / "-fake-proj"
        proj.mkdir()
        human = {"kind": "human"}
        rows = [
            "{không phải json",
            json.dumps(["mảng", "lạ"]),
            line(type="user", message="chuỗi thay vì dict", timestamp="2026-12-02T18:00:00Z"),
            line(type="user", uuid="u0", origin=human, timestamp="2026-12-02T16:59:00Z", cwd="/nope",
                 message={"content": "việc lúc 23:59 hôm trước"}),
            line(type="user", uuid="u1", origin=human, timestamp="2026-12-02T17:30:00Z", cwd="/nope",
                 message={"content": [{"type": "text", "text": "<system-reminder>bỏ</system-reminder>sửa bug "
                                       "password=hunter2 postgres://u:pw@db/x gọi 0912345678"}]}),
            line(type="assistant", uuid="a1", timestamp="2026-12-02T17:31:00Z",
                 message={"content": [{"type": "text", "text": "đang xem"},
                                      {"type": "tool_use", "name": "Edit", "input": {"file_path": "/nope/a.py"}},
                                      {"type": "tool_use", "name": "Write",
                                       "input": {"file_path": "/private/tmp/x/scratchpad/t.py"}},
                                      {"type": "tool_use", "name": "Edit", "input": "lạ"},
                                      {"type": "text", "text": "Xong, test pass"}]}),
            line(type="user", uuid="u2", timestamp="2026-12-02T17:32:00Z", isMeta=True,
                 message={"content": "Base directory for this skill"}),
            line(type="user", uuid="u3", origin={"kind": "task-notification"}, timestamp="2026-12-02T17:33:00Z",
                 message={"content": "<task-notification>x</task-notification>"}),
            line(type="user", uuid="u4", timestamp="2026-12-03T16:59:00Z",
                 message={"content": "prompt bản cũ không có origin"}),
        ]
        (proj / "s1.jsonl").write_text("\n".join(rows), encoding="utf-8")
        (proj / "s2.jsonl").write_text(rows[4], encoding="utf-8")  # bản chép do resume: phải bị khử trùng
        (proj / "current.jsonl").write_text(rows[4].replace('"u1"', '"u9"'), encoding="utf-8")
        os.utime(proj / "s1.jsonl", (1, 1))  # s1 là bản gốc (cũ hơn) nên được giữ

        out = collect(date(2026, 12, 3), DEFAULT_TZ, ["-fake-proj", "-missing"], root, "current")
        p = out["projects"][0]
        turns = [t for s in p["sessions"] for t in s["turns"]]
        assert [t["time"] for t in turns] == ["00:30", "23:59"], turns
        t = turns[0]
        assert "bỏ" not in t["prompt"] and "hunter2" not in t["prompt"], t["prompt"]
        assert "pw@" not in t["prompt"] and "0912345678" not in t["prompt"], t["prompt"]
        assert t["final_answer"] == "Xong, test pass", t
        assert t["files"] == ["a.py"], t
        assert out["skipped"]["bad_lines"] == 2, out["skipped"]
        assert out["projects"][1]["error"], out["projects"][1]
        assert p["git"] == [], p["git"]
        assert len(p["sessions"]) == 1, "s2 chép lại u1 phải bị khử trùng"
        assert "abcdefghijklmnop" not in redact("Authorization: Bearer abcdefghijklmnop")
        assert redact("API_KEY='abc def'") == "API_KEY=[REDACTED]", redact("API_KEY='abc def'")
        assert redact("Mật khẩu là `Xy12!` nhé") == "Mật khẩu là [REDACTED] nhé", redact("Mật khẩu là `Xy12!` nhé")
        assert redact("Mật khẩu nằm trong file") == "Mật khẩu nằm trong file"
        assert human_prompt({"type": "user", "message": {"content": "<command-name>/daily-report</command-name>\n"
                                                         "<command-args>2026-12-01</command-args>"}}) \
            == "/daily-report 2026-12-01"
        assert human_prompt({"message": {"content": "<command-name>/compact</command-name>"}}) is None
        assert human_prompt({"message": {"content": "[Request interrupted by user]"}}) is None
        assert human_prompt({"message": {"content": '<pasted_content id="1">dán</pasted_content id="1">'}}) == "dán"
    print("self-test OK")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("day", nargs="?")
    ap.add_argument("--list-projects", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if args.list_projects:
        return print(json.dumps(list_projects(PROJECTS_DIR), ensure_ascii=False, indent=1))
    cfg = load_config()
    projects = cfg.get("projects") if isinstance(cfg.get("projects"), list) else []
    if not projects:
        print(json.dumps({"need_setup": True, "config": str(CONFIG_PATH)}, ensure_ascii=False))
        return 2
    tz_name = cfg.get("timezone") if isinstance(cfg.get("timezone"), str) else DEFAULT_TZ
    day = parse_day(args.day, ZoneInfo(tz_name))
    out = collect(day, tz_name, [p for p in projects if isinstance(p, str)], PROJECTS_DIR,
                  os.environ.get("CLAUDE_CODE_SESSION_ID"))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
