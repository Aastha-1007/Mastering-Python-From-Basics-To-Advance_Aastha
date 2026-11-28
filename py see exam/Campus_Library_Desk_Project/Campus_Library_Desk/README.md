# Campus Library Desk

A simple, Python-first full-stack library management project built with **Flask**, **SQLite**, HTML and CSS.

## Features covered from the assignment (points 1–6)

1. **Login and session**
   - One landing page with two separate login boxes: Student and Librarian.
   - Students create their own Student ID and password through registration.
   - Passwords are stored as secure password hashes.
   - Incorrect login details show an error. Three failed attempts block that login role for 5 minutes.
   - Protected dashboards and logout/session clearing.

2. **Book catalogue**
   - Shows Book ID, title, author and copies available.
   - A book with zero available copies is shown as **Not available**.

3. **Issuing books**
   - Students can borrow a book only when a copy is available.
   - Maximum of 3 active books per student.
   - The same book cannot be borrowed twice by the same student while it is still active.
   - Due date is automatically set to 7 days after issue date.

4. **Returning books and fine**
   - Students enter the return date when returning a book.
   - Fine = ₹2 per late day, capped at ₹50 per book.
   - Returned books are shown in a separate history section.

5. **Dashboards**
   - Student dashboard: current books, overdue status, catalogue, return history.
   - Librarian dashboard: all active issues with student name and due date, overdue status, inventory management and student count.

6. **Code quality**
   - Python logic is in `app.py`.
   - HTML pages are separated in `templates/`.
   - Styling is in `static/style.css`.
   - SQLite database is created automatically on first run.

## Requirements

- Python 3.9 or newer
- pip

## Run locally (Windows)

1. Extract the ZIP file.
2. Open the extracted `Campus_Library_Desk` folder in VS Code.
3. Open Terminal in that folder.
4. (Recommended) Create a virtual environment:

   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

5. Install Flask:

   ```bash
   pip install -r requirements.txt
   ```

6. Start the application:

   ```bash
   python app.py
   ```

7. Open this address in your browser:

   `http://127.0.0.1:5000`

The `library.db` file is generated automatically in the project folder. It contains sample books and your registered student accounts.

## First librarian login

- Username: `librarian`
- Password: `Library@123`

Change this starter password before using the app beyond a local classroom demonstration. Student accounts are **not pre-created**: each student clicks **Create student account**, chooses their own Student ID and password, and then uses those details to log in.

## Main project structure

```text
Campus_Library_Desk/
│
├── app.py
├── requirements.txt
├── README.md
├── library.db             # generated automatically when app.py runs
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── student_dashboard.html
│   ├── librarian_dashboard.html
│   └── 404.html
│
└── static/
    └── style.css
```

## Useful points to explain in viva

- **Flask:** Python web framework that connects browser pages with Python routes.
- **SQLite:** Small database that stores users, books and borrowing records locally.
- **Session:** Remembers which user has logged in between page requests.
- **Password hashing:** Stores a protected password hash instead of plain text.
- **Route:** A URL handled by a Python function, such as `/student` or `/librarian`.
- **Jinja templates:** HTML pages that display data received from Python.
- **Fine calculation:** Late days × ₹2, with the result limited to ₹50.
