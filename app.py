import os, threading, time, uuid, socket, ipaddress
from urllib.parse import urlparse
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import init_db, get_db
from browser_manager import BrowserManager

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploy")
init_db()
manager = BrowserManager()

ADMIN_USER = os.environ.get("ADMIN_USERNAME", os.environ.get("ADMIN_USER", "admin")).strip()
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH")
if not ADMIN_PASSWORD_HASH:
    ADMIN_PASSWORD_HASH = generate_password_hash(os.environ.get("ADMIN_PASSWORD", "ChangeMe123!"))

def logged_in():
    return session.get("logged_in") is True

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not logged_in():
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def safe_public_url(raw):
    """Allow only public HTTP(S) destinations; block local/private and metadata addresses."""
    try:
        p = urlparse(raw.strip())
        if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
            return False
        host = p.hostname.lower()
        if host in ("localhost",) or host.endswith((".localhost", ".local", ".internal")):
            return False
        try:
            ip = ipaddress.ip_address(host)
            return ip.is_global
        except ValueError:
            pass
        infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80), type=socket.SOCK_STREAM)
        return bool(infos) and all(ipaddress.ip_address(x[4][0]).is_global for x in infos)
    except Exception:
        return False

@app.route("/")
def index():
    return redirect(url_for("dashboard") if logged_in() else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == ADMIN_USER and check_password_hash(ADMIN_PASSWORD_HASH, password):
            session.clear()
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("লগইন তথ্য সঠিক নয়।", "error")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    websites = db.execute("SELECT * FROM websites ORDER BY id DESC").fetchall()
    tasks = db.execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT 8").fetchall()
    stats = {
        "websites": db.execute("SELECT COUNT(*) FROM websites").fetchone()[0],
        "running": db.execute("SELECT COUNT(*) FROM tasks WHERE status='running'").fetchone()[0],
        "completed": db.execute("SELECT COUNT(*) FROM tasks WHERE status='completed'").fetchone()[0],
        "failed": db.execute("SELECT COUNT(*) FROM tasks WHERE status='failed'").fetchone()[0],
    }
    return render_template("dashboard.html", websites=websites, tasks=tasks, stats=stats)

@app.route("/websites", methods=["GET", "POST"])
@login_required
def websites():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        url = request.form.get("url", "").strip()
        if not name or not safe_public_url(url):
            flash("নাম দিন এবং একটি বৈধ Public HTTP/HTTPS URL ব্যবহার করুন।", "error")
        else:
            db.execute("INSERT INTO websites(name,url) VALUES(?,?)", (name, url))
            db.commit()
            flash("ওয়েবসাইট যোগ হয়েছে।", "success")
        return redirect(url_for("websites"))
    rows = db.execute("SELECT * FROM websites ORDER BY id DESC").fetchall()
    return render_template("websites.html", websites=rows)

@app.post("/websites/<int:website_id>/delete")
@login_required
def delete_website(website_id):
    db = get_db()
    db.execute("DELETE FROM websites WHERE id=?", (website_id,))
    db.commit()
    flash("ওয়েবসাইট মুছে ফেলা হয়েছে।", "success")
    return redirect(url_for("websites"))

@app.route("/automation", methods=["GET", "POST"])
@login_required
def automation():
    db = get_db()
    if request.method == "POST":
        website_id = request.form.get("website_id", type=int)
        action = request.form.get("action", "open")
        wait_seconds = request.form.get("wait_seconds", type=int, default=2)
        selector = request.form.get("selector", "").strip()
        site = db.execute("SELECT * FROM websites WHERE id=?", (website_id,)).fetchone()
        if not site:
            flash("আগে Website Manager-এ একটি সাইট যোগ করুন।", "error")
        elif action not in ("open", "scroll", "screenshot", "wait"):
            flash("এই Action অনুমোদিত নয়।", "error")
        else:
            task_id = str(uuid.uuid4())[:8]
            db.execute("INSERT INTO tasks(task_id,website_id,action,status,details) VALUES(?,?,?,?,?)",
                       (task_id, website_id, action, "queued", f"wait={max(0,min(wait_seconds,20))}; selector={selector[:120]}"))
            db.commit()
            threading.Thread(target=run_task, args=(task_id, site["url"], action, max(0,min(wait_seconds,20))), daemon=True).start()
            flash("Automation Task শুরু করার অনুরোধ পাঠানো হয়েছে।", "success")
        return redirect(url_for("automation"))
    sites = db.execute("SELECT * FROM websites ORDER BY name").fetchall()
    tasks = db.execute("SELECT t.*,w.name AS website_name FROM tasks t LEFT JOIN websites w ON w.id=t.website_id ORDER BY t.created_at DESC LIMIT 30").fetchall()
    return render_template("automation.html", websites=sites, tasks=tasks)

def run_task(task_id, url, action, wait_seconds):
    db = get_db()
    try:
        db.execute("UPDATE tasks SET status='running' WHERE task_id=?", (task_id,))
        db.commit()
        manager.run(task_id, url, action, wait_seconds)
        db.execute("UPDATE tasks SET status='completed', finished_at=CURRENT_TIMESTAMP WHERE task_id=?", (task_id,))
    except Exception as exc:
        db.execute("UPDATE tasks SET status='failed', error=?, finished_at=CURRENT_TIMESTAMP WHERE task_id=?", (str(exc)[:500], task_id))
    db.commit()

@app.route("/live")
@login_required
def live():
    return render_template("live_browser.html", sessions=manager.session_ids())

@app.get("/live/<task_id>.jpg")
@login_required
def live_image(task_id):
    data = manager.screenshot(task_id)
    if not data:
        return ("No live preview yet", 404)
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})

