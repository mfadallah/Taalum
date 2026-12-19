import json
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import date
from functools import wraps

from dotenv import load_dotenv

load_dotenv()  # must run before any os.getenv call

from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, session, url_for, g)
from openai import OpenAI
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "taalum.db")
UPLOAD_ROOT = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "docx", "txt"}
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
DAILY_LIMIT = int(os.getenv("AI_DAILY_LIMIT", "60"))  # AI calls per user per day

taalum = Flask(__name__)
taalum.secret_key = os.getenv("SECRET_KEY", "dev-only-change-me")
taalum.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
os.makedirs(UPLOAD_ROOT, exist_ok=True)

# ---------------------------------------------------------------- text / i18n
SUBJECTS = {
    "math": ("Mathematics", "الرياضيات"),
    "physics": ("Physics", "الفيزياء"),
    "chemistry": ("Chemistry", "الكيمياء"),
    "biology": ("Biology", "الأحياء"),
    "english": ("English", "اللغة الإنجليزية"),
    "arabic": ("Arabic", "اللغة العربية"),
    "islamic": ("Islamic Studies", "التربية الإسلامية"),
    "social": ("Social Studies", "الدراسات الاجتماعية"),
    "computer": ("Computer Science", "الحاسوب"),
}

STRINGS = {
    "en": {
        "app": "Taalum", "tagline": "Your AI study partner for students in Qatar",
        "intro": "Ask questions, get curriculum-aligned notes, and practise with flashcards and quizzes in English or Arabic.",
        "theme_light": "Light mode", "theme_dark": "Dark mode", "nav_study": "Study", "nav_saved": "Saved", "nav_progress": "Progress", "nav_settings": "Settings",
        "login": "Log in", "signup": "Sign up", "logout": "Log out",
        "ask_title": "Ask AI anything", "ask_ph": "Type a school question...", "ask_btn": "Ask",
        "tools_title": "Study tools", "subject": "Subject", "topic": "Topic",
        "topic_ph": "e.g. Quadratic equations", "material": "Use an uploaded file (optional)",
        "none": "None", "count": "Items", "notes": "Notes", "flashcards": "Flashcards", "quiz": "Quiz",
        "working": "Working...", "save": "Save", "saved_ok": "Saved!",
        "flip_hint": "Click a card to flip it.", "check": "Check answers", "score": "Score",
        "upload_title": "Upload study material", "upload_btn": "Upload",
        "upload_hint": "PDF, DOCX and TXT files can be used for notes, flashcards and quizzes. Images are stored but not read.",
        "saved_title": "Saved items", "saved_empty": "Nothing saved yet.", "delete": "Delete",
        "progress_title": "Your progress", "attempts": "Quiz attempts", "by_subject": "By subject",
        "recent": "Recent quizzes", "focus": "Focus next", "date": "Date",
        "progress_empty": "Take a quiz to start tracking your progress.",
        "settings_title": "Settings", "update": "Update", "name": "Name", "username": "Username",
        "email": "Email", "password": "Password", "confirm": "Confirm password", "grade": "Grade",
        "curriculum": "Curriculum", "language": "Language",
        "have_account": "Already have an account?", "no_account": "New here?",
        "f_signup_ok": "Account created. Please log in.", "f_login_ok": "Welcome back!",
        "f_bad_login": "Incorrect email or password.", "f_pw_mismatch": "Passwords do not match.",
        "f_pw_short": "Password must be at least 6 characters.", "f_fields": "Please fill in all fields correctly.",
        "f_exists": "Email or username already exists.", "f_logout": "You have been logged out.",
        "f_uploaded": "File(s) uploaded.", "f_bad_type": "Invalid file type.", "f_no_file": "No file selected.",
        "f_settings": "Settings updated.", "f_login_required": "Please log in first.",
        "e_quota": "Daily AI limit reached. Try again tomorrow.", "e_ai": "The AI service is unavailable. Please try again.",
        "e_input": "Please enter a topic or choose a file.", "error": "Something went wrong.",
    },
    "ar": {
        "app": "تعلّم", "tagline": "شريكك الذكي في الدراسة لطلاب قطر",
        "intro": "اسأل، واحصل على ملخصات متوافقة مع المنهج، وتدرّب بالبطاقات والاختبارات بالعربية أو الإنجليزية.",
        "theme_light": "الوضع الفاتح", "theme_dark": "الوضع الداكن", "nav_study": "الدراسة", "nav_saved": "المحفوظات", "nav_progress": "التقدم", "nav_settings": "الإعدادات",
        "login": "تسجيل الدخول", "signup": "إنشاء حساب", "logout": "تسجيل الخروج",
        "ask_title": "اسأل الذكاء الاصطناعي", "ask_ph": "اكتب سؤالك الدراسي...", "ask_btn": "اسأل",
        "tools_title": "أدوات الدراسة", "subject": "المادة", "topic": "الموضوع",
        "topic_ph": "مثال: المعادلات التربيعية", "material": "استخدم ملفاً مرفوعاً (اختياري)",
        "none": "بدون", "count": "العدد", "notes": "ملخص", "flashcards": "بطاقات", "quiz": "اختبار",
        "working": "جارٍ العمل...", "save": "حفظ", "saved_ok": "تم الحفظ!",
        "flip_hint": "اضغط على البطاقة لقلبها.", "check": "تحقق من الإجابات", "score": "النتيجة",
        "upload_title": "رفع المواد الدراسية", "upload_btn": "رفع",
        "upload_hint": "يمكن استخدام ملفات PDF وDOCX وTXT في الملخصات والبطاقات والاختبارات. الصور تُحفظ ولا تُقرأ.",
        "saved_title": "العناصر المحفوظة", "saved_empty": "لا يوجد شيء محفوظ بعد.", "delete": "حذف",
        "progress_title": "تقدمك", "attempts": "محاولات الاختبار", "by_subject": "حسب المادة",
        "recent": "الاختبارات الأخيرة", "focus": "ركّز بعد ذلك على", "date": "التاريخ",
        "progress_empty": "أجرِ اختباراً لبدء تتبع تقدمك.",
        "settings_title": "الإعدادات", "update": "تحديث", "name": "الاسم", "username": "اسم المستخدم",
        "email": "البريد الإلكتروني", "password": "كلمة المرور", "confirm": "تأكيد كلمة المرور", "grade": "الصف",
        "curriculum": "المنهج", "language": "اللغة",
        "have_account": "لديك حساب بالفعل؟", "no_account": "مستخدم جديد؟",
        "f_signup_ok": "تم إنشاء الحساب. يرجى تسجيل الدخول.", "f_login_ok": "مرحباً بعودتك!",
        "f_bad_login": "البريد الإلكتروني أو كلمة المرور غير صحيحة.", "f_pw_mismatch": "كلمتا المرور غير متطابقتين.",
        "f_pw_short": "يجب أن تتكون كلمة المرور من 6 أحرف على الأقل.", "f_fields": "يرجى تعبئة جميع الحقول بشكل صحيح.",
        "f_exists": "البريد الإلكتروني أو اسم المستخدم مستخدم بالفعل.", "f_logout": "تم تسجيل خروجك.",
        "f_uploaded": "تم رفع الملف(ات).", "f_bad_type": "نوع الملف غير مدعوم.", "f_no_file": "لم يتم اختيار ملف.",
        "f_settings": "تم تحديث الإعدادات.", "f_login_required": "يرجى تسجيل الدخول أولاً.",
        "e_quota": "تم بلوغ الحد اليومي للذكاء الاصطناعي. حاول غداً.", "e_ai": "خدمة الذكاء الاصطناعي غير متاحة. حاول مرة أخرى.",
        "e_input": "يرجى إدخال موضوع أو اختيار ملف.", "error": "حدث خطأ ما.",
    },
}
CURRICULA = ["Qatar SEC", "IGCSE / A-Level", "American", "IB", "Other"]


