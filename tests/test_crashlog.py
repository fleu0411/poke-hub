import json
import os, sys, urllib.parse
from pokehub import crashlog as CL


def test_scrub_windows_and_unix_paths():
    t = r'File "C:\Users\SomeName\AppData\Local\Temp\x.py", line 3' + "\n/home/somename/PokeHub/a.py C:/Users/SomeName/b"
    s = CL.scrub(t, user="SomeName", homedir=r"C:\Users\SomeName")
    assert "somename" not in s.lower() and r"C:\Users\<user>" in s and "/home/<user>/" in s or "<home>" in s


def test_report_and_log(tmp_path, monkeypatch):
    monkeypatch.setenv("POKEHUB_HOME", str(tmp_path))
    try: raise ValueError("boom")
    except ValueError: text = CL.report_text(*sys.exc_info())
    assert "PokeHub" in text and "ValueError: boom" in text and "Python:" in text and "OS:" in text
    p = CL.write_log(text); assert os.path.basename(p).startswith("crash_") and p.endswith(".log") and open(p).read() == text
    assert CL.write_log(text) != p


def test_issue_url_prefilled_and_truncated():
    text = "PokeHub 1.3.0\nOS: x\n" + "\n".join(f'  File "a.py", line {i}, in f{i}' for i in range(2000)) + "\nValueError: boom"
    url = CL.issue_url(text)
    assert url.startswith("https://github.com/fleu0411/poke-hub/issues/new?") and len(url) <= CL.MAX_URL
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert q["labels"] == ["crash"] and q["title"][0] == "Crash: ValueError: boom" and "ValueError: boom" in q["body"][0] and "trimmed" in q["body"][0]
    short = CL.issue_url("PokeHub\nKeyError: 'x'"); assert "KeyError" in urllib.parse.unquote_plus(short)


def test_handler_writes_and_calls_ui(tmp_path, monkeypatch):
    monkeypatch.setenv("POKEHUB_HOME", str(tmp_path)); seen = []
    monkeypatch.setattr(CL, "_ui", lambda t, p: seen.append(p))
    try: 1 / 0
    except ZeroDivisionError: CL.handle(*sys.exc_info())
    assert seen and os.path.isfile(seen[0])


def test_signature_header():
    import hmac, hashlib
    body = b'{"a":1}'; h = CL.sign(body, "sekret", ts=1700000000)
    exp = hmac.new(b"sekret", b"1700000000." + body, hashlib.sha256).hexdigest()
    assert h["X-PokeHub-Signature"] == f"t=1700000000,v1={exp}" and h["Content-Type"] == "application/json"


def test_payload_scrubbed_and_send(monkeypatch):
    home = os.path.expanduser("~")
    try: raise RuntimeError(f"cannot open {home}/secret.txt")
    except RuntimeError: p = CL.payload(*sys.exc_info())
    assert p["app"] == "PokeHub" and p["exception"] == "RuntimeError" and home not in p["message"] and home not in p["traceback"]
    assert set(p) == {"app", "version", "os", "python", "context", "exception", "message", "traceback"}
    got = {}
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return b"ok"
    def opener(req, timeout):
        got["req"], got["timeout"] = req, timeout; return R()
    CL._sent.clear()
    assert CL.send(p, url="https://example.invalid/hook", secret="s", opener=opener)
    r = got["req"]; assert r.get_method() == "POST" and got["timeout"] == 5 and r.get_header("X-pokehub-signature").startswith("t=")
    assert json.loads(r.data) == p
    assert not CL.send(p, url="https://example.invalid/hook", secret="s", opener=opener)      # deduped


def test_send_offline_and_unconfigured():
    CL._sent.clear()
    def boom(req, timeout): raise OSError("offline")
    assert CL.send({"exception": "X", "traceback": ""}, url="https://example.invalid", secret="s", opener=boom) is False
    assert CL.send({"exception": "Y", "traceback": ""}, url="", secret="") is False
