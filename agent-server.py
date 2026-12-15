# Local server for agent.html. Start it, then use the page at http://localhost:8765
# It reads and writes your notes and project folders for the page, and forwards web searches.
# Only your own computer can reach it.
# The vault folder is asked once and remembered in agent-config.json.
# To use another vault for one session: python agent-server.py "path to vault"
import json
import os
import re
import secrets
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "agent-config.json"
PORT = 8765
TOKEN = secrets.token_hex(16)
SKIP = {"Library", "Temp", "Logs", "obj", "Packages", "node_modules", "Builds", "Build", "UserSettings", "dist", "__pycache__", "venv", "coverage"}
PICKER = (
    "import sys, tkinter as tk\nfrom tkinter import filedialog\n"
    "r=tk.Tk();r.withdraw();r.attributes('-topmost',True)\n"
    "print(filedialog.askdirectory(title=sys.argv[1]))"
)


def stop(msg):
    print(msg)
    input("Press Enter to close.")
    sys.exit(1)


def choose_folder(title):
    try:
        out = subprocess.run([sys.executable, "-c", PICKER, title], capture_output=True, text=True, timeout=300)
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return input("%s\nPaste the full folder path here: " % title).strip().strip('"')


def find_vault():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    if os.environ.get("AGENT_VAULT"):
        return Path(os.environ["AGENT_VAULT"])
    try:
        saved = Path(json.loads(CONFIG.read_text(encoding="utf-8"))["vault"])
        if saved.is_dir():
            return saved
    except Exception:
        pass
    print("First start: choose the folder of your Obsidian vault (or any folder for your notes).")
    chosen = choose_folder("Choose your vault folder")
    if not chosen:
        stop("No folder chosen. Start the server again to retry.")
    CONFIG.write_text(json.dumps({"vault": chosen}), encoding="utf-8")
    return Path(chosen)


VAULT = find_vault()
if not VAULT.is_dir():
    stop("Vault folder not found: %s" % VAULT)
AGENT = VAULT / "Agent"
for d in ("Inbox", "People", "Projects", "Topics", "Log"):
    (AGENT / d).mkdir(parents=True, exist_ok=True)
roots = {"vault": AGENT}
IMG = {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
for k in ("intro", "think", "idle", "answer", "listening"):
    (HERE / "anim" / k).mkdir(parents=True, exist_ok=True)


def safe(rid, rel):
    base = roots[rid].resolve()
    p = (base / rel).resolve()
    if p != base and base not in p.parents:
        raise ValueError("path is outside the folder")
    return p


def add_root(path):
    p = Path(path)
    if not p.is_dir():
        raise ValueError("not a folder: %s" % path)
    rid = "p" + secrets.token_hex(4)
    roots[rid] = p
    return {"id": rid, "name": p.name}


def pick():
    try:
        out = subprocess.run([sys.executable, "-c", PICKER, "Choose a project folder"], capture_output=True, text=True, timeout=300)
    except Exception:
        return {"nopicker": True}
    if out.returncode != 0:
        return {"nopicker": True}
    path = out.stdout.strip()
    return add_root(path) if path else {"cancelled": True}


def do_fs(b):
    rid = b.get("root", "vault")
    if rid not in roots:
        raise ValueError("unknown folder")
    op, rel = b.get("op"), b.get("path", "")
    if op == "list":
        base, found = roots[rid], []
        exts, skip = tuple(b.get("exts", [".md"])), b.get("skip", False)
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if not d.startswith(".") and not (skip and d in SKIP)]
            for f in fn:
                if not f.startswith(".") and f.lower().endswith(exts):
                    found.append(os.path.relpath(os.path.join(dp, f), base).replace(os.sep, "/"))
            if len(found) > 2000:
                break
        return {"files": sorted(found)}
    p = safe(rid, rel)
    if op == "read":
        if not p.is_file():
            return {"text": None}
        with open(p, encoding="utf-8-sig", errors="replace", newline="") as f:
            return {"text": f.read()}
    if op == "write":
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(b["text"])
        return {"ok": True}
    raise ValueError("unknown operation")


WHY = {
    401: "ollama.com rejected the API key.",
    402: "Your Ollama account has no web search allowance left, or none yet.",
    429: "Too many searches. Wait a bit and try again.",
}