def norm_lang(value):
    value = (value or "").strip().lower()
    return "ar" if value.startswith("ar") or value.startswith("ع") else "en"


def get_lang():
    user = current_user()
    return norm_lang(user["language"]) if user else session.get("lang", "en")


def t(key):
    return STRINGS[get_lang()].get(key, key)


def subject_label(key):
    names = SUBJECTS.get(key)
    return names[1 if get_lang() == "ar" else 0] if names else key


# ------------------------------------------------------------------- database
def query(sql, args=(), one=False, commit=False):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, args)
        if commit:
            conn.commit()
            return cur.lastrowid
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS Users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                grade INTEGER, curriculum TEXT, language TEXT
            );
            CREATE TABLE IF NOT EXISTS Saved (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL, kind TEXT NOT NULL,
                title TEXT NOT NULL, content TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS Progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL, subject TEXT NOT NULL, topic TEXT,
                score INTEGER NOT NULL, total INTEGER NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()


init_db()


# ----------------------------------------------------------------------- auth
def current_user():
    if "user" not in g:
        uid = session.get("user_id")
        g.user = query("SELECT * FROM Users WHERE id = ?", (uid,), one=True) if uid else None
    return g.user


def login_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if not current_user():
            flash(t("f_login_required"))
            return redirect(url_for("login"))
        return view(*a, **kw)
    return wrapper


def api_login_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if not current_user():
            return jsonify(error=t("f_login_required")), 401
        return view(*a, **kw)
    return wrapper


@taalum.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not sent or sent != session.get("csrf"):
            abort(400)


@taalum.context_processor
def inject():
    session.setdefault("csrf", secrets.token_hex(16))
    return dict(t=t, lang=get_lang(), user=current_user(), subject_label=subject_label,
                csrf_token=session["csrf"], SUBJECTS=SUBJECTS, CURRICULA=CURRICULA)


def parse_grade(value):
    try:
        grade = int(value)
    except (TypeError, ValueError):
        return None
    return grade if 10 <= grade <= 12 else None


@taalum.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        f = request.form
        name, username = f.get("name", "").strip(), f.get("username", "").strip()
        email, password = f.get("email", "").strip().lower(), f.get("password", "")
        grade, curriculum = parse_grade(f.get("grade")), f.get("curriculum", "Qatar SEC")
        language = norm_lang(f.get("language"))
        if not (name and username and "@" in email and grade and curriculum in CURRICULA):
            flash(t("f_fields"))
        elif password != f.get("confirm_password", ""):
            flash(t("f_pw_mismatch"))
        elif len(password) < 6:
            flash(t("f_pw_short"))
        else:
            try:
                query("INSERT INTO Users (name, username, email, password, grade, curriculum, language) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (name, username, email, generate_password_hash(password), grade, curriculum, language),
                      commit=True)
                session["lang"] = language
                flash(t("f_signup_ok"))
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash(t("f_exists"))
        return redirect(url_for("signup"))
    return render_template("signup.html")


@taalum.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        row = query("SELECT * FROM Users WHERE email = ?", (email,), one=True)
        if row and check_password_hash(row["password"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = row["id"]
            g.pop("user", None)
            flash(STRINGS[norm_lang(row["language"])]["f_login_ok"])
            return redirect(url_for("dashboard"))
        flash(t("f_bad_login"))
        return redirect(url_for("login"))
    return render_template("login.html")


@taalum.route("/logout")
def logout():
    lang = get_lang()
    session.clear()
    session["lang"] = lang
    flash(STRINGS[lang]["f_logout"])
    return redirect(url_for("dashboard"))


@taalum.route("/lang/<code>")
def set_lang(code):
    code = norm_lang(code)
    session["lang"] = code
    user = current_user()
    if user:
        query("UPDATE Users SET language = ? WHERE id = ?", (code, user["id"]), commit=True)
    back = request.referrer or ""
    return redirect(back if back.startswith(request.host_url) else url_for("dashboard"))


# ---------------------------------------------------------------------- pages
def user_files(uid):
    folder = os.path.join(UPLOAD_ROOT, str(uid))
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


@taalum.route("/")
def dashboard():
    user = current_user()
    return render_template("dashboard.html", files=user_files(user["id"]) if user else [])


@taalum.route("/upload", methods=["POST"])
@login_required
def upload_file():
    files = [f for f in request.files.getlist("file") if f and f.filename]
    if not files:
        flash(t("f_no_file"))
    elif not all("." in f.filename and f.filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS for f in files):
        flash(t("f_bad_type"))
    else:
        folder = os.path.join(UPLOAD_ROOT, str(current_user()["id"]))
        os.makedirs(folder, exist_ok=True)
        for f in files:
            name = secure_filename(f.filename)
            if name:
                f.save(os.path.join(folder, name))
        flash(t("f_uploaded"))
    return redirect(url_for("dashboard"))


@taalum.route("/saved")
@login_required
def saved():
    rows = query("SELECT * FROM Saved WHERE user_id = ? ORDER BY id DESC", (current_user()["id"],))
    items = [dict(id=r["id"], kind=r["kind"], title=r["title"], created=r["created"][:10],
                  content=json.loads(r["content"])) for r in rows]
    return render_template("saved.html", items=items)


@taalum.route("/saved/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_saved(item_id):
    query("DELETE FROM Saved WHERE id = ? AND user_id = ?", (item_id, current_user()["id"]), commit=True)
    return redirect(url_for("saved"))


@taalum.route("/progress")
@login_required
def progress():
    uid = current_user()["id"]
    recent = query("SELECT subject, topic, score, total, created FROM Progress "
                   "WHERE user_id = ? ORDER BY id DESC LIMIT 15", (uid,))
    stats = query("SELECT subject, COUNT(*) AS n, ROUND(SUM(score) * 100.0 / SUM(total)) AS pct "
                  "FROM Progress WHERE user_id = ? GROUP BY subject ORDER BY pct ASC", (uid,))
    return render_template("progress.html", recent=recent, stats=stats, focus=stats[0] if stats else None)


@taalum.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        f = request.form
        name, grade = f.get("name", "").strip(), parse_grade(f.get("grade"))
        curriculum = f.get("curriculum", "")
        if name and grade and curriculum in CURRICULA:
            language = norm_lang(f.get("language"))
            query("UPDATE Users SET name=?, grade=?, curriculum=?, language=? WHERE id=?",
                  (name, grade, curriculum, language, current_user()["id"]), commit=True)
            session["lang"] = language
            g.pop("user", None)
            flash(t("f_settings"))
        else:
            flash(t("f_fields"))
        return redirect(url_for("settings"))
    return render_template("settings.html")


# ------------------------------------------------------------------------ AI
_client = None
_usage = {}


def get_client():
    global _client
    if _client is None:
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set in .env")
        _client = OpenAI(api_key=key)
    return _client


def ai_text(system, prompt, json_mode=False, tokens=900):
    """Returns (text, None) or (None, error_response)."""
    key = (current_user()["id"], date.today().isoformat())
    if _usage.get(key, 0) >= DAILY_LIMIT:
        return None, (jsonify(error=t("e_quota")), 429)
    _usage[key] = _usage.get(key, 0) + 1
    kwargs = dict(model=MODEL, temperature=0.5, max_tokens=tokens,
                  messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        return get_client().chat.completions.create(**kwargs).choices[0].message.content.strip(), None
    except Exception:
        taalum.logger.exception("AI request failed")
        return None, (jsonify(error=t("e_ai")), 502)


def system_prompt():
    user = current_user()
    language = "Arabic" if get_lang() == "ar" else "English"
    return (f"You are Taalum, a study assistant for a grade {user['grade'] or 11} student in Qatar "
            f"following the {user['curriculum'] or 'Qatar SEC'} curriculum. Always answer in {language}. "
            "Be accurate, clear and age-appropriate.")


def read_material(name):
    safe = secure_filename(name or "")
    path = os.path.join(UPLOAD_ROOT, str(current_user()["id"]), safe)
    if not safe or not os.path.isfile(path):
        return ""
    ext = safe.rsplit(".", 1)[-1].lower()
    try:
        if ext == "txt":
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        elif ext == "pdf":
            from pypdf import PdfReader
            text = "\n".join((p.extract_text() or "") for p in PdfReader(path).pages[:30])
        elif ext == "docx":
            import docx
            text = "\n".join(p.text for p in docx.Document(path).paragraphs)
        else:
            return ""
    except Exception:
        taalum.logger.exception("Could not read %s", safe)
        return ""
    return text[:6000]


def study_prompt(data):
    """Shared description of what to study. Returns None if nothing was given."""
    topic = (data.get("topic") or "").strip()[:200]
    material = read_material(data.get("material"))
    if not topic and not material:
        return None
    subject = SUBJECTS.get(data.get("subject"), ("", ""))[0]
    text = f"Subject: {subject}. Topic: {topic or 'see the material below'}."
    if material:
        text += f"\n\nBase your answer on this student material:\n\"\"\"\n{material}\n\"\"\""
    return text


def clamp_count(data, default=8):
    try:
        return max(3, min(15, int(data.get("count", default))))
    except (TypeError, ValueError):
        return default


def load_json(text):
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    except (TypeError, ValueError):
        return None


@taalum.route("/api/ask", methods=["POST"])
@api_login_required
def api_ask():
    question = ((request.get_json(silent=True) or {}).get("question") or "").strip()
    if not question or len(question) > 4000:
        return jsonify(error=t("e_input")), 400
    text, err = ai_text(system_prompt(), question, tokens=700)
    return err or jsonify(answer=text)


@taalum.route("/api/notes", methods=["POST"])
@api_login_required
def api_notes():
    data = request.get_json(silent=True) or {}
    base = study_prompt(data)
    if not base:
        return jsonify(error=t("e_input")), 400
    text, err = ai_text(system_prompt(), base + "\n\nWrite concise revision notes with short headings and "
                        "'-' bullet points. Include key definitions, formulas and one example.", tokens=1000)
    return err or jsonify(notes=text)


@taalum.route("/api/flashcards", methods=["POST"])
@api_login_required
def api_flashcards():
    data = request.get_json(silent=True) or {}
    base = study_prompt(data)
    if not base:
        return jsonify(error=t("e_input")), 400
    n = clamp_count(data)
    text, err = ai_text(system_prompt(), base + f"\n\nCreate {n} flashcards. Reply ONLY with JSON: "
                        '{"cards":[{"front":"question or term","back":"short answer"}]}',
                        json_mode=True, tokens=1200)
    if err:
        return err
    cards = (load_json(text) or {}).get("cards")
    cards = [c for c in cards if isinstance(c, dict) and isinstance(c.get("front"), str)
             and isinstance(c.get("back"), str)] if isinstance(cards, list) else []
    return jsonify(cards=cards[:n]) if cards else (jsonify(error=t("e_ai")), 502)


@taalum.route("/api/quiz", methods=["POST"])
@api_login_required
def api_quiz():
    data = request.get_json(silent=True) or {}
    base = study_prompt(data)
    if not base:
        return jsonify(error=t("e_input")), 400
    n = clamp_count(data, 5)
    text, err = ai_text(system_prompt(), base + f"\n\nCreate {n} multiple-choice questions with exactly 4 options. "
                        'Reply ONLY with JSON: {"questions":[{"question":"...","options":["a","b","c","d"],'
                        '"answer":0,"explanation":"..."}]} where "answer" is the index (0-3) of the correct option.',
                        json_mode=True, tokens=1800)
    if err:
        return err
    raw = (load_json(text) or {}).get("questions")
    good = []
    for q in raw if isinstance(raw, list) else []:
        opts = q.get("options") if isinstance(q, dict) else None
        if (isinstance(q.get("question"), str) and isinstance(opts, list) and len(opts) == 4
                and all(isinstance(o, str) for o in opts) and q.get("answer") in (0, 1, 2, 3)):
            good.append(dict(question=q["question"], options=opts, answer=q["answer"],
                             explanation=q.get("explanation") if isinstance(q.get("explanation"), str) else ""))
    return jsonify(questions=good[:n]) if good else (jsonify(error=t("e_ai")), 502)


@taalum.route("/api/save", methods=["POST"])
@api_login_required
def api_save():
    data = request.get_json(silent=True) or {}
    kind, content = data.get("kind"), data.get("content")
    valid = ((kind == "notes" and isinstance(content, str)) or
             (kind in ("flashcards", "quiz") and isinstance(content, list)))
    body = json.dumps(content, ensure_ascii=False) if valid else ""
    if not valid or len(body) > 60000:
        return jsonify(error=t("error")), 400
    query("INSERT INTO Saved (user_id, kind, title, content) VALUES (?, ?, ?, ?)",
          (current_user()["id"], kind, str(data.get("title") or kind)[:120], body), commit=True)
    return jsonify(ok=True)


@taalum.route("/api/progress", methods=["POST"])
@api_login_required
def api_progress():
    data = request.get_json(silent=True) or {}
    try:
        score, total = int(data.get("score")), int(data.get("total"))
    except (TypeError, ValueError):
        return jsonify(error=t("error")), 400
    if data.get("subject") not in SUBJECTS or not (0 <= score <= total <= 50) or total < 1:
        return jsonify(error=t("error")), 400
    query("INSERT INTO Progress (user_id, subject, topic, score, total) VALUES (?, ?, ?, ?, ?)",
          (current_user()["id"], data["subject"], str(data.get("topic") or "")[:200], score, total), commit=True)
    return jsonify(ok=True)


if __name__ == "__main__":
    taalum.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "1") == "1")
