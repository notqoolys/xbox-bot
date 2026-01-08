import os
import json
import threading
import time
import random
from collections import deque

import requests
import webview

CONFIG_FILE = "config.json"


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    else:
        cfg = {"webhook": "", "length": "4", "threads": 1, "theme": "green"}

    # normalize types
    try:
        cfg["length"] = str(int(float(cfg.get("length", 4))))
    except Exception:
        cfg["length"] = "4"

    try:
        cfg["threads"] = int(float(cfg.get("threads", 1)))
    except Exception:
        cfg["threads"] = 1

    cfg.setdefault("webhook", "")
    cfg.setdefault("theme", "green")
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


class API:
    def __init__(self):
        self.running = False
        self.checked = 0
        self.available = 0
        self.start_time = 0.0
        self.cfg = load_config()

        self._lock = threading.Lock()
        self._log = deque(maxlen=400)  # last 400 log lines

    # ---------- UI ↔ CONFIG ----------
    def get_config(self):
        return self.cfg

    def set_length(self, v):
        v = int(v)
        if v < 1:
            v = 1
        if v > 15:
            v = 15
        self.cfg["length"] = str(v)
        save_config(self.cfg)
        self._push_log(f"Set characters to {v}")
        return self.cfg

    def set_threads(self, v):
        v = int(v)
        if v < 1:
            v = 1
        if v > 200:
            v = 200
        self.cfg["threads"] = v
        save_config(self.cfg)
        self._push_log(f"Set threads to {v}")
        return self.cfg

    # ---------- ENGINE ----------
    def start_engine(self):
        if self.running:
            return {"ok": True, "running": True}

        self.running = True
        self.start_time = time.time()
        self._push_log("Engine started")

        # spawn workers
        n = int(self.cfg.get("threads", 1))
        for i in range(n):
            t = threading.Thread(target=self._worker, args=(i,), daemon=True)
            t.start()

        return {"ok": True, "running": True}

    def stop_engine(self):
        if not self.running:
            return {"ok": True, "running": False}
        self.running = False
        self._push_log("Engine stopped")
        return {"ok": True, "running": False}

    def get_stats(self):
        elapsed = max(time.time() - self.start_time, 1.0)
        with self._lock:
            checked = self.checked
            available = self.available
        cpm = int((checked / elapsed) * 60)
        return {"checked": checked, "available": available, "cpm": cpm, "running": self.running}

    def get_log(self):
        # return newest at bottom in UI
        return {"lines": list(self._log)}

    # ---------- internals ----------
    def _push_log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self._log.append(f"[{ts}] {msg}")

    def _generate_name(self, length: int) -> str:
        chars = "abcdefghijklmnopqrstuvwxyz0123456789"
        return "".join(random.choice(chars) for _ in range(length))

    def _worker(self, worker_id: int):
        session = requests.Session()

        while self.running:
            length = int(self.cfg.get("length", "4"))
            name = self._generate_name(length)

            try:
                # NOTE: this is just your original idea. If you have a better endpoint/logic,
                # we can swap it later.
                r = session.get(f"https://xboxgamertag.com/search/{name}", timeout=8)
                text = r.text.lower()

                with self._lock:
                    self.checked += 1

                # Heuristic (site wording may change)
                if "doesn't exist" in text or "does not exist" in text:
                    with self._lock:
                        self.available += 1
                    with open("Available_Tags.txt", "a", encoding="utf-8") as f:
                        f.write(name + "\n")
                    self._push_log(f"AVAILABLE: {name}")
                else:
                    # reduce spam logs: only log every so often
                    if random.random() < 0.03:
                        self._push_log(f"Checked: {name}")

            except Exception as e:
                self._push_log(f"Worker {worker_id} error: {type(e).__name__}")
                time.sleep(0.5)


def resolve_ui_path() -> str:
    """
    Supports BOTH layouts:
    A) ui/index.html
    B) index.html in same folder as start.py
    """
    base = os.path.dirname(os.path.abspath(__file__))
    p1 = os.path.join(base, "ui", "index.html")
    p2 = os.path.join(base, "index.html")

    if os.path.exists(p1):
        return p1
    return p2


api = API()

if __name__ == "__main__":
    ui_path = resolve_ui_path()
    webview.create_window("GT-FINDER PRO", ui_path, width=1100, height=720, js_api=api)
    webview.start()
