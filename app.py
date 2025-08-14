import os
import sqlite3
import string
import random
from datetime import datetime
from flask import Flask, request, redirect, render_template, url_for, abort, flash

# Try to import qrcode (optional dependency for QR generation)
try:
    import qrcode
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

# ----------------- Flask App Setup -----------------
app = Flask(__name__)
app.secret_key = "replace-this-with-a-random-secret"  # Needed for flash messages

# Database and QR directory paths
DB_PATH = "short.db"
QR_DIR = os.path.join("static", "qr")
os.makedirs(QR_DIR, exist_ok=True)

# ----------------- Database Functions -----------------
def get_db():
    """Return a SQLite connection with Row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create the URLs table if it doesn't exist."""
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS urls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                short_code TEXT NOT NULL UNIQUE,
                long_url TEXT NOT NULL,
                clicks INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
init_db()

# ----------------- Helper Functions -----------------
ALLOWED_CHARS = string.ascii_letters + string.digits + "-_"

def generate_short_code(length=6):
    """Generate a random short code."""
    return "".join(random.choice(ALLOWED_CHARS) for _ in range(length))

def is_code_valid(code: str) -> bool:
    """Check if custom code meets requirements."""
    return 3 <= len(code) <= 20 and all(c in ALLOWED_CHARS for c in code)

def code_exists(code: str) -> bool:
    """Check if a short code already exists in DB."""
    with get_db() as conn:
        cur = conn.execute("SELECT 1 FROM urls WHERE short_code = ?", (code,))
        return cur.fetchone() is not None

def unique_code():
    """Generate a unique short code."""
    while True:
        c = generate_short_code()
        if not code_exists(c):
            return c

def normalize_url(u: str) -> str:
    """Ensure the URL has a valid scheme."""
    u = (u or "").strip()
    if not u:
        return ""
    if not u.startswith(("http://", "https://")):
        u = "http://" + u
    return u

def save_qr(short_url: str, code: str) -> str | None:
    """Generate a QR image for the short URL."""
    if not QR_AVAILABLE:
        return None
    img = qrcode.make(short_url)
    path = os.path.join(QR_DIR, f"{code}.png")
    img.save(path)
    return f"qr/{code}.png"  # relative path from /static

def get_recent(limit: int = 10):
    """Fetch recent shortened URLs."""
    with get_db() as conn:
        cur = conn.execute(
            "SELECT short_code, long_url, clicks, created_at FROM urls ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        return cur.fetchall()

# ----------------- Routes -----------------
@app.route("/", methods=["GET", "POST"])
def index():
    short_url = None
    qr_path = None
    generated_code = None

    if request.method == "POST":
        long_url = normalize_url(request.form.get("long_url", ""))
        custom_code = (request.form.get("custom_code") or "").strip()

        if not long_url:
            flash("Please enter a URL.", "error")
            return render_template("index.html", recent=get_recent())

        # Use custom code if provided and valid
        if custom_code:
            if not is_code_valid(custom_code):
                flash("Custom code must be 3–20 characters, letters/numbers/-_.", "error")
                return render_template("index.html", recent=get_recent())
            if code_exists(custom_code):
                flash("That custom code is already taken. Try another.", "error")
                return render_template("index.html", recent=get_recent())
            code = custom_code
        else:
            code = unique_code()

        # Save to database
        with get_db() as conn:
            conn.execute(
                "INSERT INTO urls (short_code, long_url, clicks, created_at) VALUES (?, ?, 0, ?)",
                (code, long_url, datetime.utcnow().isoformat())
            )

        generated_code = code
        short_url = request.host_url.rstrip("/") + "/" + code

        # Generate QR if available
        qr_rel_path = save_qr(short_url, code)
        if qr_rel_path:
            qr_path = url_for("static", filename=qr_rel_path)

    return render_template("index.html", short_url=short_url, qr_path=qr_path, code=generated_code, recent=get_recent())

@app.route("/<short_code>")
def go(short_code):
    """Redirect to the original URL for a given short code."""
    with get_db() as conn:
        cur = conn.execute("SELECT long_url FROM urls WHERE short_code = ?", (short_code,))
        row = cur.fetchone()
        if not row:
            return render_template("404.html"), 404

        conn.execute("UPDATE urls SET clicks = clicks + 1 WHERE short_code = ?", (short_code,))
    return redirect(row["long_url"])

@app.route("/api/<short_code>")
def api_info(short_code):
    """Return JSON info for a short code."""
    with get_db() as conn:
        cur = conn.execute("SELECT short_code, long_url, clicks, created_at FROM urls WHERE short_code = ?", (short_code,))
        row = cur.fetchone()
        if not row:
            abort(404)
    return {
        "short_code": row["short_code"],
        "short_url": request.host_url.rstrip("/") + "/" + row["short_code"],
        "long_url": row["long_url"],
        "clicks": row["clicks"],
        "created_at": row["created_at"],
    }

# ----------------- Main -----------------
if __name__ == "__main__":
    app.run(debug=True)