@app.post("/tasks/<task_id>/stop")
@login_required
def stop_task(task_id):
    manager.stop(task_id)
    db = get_db()
    db.execute("UPDATE tasks SET status='stopped', finished_at=CURRENT_TIMESTAMP WHERE task_id=? AND status IN ('queued','running')", (task_id,))
    db.commit()
    flash("Stop অনুরোধ পাঠানো হয়েছে।", "success")
    return redirect(request.referrer or url_for("automation"))

@app.route("/proxy", methods=["GET", "POST"])
@login_required
def proxy():
    db = get_db()
    if request.method == "POST":
        # Proxy credentials are deliberately stored only as a disabled configuration record.
        # Connect a proxy only in an authorized test environment after reviewing policy.
        name = request.form.get("name", "").strip()
        kind = request.form.get("kind", "")
        host = request.form.get("host", "").strip()
        port = request.form.get("port", "").strip()
        if kind not in ("HTTP", "HTTPS", "SOCKS5") or not name or not host or not port.isdigit() or not 1 <= int(port) <= 65535:
            flash("Proxy তথ্য সঠিকভাবে দিন।", "error")
        else:
            db.execute("INSERT INTO proxies(name,kind,host,port,username) VALUES(?,?,?,?,?)",
                       (name, kind, host, int(port), request.form.get("username","")[:100]))
            db.commit()
            flash("Proxy profile সংরক্ষিত হয়েছে। এই Starter সংস্করণে এটি Browser-এ প্রয়োগ করা হয় না।", "success")
        return redirect(url_for("proxy"))
    proxies = db.execute("SELECT * FROM proxies ORDER BY id DESC").fetchall()
    return render_template("proxy.html", proxies=proxies)

@app.route("/history")
@login_required
def history():
    db = get_db()
    tasks = db.execute("SELECT t.*,w.name AS website_name FROM tasks t LEFT JOIN websites w ON w.id=t.website_id ORDER BY t.created_at DESC").fetchall()
    return render_template("history.html", tasks=tasks)

@app.post("/proxies/<int:proxy_id>/delete")
@login_required
def delete_proxy(proxy_id):
    db = get_db()
    db.execute("DELETE FROM proxies WHERE id=?", (proxy_id,))
    db.commit()
    return redirect(url_for("proxy"))

@app.errorhandler(413)
def too_large(_):
    return "Upload too large", 413

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)), debug=False)
