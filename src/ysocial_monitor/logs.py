"""The last errors an experiment wrote in its logs, with what should not leave the machine taken out.

Off unless the profile says ``log_errors = true``: log lines can quote anything a simulation handled.
"""
import json
import re
import socket
from pathlib import Path

from . import engine as E

TAIL = 256 * 1024          # read from the end of each file
FILES = 12                 # the most recently written ones
ENTRIES = 20
LENGTH = 300

PLAIN = re.compile(r"\b(ERROR|CRITICAL|FATAL|Traceback|\w*(?:Error|Exception))\b|fatal runtime", re.IGNORECASE)
SECRETS = (
    (re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s'\"<>]+", re.IGNORECASE), "<url>"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"(?i)\b(bearer|api[_-]?key|access[_-]?key|token|secret|password|passwd|authorization)"
                r"([\"']?\s*[:=]\s*[\"']?(?:bearer\s+)?|\s+)[^\s\"',;}]+"), r"\1\2***"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"), "***"),
    # Absolute paths, Unix or Windows: only the file name is kept.
    (re.compile(r"(?<![\w.<])~?(?:/[^/\s'\":,()<>]+)+/(?=[^/\s])"), "…/"),
    (re.compile(r"\b[A-Za-z]:\\(?:[^\\\s'\":]+\\)+"), "…\\\\"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b"), "<ip>"),
    (re.compile(r"(?<![\w:])(?:[0-9a-fA-F]{0,4}:){4,7}[0-9a-fA-F]{0,4}|(?<![\w:])[0-9a-fA-F]{0,4}::[0-9a-fA-F:]+"), "<ip>"),
    # Long mixed strings are keys or digests more often than words.
    (re.compile(r"\b(?=[A-Za-z0-9_+=-]*\d)(?=[A-Za-z0-9_+=-]*[A-Za-z])[A-Za-z0-9_+=-]{32,}"), "***"),
)


def hide(text, length=LENGTH):
    text = str(text)
    host = socket.gethostname()
    for pattern, replacement in SECRETS:
        text = pattern.sub(replacement, text)
    if len(host) > 2:
        text = re.sub(rf"(?<![\w-]){re.escape(host)}(?![\w-])", "<host>", text)
    text = "".join(ch if ch.isprintable() or ch == "\t" else " " for ch in text)
    return text[:length]


def tail(path):
    with path.open("rb") as handle:
        handle.seek(0, 2)
        size = handle.tell()
        handle.seek(max(0, size - TAIL))
        lines = handle.read().decode("utf-8", errors="replace").splitlines()
    return lines[1:] if size > TAIL else lines


def entry(line):
    """``(time, level, text)`` of a line that reports a problem, else None."""
    try:
        found = json.loads(line)
    except ValueError:
        found = None
    if isinstance(found, dict):
        level = str(found.get("level") or "").upper()
        if level not in ("ERROR", "CRITICAL", "FATAL"):
            return None
        parts = [str(found[k]) for k in ("message", "error_type", "error_message", "error") if found.get(k)]
        # The last line of a traceback says what happened; the rest is paths of the installation.
        trace = str(found.get("traceback") or found.get("exception") or "").strip().splitlines()
        parts += trace[-1:]
        when = found.get("timestamp") or found.get("time") or found.get("asctime") or ""
        return str(when), level, " · ".join(dict.fromkeys(parts)) or "error"
    if not PLAIN.search(line) or line.lstrip().startswith("Traceback"):
        return None
    stamp = re.match(r"\[?(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d)", line)
    return stamp[1] if stamp else "", "ERROR", line[stamp.end():].strip(" ]-,.") if stamp else line.strip()


def errors(folder):
    """Newest last. ``folder`` is the experiment's own; nothing outside it is read, links included."""
    folder = Path(folder).resolve()
    files = []
    for path in [*folder.glob("*.log"), *folder.glob("logs/*.log")]:
        try:
            if path.is_file() and path.resolve().is_relative_to(folder):
                files.append((path.stat().st_mtime, path))
        except OSError:
            continue
    found = []
    for changed, path in sorted(files)[-FILES:]:
        try:
            lines = tail(path)
        except OSError:
            continue
        name = hide(path.name.rsplit(":", 1)[-1])     # older runtimes prefix the experiment folder
        here = []
        for line in lines:
            read = entry(line)
            if not read:
                continue
            when, level, text = read
            text = hide(text)
            if here and here[-1]["text"] == text:     # the same error over and over is said once, counted
                here[-1].update(time=when[:19], count=here[-1]["count"] + 1)
            else:
                here.append(dict(file=name, time=when[:19], level=level, text=text, count=1))
        found += [(one["time"].replace(" ", "T"), changed, one) for one in here[-ENTRIES:]]
    found.sort(key=lambda item: item[:2])
    return [one for _, _, one in found[-ENTRIES:]]