def wiki(b):
    lang = b.get("lang", "en")
    if not (lang.isalpha() and 2 <= len(lang) <= 3):
        lang = "en"
    params = urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": b["query"], "gsrlimit": 4,
        "prop": "extracts", "exintro": 1, "explaintext": 1, "exlimit": 4, "exchars": 600,
        "format": "json", "formatversion": 2,
    })
    req = urllib.request.Request(
        "https://%s.wikipedia.org/w/api.php?%s" % (lang, params),
        headers={"User-Agent": "agent-server/1.0 (personal local tool)"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    results = [
        {
            "title": p["title"],
            "url": "https://%s.wikipedia.org/wiki/%s" % (lang, urllib.parse.quote(p["title"].replace(" ", "_"))),
            "content": p.get("extract", ""),
        }
        for p in pages
    ]
    return {"results": results, "source": "wikipedia"}


def search(b):
    key = b.get("key", "").strip()
    if key:
        body = json.dumps({"query": b["query"], "max_results": b.get("max_results", 5)}).encode()
        req = urllib.request.Request(
            "https://ollama.com/api/web_search",
            data=body,
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "agent-server/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.loads(r.read())
            out["source"] = "ollama"
            return out
        except urllib.error.HTTPError as e:
            if e.code not in WHY:
                raise
            out = wiki(b)
            out["note"] = WHY[e.code]
            return out
    return wiki(b)


def natkey(s):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", s)]


def anim_list():
    base = HERE / "anim"
    cfg = {}
    f = base / "settings.json"
    if f.is_file():
        try:
            cfg = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            cfg = {}
    out = {}
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        if not d.is_dir() or not re.fullmatch(r"[\w\- ]+", d.name):
            continue
        files = sorted((x for x in d.iterdir() if x.suffix.lower() in IMG), key=lambda x: natkey(x.name))
        if files:
            entry = cfg.get(d.name, {})
            entry = dict(entry) if isinstance(entry, dict) else {}
            entry["frames"] = ["/anim/%s/%s" % (urllib.parse.quote(d.name), urllib.parse.quote(x.name)) for x in files]
            out[d.name] = entry
    return {"anims": out}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def host_ok(self):
        return self.headers.get("Host", "") in ("localhost:%d" % PORT, "127.0.0.1:%d" % PORT)

    def reply(self, code, data, ctype="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.host_ok() and self.path in ("/", "/index.html"):
            page = (HERE / "agent.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
            self.reply(200, page.encode("utf-8"), "text/html")
        elif self.host_ok() and self.path.split("?")[0] == "/api/anim":
            self.reply(200, anim_list())
        elif self.host_ok() and self.path.startswith("/anim/"):
            parts = urllib.parse.unquote(self.path.split("?")[0]).split("/")
            f = None
            if len(parts) == 4 and re.fullmatch(r"[\w\- ]+", parts[2]) and Path(parts[3]).suffix.lower() in IMG:
                f = HERE / "anim" / parts[2] / parts[3]
            if f is not None and f.is_file():
                self.reply(200, f.read_bytes(), IMG[f.suffix.lower()])
            else:
                self.reply(404, {"error": "not found"})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.host_ok() or self.headers.get("X-Token") != TOKEN or (
            origin and origin not in ("http://localhost:%d" % PORT, "http://127.0.0.1:%d" % PORT)
        ):
            return self.reply(403, {"error": "not allowed"})
        try:
            b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/api/cfg":
                out = {"vault": str(VAULT)}
            elif self.path == "/api/fs":
                out = do_fs(b)
            elif self.path == "/api/pick":
                out = pick()
            elif self.path == "/api/root":
                out = add_root(b["path"])
            elif self.path == "/api/search":
                out = search(b)
            elif self.path == "/api/open":
                p = safe("vault", b["path"])
                if p.suffix.lower() not in (".md", ".txt") or not p.is_file():
                    raise ValueError("only existing notes can be opened")
                if sys.platform.startswith("win"):
                    os.startfile(str(p))
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(p)])
                else:
                    subprocess.Popen(["xdg-open", str(p)])
                out = {"ok": True}
            else:
                return self.reply(404, {"error": "not found"})
            self.reply(200, out)
        except urllib.error.HTTPError as e:
            why = {
                401: "ollama.com rejected the API key.",
                402: "Your Ollama account has no web search allowance left, or none yet.",
                429: "Too many searches. Wait a bit and try again.",
            }.get(e.code, "ollama.com answered %d." % e.code)
            self.reply(e.code, {"error": why})
        except Exception as e:
            self.reply(400, {"error": str(e)})


try:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
except OSError:
    print("The agent server is already running. Opening the page.")
    if not os.environ.get("AGENT_NOBROWSER"):
        webbrowser.open("http://localhost:%d" % PORT)
    sys.exit(0)
url = "http://localhost:%d" % PORT
print("Agent server is running. Vault: %s" % VAULT)
print("Open %s in Chrome or Edge. Leave this window open." % url)
if not os.environ.get("AGENT_NOBROWSER"):
    webbrowser.open(url)
server.serve_forever()
