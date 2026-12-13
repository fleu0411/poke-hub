"""Crash logs: saved to ~/PokeHub/logs with the user name removed, and reported automatically
(signed JSON POST in a background thread) when the release build has a crash endpoint configured."""
import datetime, hashlib, hmac, json, os, platform, re, sys, threading, time, traceback, urllib.parse, urllib.request
from . import VERSION
from .paths import home
try:
    from ._crash_endpoint import WEBHOOK_URL, WEBHOOK_SECRET  # written by CI from repo secrets; never committed
except Exception:
    WEBHOOK_URL, WEBHOOK_SECRET = "", ""

__version__ = VERSION
_sent = set()
_lock = threading.Lock()

REPO_ISSUES = "https://github.com/fleu0411/poke-hub/issues/new"
MAX_URL = 7000          # stay well under browser / GitHub URL limits
context = {"tab": "", "action": ""}
_ui = None              # callable(text, path) that shows the crash dialog


def logs_dir():
    d = os.path.join(home(), "logs"); os.makedirs(d, exist_ok=True); return d


def scrub(text, user=None, homedir=None):
    """Remove the local user name / home folder from paths."""
    text = str(text)
    homedir = homedir if homedir is not None else os.path.expanduser("~")
    user = user if user is not None else (os.environ.get("USERNAME") or os.environ.get("USER") or os.path.basename(homedir.rstrip("\\/")))
    if homedir and len(homedir) > 3:
        text = text.replace(homedir, "<home>").replace(homedir.replace("\\", "/"), "<home>")
    text = re.sub(r"(?i)([A-Z]:[\\/]+(?:Users|Documents and Settings)[\\/]+)[^\\/\r\n\"']+", r"\1<user>", text)
    text = re.sub(r"(/(?:home|Users)/)[^/\s\"']+", r"\1<user>", text)
    if user and len(user) >= 3 and user.lower() not in ("user", "root", "admin"):
        text = re.sub(re.escape(user), "<user>", text, flags=re.I)
    return text


def report_text(exc_type, exc, tb):
    tbs = "".join(traceback.format_exception(exc_type, exc, tb))
    lines = [f"PokeHub {VERSION}", f"OS: {platform.platform()}", f"Python: {sys.version.split()[0]}",
             f"Tab: {context.get('tab') or '-'}", f"Action: {context.get('action') or '-'}", "", tbs]
    return scrub("\n".join(lines))


def write_log(text, when=None):
    when = when or datetime.datetime.now()
    path = os.path.join(logs_dir(), f"crash_{when:%Y%m%d_%H%M%S}.log")
    n = 1
    while os.path.exists(path): path = os.path.join(logs_dir(), f"crash_{when:%Y%m%d_%H%M%S}_{n}.log"); n += 1
    with open(path, "w", encoding="utf-8") as f: f.write(text)
    return path


def issue_url(text, title=None):
    """Pre-filled GitHub issue (label 'crash'), truncated so the URL stays short enough for browsers."""
    first = [l for l in text.strip().splitlines() if l.strip()]
    title = title or ("Crash: " + (first[-1] if first else "PokeHub crashed"))[:120]
    def build(body): return REPO_ISSUES + "?" + urllib.parse.urlencode({"labels": "crash", "title": title, "body": body})
    head = "**What were you doing when it crashed?**\n\n\n**Crash log** (user name removed):\n```\n"
    tail = "\n```\n"
    body = text
    url = build(head + body + tail)
    while len(url) > MAX_URL and len(body) > 200:
        cut = max(200, len(body) - max(200, (len(url) - MAX_URL) // 2))
        lines = body.splitlines()
        body = "\n".join(lines[:5]) + "\n...(trimmed - full log is in PokeHub/logs)...\n" + body[-(cut - 200):]
        url = build(head + body + tail)
    return url


def payload(exc_type, exc, tb):
    return {"app": "PokeHub", "version": __version__, "os": platform.platform(), "python": platform.python_version(),
            "context": dict(context), "exception": getattr(exc_type, "__name__", str(exc_type)), "message": scrub(str(exc)),
            "traceback": scrub("".join(traceback.format_exception(exc_type, exc, tb)))}


def sign(body_bytes, secret, ts=None):
    ts = str(int(time.time())) if ts is None else str(ts)
    sig = hmac.new(secret.encode("utf-8"), f"{ts}.".encode("utf-8") + body_bytes, hashlib.sha256).hexdigest()
    return {"Content-Type": "application/json", "X-PokeHub-Signature": f"t={ts},v1={sig}"}


def signature_of(p):
    """Same crash = same exception type + innermost frames (dedupe within one session)."""
    frames = re.findall(r'File "([^"]+)", line (\d+)', p.get("traceback", ""))[-3:]
    return hashlib.sha1(json.dumps([p.get("exception"), [(os.path.basename(f), l) for f, l in frames]]).encode()).hexdigest()


def send(p, url=None, secret=None, opener=None, timeout=5):
    """POST the report. Returns True if sent; never raises (offline users must not notice)."""
    url = WEBHOOK_URL if url is None else url; secret = WEBHOOK_SECRET if secret is None else secret
    if not url or not secret: return False
    try:
        key = signature_of(p)
        with _lock:
            if key in _sent: return False
            _sent.add(key)
        body = json.dumps(p, separators=(",", ":")).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=sign(body, secret), method="POST")
        with (opener or urllib.request.urlopen)(req, timeout=timeout) as resp: resp.read(256)
        return True
    except Exception:
        return False


def send_async(p, **kw):
    t = threading.Thread(target=send, args=(p,), kwargs=kw, daemon=True, name="crash-report"); t.start(); return t


def handle(exc_type, exc, tb):
    if issubclass(exc_type, (KeyboardInterrupt, SystemExit)): return
    try: send_async(payload(exc_type, exc, tb))
    except Exception: pass
    try:
        text = report_text(exc_type, exc, tb); path = write_log(text)
    except Exception:
        return
    try:
        if _ui: _ui(text, path)
    except Exception:
        pass


def install(root=None, ui=None):
    """Hook sys / threading / Tk callback exceptions."""
    global _ui
    if ui: _ui = ui
    sys.excepthook = handle
    threading.excepthook = lambda a: handle(a.exc_type, a.exc_value, a.exc_traceback)
    if root is not None:
        root.report_callback_exception = lambda et, ev, tb: handle(et, ev, tb)
