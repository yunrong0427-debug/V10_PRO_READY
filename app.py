from flask import Flask, render_template, request, redirect, session
import sqlite3
from functools import wraps

app = Flask(__name__)
app.secret_key = "V10_PRO_SECRET"


# ================= DB =================
def db():
    conn = sqlite3.connect("company.db")
    conn.row_factory = sqlite3.Row
    return conn


# ================= 權限系統 =================
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect("/")
        return f(*args, **kwargs)
    return wrapper


def role_required(roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if "user" not in session:
                return redirect("/")

            if session.get("role") not in roles:
                return "❌ 無權限"

            return f(*args, **kwargs)
        return wrapper
    return decorator


# ================= 初始化 DB =================
def init_db():
    conn = db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            id_number TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'staff',
            password_changed INTEGER DEFAULT 0
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS cash_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            income INTEGER,
            expense INTEGER,
            balance INTEGER
        )
    """)

    # 👇 建立 admin
    cur = conn.execute("SELECT * FROM users WHERE id_number=?", ("A123456789",))
    if not cur.fetchone():
        conn.execute("""
            INSERT INTO users(name, id_number, password, role, password_changed)
            VALUES(?,?,?,?,?)
        """, ("系統管理員", "A123456789", "123456", "admin", 1))

    conn.commit()
    conn.close()


init_db()


# ================= 登入 =================
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        id_number = request.form["username"]
        password = request.form["password"]

        conn = db()
        user = conn.execute(
            "SELECT * FROM users WHERE id_number=? AND password=?",
            (id_number, password)
        ).fetchone()
        conn.close()

        if user:
            session["user"] = user["id_number"]
            session["role"] = user["role"]

            if user["password_changed"] == 0:
                return redirect("/change_password")

            return redirect("/dashboard")

        return "登入失敗"

    return render_template("login.html")


# ================= 註冊 =================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        id_number = request.form["id_number"]

        conn = db()

        try:
            conn.execute("""
                INSERT INTO users(name, id_number, password, role, password_changed)
                VALUES(?,?,?,?,0)
            """, (name, id_number, "123456", "staff"))

            conn.commit()
        except:
            return "帳號已存在"

        conn.close()

        return "註冊成功，預設密碼 123456"

    return render_template("register.html")


# ================= 改密碼 =================
@app.route("/change_password", methods=["GET", "POST"])
def change_password():
    if "user" not in session:
        return redirect("/")

    if request.method == "POST":
        new_pw = request.form["password"]

        conn = db()
        conn.execute("""
            UPDATE users
            SET password=?, password_changed=1
            WHERE id_number=?
        """, (new_pw, session["user"]))
        conn.commit()
        conn.close()

        return redirect("/dashboard")

    return render_template("change_password.html")


# ================= Dashboard =================
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


# ================= 會計系統 =================
@app.route("/accounting")
@role_required(["admin", "accountant"])
def accounting():
    return render_template("accounting.html")


# ================= 現金日報表 =================
@app.route("/accounting/report", methods=["GET", "POST"])
@role_required(["admin", "accountant"])
def accounting_report():
    conn = db()

    if request.method == "POST":
        income = int(request.form["income"])
        expense = int(request.form["expense"])
        balance = 10000 + income - expense

        conn.execute("""
            INSERT INTO cash_log(date, income, expense, balance)
            VALUES(date('now'),?,?,?)
        """, (income, expense, balance))

        conn.commit()

    rows = conn.execute("SELECT * FROM cash_log ORDER BY id DESC").fetchall()
    conn.close()

    return render_template("daily_report.html", rows=rows)


# ================= 員工系統 =================
@app.route("/employee")
@role_required(["admin"])
def employee():
    return render_template("employee.html")


# ================= 登出 =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)