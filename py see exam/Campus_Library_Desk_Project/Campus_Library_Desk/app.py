from datetime import date, timedelta, datetime
from functools import wraps
from pathlib import Path
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "library.db"

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"
MAX_LOGIN_ATTEMPTS = 3
FINE_PER_DAY = 2
MAX_FINE = 50
MAX_BOOKS_PER_STUDENT = 3


def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('student', 'librarian'))
        );
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            total_copies INTEGER NOT NULL DEFAULT 1,
            available_copies INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            issue_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            return_date TEXT,
            fine REAL NOT NULL DEFAULT 0,
            FOREIGN KEY(student_id) REFERENCES users(id),
            FOREIGN KEY(book_id) REFERENCES books(id)
        );
        """)
        librarian = db.execute(
            "SELECT id FROM users WHERE username = ?", ("librarian",)
        ).fetchone()
        if not librarian:
            db.execute(
                "INSERT INTO users (username, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
                ("librarian", "Library Administrator",
                 generate_password_hash("Library@123"), "librarian")
            )
        count = db.execute("SELECT COUNT(*) AS total FROM books").fetchone()["total"]
        if count == 0:
            starter_books = [
                ("Python Programming", "Reema Thareja", 5),
                ("Let Us C", "Yashavant Kanetkar", 4),
                ("Clean Code", "Robert C. Martin", 3),
                ("Introduction to Algorithms", "Thomas H. Cormen", 2),
                ("The Alchemist", "Paulo Coelho", 4),
                ("Wings of Fire", "A. P. J. Abdul Kalam", 3),
                ("Database System Concepts", "Abraham Silberschatz", 3),
                ("Learning Flask", "Miguel Grinberg", 2),
                ("Artificial Intelligence", "Stuart Russell", 2),
                ("The Design of Everyday Things", "Don Norman", 2),
            ]
            db.executemany(
                "INSERT INTO books (title, author, total_copies, available_copies) VALUES (?, ?, ?, ?)",
                [(title, author, copies, copies) for title, author, copies in starter_books]
            )


def login_required(role=None):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("home"))
            if role and session.get("role") != role:
                flash("You do not have permission to open that page.", "error")
                return redirect(url_for("home"))
            return view_function(*args, **kwargs)
        return wrapped
    return decorator


@app.context_processor
def add_template_values():
    return {"today": date.today().isoformat()}


@app.route("/")
def home():
    if session.get("role") == "student":
        return redirect(url_for("student_dashboard"))
    if session.get("role") == "librarian":
        return redirect(url_for("librarian_dashboard"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        if not username or not full_name or not password:
            flash("Please fill in every field.", "error")
        elif len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
        elif password != confirm_password:
            flash("The passwords do not match.", "error")
        else:
            try:
                with get_db() as db:
                    db.execute(
                        "INSERT INTO users (username, full_name, password_hash, role) VALUES (?, ?, ?, 'student')",
                        (username, full_name, generate_password_hash(password))
                    )
                flash("Student account created. You can now log in.", "success")
                return redirect(url_for("home"))
            except sqlite3.IntegrityError:
                flash("That student ID is already registered. Please choose another.", "error")
    return render_template("register.html")


@app.route("/login/<role>", methods=["POST"])
def login(role):
    if role not in ("student", "librarian"):
        return redirect(url_for("home"))

    attempts_key = f"{role}_login_attempts"
    locked_key = f"{role}_locked_until"
    locked_until = session.get(locked_key)
    if locked_until and datetime.now().timestamp() < locked_until:
        flash("Login is temporarily blocked after 3 failed attempts. Please try again in 5 minutes.", "error")
        return redirect(url_for("home"))
    if locked_until:
        session.pop(locked_key, None)
        session[attempts_key] = 0

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ? AND role = ?", (username, role)
        ).fetchone()

    if user and check_password_hash(user["password_hash"], password):
        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]
        return redirect(url_for("student_dashboard" if role == "student" else "librarian_dashboard"))

    attempts = session.get(attempts_key, 0) + 1
    session[attempts_key] = attempts
    remaining = MAX_LOGIN_ATTEMPTS - attempts
    if remaining <= 0:
        session[locked_key] = datetime.now().timestamp() + 300
        flash("3 incorrect attempts. Login is blocked for 5 minutes.", "error")
    else:
        flash(f"Incorrect {role} ID or password. {remaining} attempt(s) remaining.", "error")
    return redirect(url_for("home"))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("home"))


@app.route("/student")
@login_required("student")
def student_dashboard():
    with get_db() as db:
        active = db.execute("""
            SELECT loans.*, books.title, books.author
            FROM loans JOIN books ON books.id = loans.book_id
            WHERE loans.student_id = ? AND loans.return_date IS NULL
            ORDER BY loans.issue_date DESC
        """, (session["user_id"],)).fetchall()
        returned = db.execute("""
            SELECT loans.*, books.title, books.author
            FROM loans JOIN books ON books.id = loans.book_id
            WHERE loans.student_id = ? AND loans.return_date IS NOT NULL
            ORDER BY loans.return_date DESC
        """, (session["user_id"],)).fetchall()
        books = db.execute("SELECT * FROM books ORDER BY title").fetchall()
    today_date = date.today()
    overdue_count = sum(1 for loan in active if date.fromisoformat(loan["due_date"]) < today_date)
    return render_template("student_dashboard.html", active=active, returned=returned,
                           books=books, overdue_count=overdue_count,
                           active_count=len(active), max_books=MAX_BOOKS_PER_STUDENT)


@app.route("/student/issue/<int:book_id>", methods=["POST"])
@login_required("student")
def issue_book(book_id):
    with get_db() as db:
        book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        active_count = db.execute(
            "SELECT COUNT(*) AS total FROM loans WHERE student_id = ? AND return_date IS NULL",
            (session["user_id"],)
        ).fetchone()["total"]
        duplicate = db.execute(
            "SELECT id FROM loans WHERE student_id = ? AND book_id = ? AND return_date IS NULL",
            (session["user_id"], book_id)
        ).fetchone()
        if not book:
            flash("Book not found.", "error")
        elif book["available_copies"] < 1:
            flash("This book is currently not available.", "error")
        elif duplicate:
            flash("You already have an active issue for this book.", "warning")
        elif active_count >= MAX_BOOKS_PER_STUDENT:
            flash("You can borrow a maximum of 3 books at a time.", "warning")
        else:
            issue_date = date.today()
            due_date = issue_date + timedelta(days=3)
            db.execute(
                "INSERT INTO loans (student_id, book_id, issue_date, due_date) VALUES (?, ?, ?, ?)",
                (session["user_id"], book_id, issue_date.isoformat(), due_date.isoformat())
            )
            db.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,))
            flash(f"'{book['title']}' issued successfully. Due date: {due_date.strftime('%d %b %Y')}.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/student/return/<int:loan_id>", methods=["POST"])
@login_required("student")
def return_book(loan_id):
    return_date_text = request.form.get("return_date", date.today().isoformat())
    try:
        return_date = date.fromisoformat(return_date_text)
    except ValueError:
        flash("Please enter a valid return date.", "error")
        return redirect(url_for("student_dashboard"))
    if return_date > date.today():
        flash("Return date cannot be in the future.", "error")
        return redirect(url_for("student_dashboard"))

    with get_db() as db:
        loan = db.execute("""
            SELECT loans.*, books.title FROM loans JOIN books ON books.id = loans.book_id
            WHERE loans.id = ? AND loans.student_id = ? AND loans.return_date IS NULL
        """, (loan_id, session["user_id"])).fetchone()
        if not loan:
            flash("Active book issue not found.", "error")
        elif return_date < date.fromisoformat(loan["issue_date"]):
            flash("Return date cannot be before the issue date.", "error")
        else:
            late_days = max(0, (return_date - date.fromisoformat(loan["due_date"])).days)
            fine = min(late_days * FINE_PER_DAY, MAX_FINE)
            db.execute("UPDATE loans SET return_date = ?, fine = ? WHERE id = ?",
                       (return_date.isoformat(), fine, loan_id))
            db.execute("UPDATE books SET available_copies = available_copies + 1 WHERE id = ?",
                       (loan["book_id"],))
            flash(f"'{loan['title']}' returned. Late days: {late_days}. Fine: ₹{fine:.0f}.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/librarian")
@login_required("librarian")
def librarian_dashboard():
    with get_db() as db:
        issued = db.execute("""
            SELECT loans.*, books.title, books.author, users.full_name, users.username
            FROM loans
            JOIN books ON books.id = loans.book_id
            JOIN users ON users.id = loans.student_id
            WHERE loans.return_date IS NULL
            ORDER BY loans.due_date
        """).fetchall()
        books = db.execute("SELECT * FROM books ORDER BY title").fetchall()
        students = db.execute("SELECT COUNT(*) AS total FROM users WHERE role='student'").fetchone()["total"]
        total_loans = db.execute("SELECT COUNT(*) AS total FROM loans").fetchone()["total"]
    overdue = sum(1 for loan in issued if date.fromisoformat(loan["due_date"]) < date.today())
    return render_template("librarian_dashboard.html", issued=issued, books=books,
                           students=students, total_loans=total_loans, overdue=overdue)


@app.route("/librarian/books/add", methods=["POST"])
@login_required("librarian")
def add_book():
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    try:
        copies = int(request.form.get("copies", "1"))
    except ValueError:
        copies = 0
    if not title or not author or copies < 1:
        flash("Enter a title, author, and at least one copy.", "error")
    else:
        with get_db() as db:
            db.execute(
                "INSERT INTO books (title, author, total_copies, available_copies) VALUES (?, ?, ?, ?)",
                (title, author, copies, copies)
            )
        flash("Book added to the catalogue.", "success")
    return redirect(url_for("librarian_dashboard"))


@app.route("/librarian/books/<int:book_id>/update", methods=["POST"])
@login_required("librarian")
def update_book(book_id):
    try:
        new_total = int(request.form.get("total_copies", "0"))
    except ValueError:
        new_total = 0
    with get_db() as db:
        book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not book or new_total < 1 or new_total < (book["total_copies"] - book["available_copies"]):
            flash("Invalid copy count. It cannot be lower than the number currently issued.", "error")
        else:
            issued_count = book["total_copies"] - book["available_copies"]
            db.execute("UPDATE books SET total_copies = ?, available_copies = ? WHERE id = ?",
                       (new_total, new_total - issued_count, book_id))
            flash("Book copies updated.", "success")
    return redirect(url_for("librarian_dashboard"))


@app.route("/librarian/books/<int:book_id>/delete", methods=["POST"])
@login_required("librarian")
def delete_book(book_id):
    with get_db() as db:
        book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        has_history = db.execute("SELECT id FROM loans WHERE book_id = ? LIMIT 1", (book_id,)).fetchone()
        if not book:
            flash("Book not found.", "error")
        elif has_history:
            flash("This book has loan history and cannot be deleted. Set its copies to the required amount instead.", "warning")
        else:
            db.execute("DELETE FROM books WHERE id = ?", (book_id,))
            flash("Book removed from catalogue.", "success")
    return redirect(url_for("librarian_dashboard"))


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
