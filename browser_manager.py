import threading, time, io
from playwright.sync_api import sync_playwright

class BrowserManager:
    """One isolated Chromium session per task. Preview is periodically refreshed JPEG."""
    def __init__(self):
        self.lock = threading.RLock()
        self.sessions = {}
    def run(self, task_id, url, action, wait_seconds):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            with self.lock:
                self.sessions[task_id] = {"browser": browser, "page": page, "stop": False}
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if action == "scroll":
                    page.evaluate("window.scrollBy(0, Math.min(500, document.body.scrollHeight))")
                elif action == "wait":
                    page.wait_for_timeout(wait_seconds * 1000)
                elif action == "screenshot":
                    pass
                page.wait_for_timeout(1000)
                with self.lock:
                    stopped = self.sessions.get(task_id, {}).get("stop", False)
                if not stopped:
                    page.screenshot(type="jpeg", quality=70)
            finally:
                with self.lock:
                    self.sessions.pop(task_id, None)
                context.close()
                browser.close()
    def screenshot(self, task_id):
        with self.lock:
            item = self.sessions.get(task_id)
            if not item:
                return None
            try:
                return item["page"].screenshot(type="jpeg", quality=65, timeout=3000)
            except Exception:
                return None
    def stop(self, task_id):
        with self.lock:
            item = self.sessions.get(task_id)
            if item:
                item["stop"] = True
                try:
                    item["browser"].close()
                except Exception:
                    pass
    def session_ids(self):
        with self.lock:
            return list(self.sessions.keys())
