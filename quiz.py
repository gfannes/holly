"""Run with python3 quiz.py. No external services or installs required."""

import argparse
import base64
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import threading
import time
from urllib.parse import urlsplit
import game

ROOT = Path(__file__).resolve().parent
HOST_KEY = secrets.token_urlsafe(24)
MUTEX = threading.Lock()


class Store:
    def __init__(self, path, url):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.url = url
        self.db.executescript(
            """
        CREATE TABLE IF NOT EXISTS data(id TEXT PRIMARY KEY, body TEXT);
        CREATE TABLE IF NOT EXISTS images(id TEXT PRIMARY KEY, mime TEXT, data BLOB);
        """
        )
        book = self.get("book")
        if book and book["deck"]["names"] == [
            "Alex",
            "Bo",
            "Charlie",
            "Dani",
            "Eli",
            "Host",
        ]:
            book["deck"]["names"] = game.FAMILY.copy()
            book["revision"] += 1
            with self.db:
                self.put("book", book)
        if not book:
            self.put("book", dict(deck=game.starter(), games=[], revision=0))
            self.db.commit()

    def get(self, key):
        row = self.db.execute("SELECT body FROM data WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key, data):
        self.db.execute(
            "INSERT OR REPLACE INTO data VALUES(?,?)", (key, json.dumps(data))
        )

    def request(self, b, local=False):
        with MUTEX:
            now = time.time_ns() // 1000000
            admin = local and secrets.compare_digest(str(b.get("key", "")), HOST_KEY)
            op = b.get("op", "poll")
            room = b.get("room", "")
            if not room:
                game.check(admin, "Open the host link printed in the terminal")
                with self.db:
                    return self.library(b, op)
            game.check(re.fullmatch("[0-9a-f]{12}", room), "Invalid room")
            s = self.get(room)
            game.check(s, "Unknown room")
            if game.expire(s, now):
                with self.db:
                    self.put(room, s)
            with self.db:
                token = b.get("token")
                p = next((k for k, v in s["tokens"].items() if v == token), None)
                if op == "join":
                    seat = b["seat"]
                    game.check(
                        seat in game.PLAYERS and p is None and seat not in s["tokens"],
                        "Seat taken",
                    )
                    game.nickname(s, seat, b.get("nickname"))
                    p = seat
                    token = s["tokens"][p] = secrets.token_urlsafe(24)
                elif op == "nickname":
                    game.check(p is not None, "Claim your seat first")
                    game.nickname(s, p, b.get("nickname"))
                elif op in ("lock", "draft"):
                    if admin and "5" in s["active"]:
                        p = "5"
                    game.check(
                        p is not None and b["turn"] == s["turn"], "Question changed"
                    )
                    game.check(
                        op == "draft" or b["value"] is not None, "Enter an answer"
                    )
                    game.submit(s, p, b["value"], now, op == "lock")
                elif op != "poll":
                    game.check(admin, "Host only")
                    self.control(s, b, op, now)
                if op != "poll":
                    self.put(room, s)
                # The laptop and the optional host phone share one playing seat.
                if admin and "5" in s["active"]:
                    p = "5"
                v = game.view(s, p, now)
                if op == "join":
                    v["token"] = token
                if admin:
                    v.update(
                        upcoming=game.upcoming(s),
                        scores=s["scores"],
                        done=list(s["answers"]),
                        comebackSeats=s.get("comebackSeats", []),
                        reserves=s["reserve"].copy(),
                        url=self.url + "?room=" + room,
                        pending=len(s["pending"]),
                        hostToken=s["tokens"]["5"],
                    )
                    if s["pending"]:
                        m = s["pending"][0]
                        q = s["deck"]["questions"][m["i"]]
                        v["mark"] = dict(
                            i=m["i"], q=q, texts=[r["text"] for r in m["rows"]]
                        )
                    if s["snapshot"]:
                        v["snapshot"] = s["snapshot"]
                    if s["practice"]:
                        v["comparison"] = s["comparison"]
                return v

    def library(self, b, op):
        book = self.get("book")
        if op == "upload":
            match = re.fullmatch(
                r"data:(image/(?:jpeg|png|webp));base64,(.+)", b["image"]
            )
            game.check(match, "Use JPEG, PNG or WebP")
            data = base64.b64decode(match[2], validate=True)
            key = hashlib.sha256(data).hexdigest()
            self.db.execute(
                "INSERT OR IGNORE INTO images VALUES(?,?,?)", (key, match[1], data)
            )
            return dict(image="/images/" + key)
        if op in ("save", "create"):
            game.check(
                book["revision"] == b["revision"],
                "Deck changed in another tab. Reload first.",
            )
            if op == "save":
                game.validate(b["deck"])
                book["deck"] = b["deck"]
                book["revision"] += 1
            else:
                d = book["deck"]
                if b["practice"] and "only" in b:
                    d = {**d, "questions": [d["questions"][b["only"]]]}
                qs = d["questions"]
                game.check(qs, "Add a question first")
                ready = False
                for q in qs:
                    if q["preplay"]:
                        game.check(
                            q["prior"] is not None or b["practice"],
                            "Finish preplay before starting",
                        )
                        ready |= q["prior"] is not None
                    if q["kind"] == "ghost":
                        game.check(
                            ready or b["practice"],
                            "Add and preplay an earlier question first",
                        )
                room = secrets.token_hex(6)
                s = game.session(d, b["practice"])
                s["tokens"]["5"] = secrets.token_urlsafe(24)
                self.put(room, s)
                book["games"].insert(
                    0,
                    dict(
                        room=room,
                        practice=s["practice"],
                        date=time.strftime("%d %b %Y · %H:%M"),
                    ),
                )
            self.put("book", book)
        return dict(**book, defaults=game.DEFAULTS)

    def control(self, s, b, op, now):
        game.check(b["turn"] == s["turn"], "Refresh the controller")
        if op == "start":
            game.start(s, now)
        elif op == "simulate":
            game.simulate(s, now)
        elif op == "mark":
            game.mark(s, b["i"], b["grades"])
        elif op == "release":
            game.check(b["seat"] in game.PLAYERS)
            s["tokens"].pop(b["seat"], None)
            s.get("nicknames", {}).pop(b["seat"], None)
        elif op == "reveal":
            game.check(
                not s["pending"]
                and s["phase"] == "review"
                and s["i"] + 1 == len(s["deck"]["questions"]),
                "Finish questions and grading first",
            )
            s["phase"] = "final"
        else:
            raise ValueError("Unknown action")


class Handler(BaseHTTPRequestHandler):
    def send(self, data, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript"),
            "/style.css": ("style.css", "text/css"),
            "/qr.js": ("qr.js", "text/javascript"),
        }
        if path in files:
            name, mime = files[path]
            return self.send((ROOT / "static" / name).read_bytes(), mime)
        if re.fullmatch("/images/[0-9a-f]{64}", path):
            with MUTEX:
                row = self.server.store.db.execute(
                    "SELECT data,mime FROM images WHERE id=?", (path[8:],)
                ).fetchone()
            if row:
                return self.send(*row)
        self.send_error(404)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            game.check(
                self.path == "/api"
                and self.headers.get_content_type() == "application/json"
                and 0 < n <= 16_000_000,
                "Invalid request or image too large",
            )
            data = json.loads(self.rfile.read(n))
            game.check(isinstance(data, dict))
            reply = self.server.store.request(
                data, self.client_address[0] == "127.0.0.1"
            )
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as e:
            self.send(json.dumps(dict(error=str(e))).encode(), "application/json", 400)
            return
        self.send(json.dumps(reply).encode(), "application/json")

    def log_message(self, *args):
        pass


def lan():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--ip",
        type=ipaddress.IPv4Address,
        default=lan(),
        help="LAN address to show on QR codes",
    )
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=str(ROOT / "quiz.sqlite3"))
    args = parser.parse_args()
    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    server.store = Store(args.db, f"http://{args.ip}:{args.port}/")
    print(
        f"Private host link  http://127.0.0.1:{args.port}/#host={HOST_KEY}", flush=True
    )
    print(f"Phone network address  {server.store.url}", flush=True)
    server.serve_forever()
