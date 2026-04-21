# Import Flask core components for web routing, templates, request handling, and HTTP utilities
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
# Import datetime for timestamps and timedelta for calculating due dates
from datetime import datetime, timedelta
# Import sqlite3 for lightweight local database operations
import sqlite3
# Import os to access environment variables for configuration
import os
# Import smtplib to send emails via the SMTP protocol
import smtplib
# Import threading to send emails in background threads without blocking the main request
import threading
# Import MIMEText to create plain-text or HTML email body parts
from email.mime.text import MIMEText
# Import MIMEMultipart to combine multiple MIME parts into a single email (e.g. HTML + attachments)
from email.mime.multipart import MIMEMultipart

# Create the Flask application instance; __name__ tells Flask where to find templates and static files
app = Flask(__name__)
# Set the secret key used to cryptographically sign session cookies and flash messages
app.secret_key = 'library_secret_key_2024'

# Define the filename/path for the SQLite database file
DB_PATH = 'library.db'

# ── EMAIL CONFIGURATION ──────────────────────────────────────────────────────
# Set these via environment variables OR edit the defaults directly here.
# For Gmail: enable "App Passwords" at myaccount.google.com/apppasswords
# then use your Gmail address and the 16-char App Password below.

# Dictionary holding all SMTP email settings, falling back to hardcoded defaults if env vars are absent
EMAIL_CONFIG = {
    # SMTP server hostname; defaults to Gmail's outgoing mail server
    'SMTP_HOST':     os.environ.get('SMTP_HOST',     'smtp.gmail.com'),
    # SMTP port as integer; 587 is the standard port for TLS/STARTTLS
    'SMTP_PORT':     int(os.environ.get('SMTP_PORT', 587)),
    # Gmail address (or other SMTP login) used to authenticate and send emails
    'SMTP_USER':     os.environ.get('SMTP_USER',     'krishna.katiyar.official@gmail.com'),
    # App Password generated from Google Account security settings (not your normal Gmail password)
    'SMTP_PASSWORD': os.environ.get('SMTP_PASSWORD', 'dret totb dgov wgiw'),
    # Display name that appears in the "From" field of sent emails
    'FROM_NAME':     os.environ.get('FROM_NAME',     'Bibliotheca Library'),
    # Feature flag; reads EMAIL_ENABLED env var, defaults to True so emails are sent unless explicitly disabled
    'ENABLED':       os.environ.get('EMAIL_ENABLED',  'true').lower() == 'true',
}


def send_email(to_address: str, subject: str, html_body: str):
    """Send an HTML email in a background thread (non-blocking)."""
    # Abort immediately if the email feature is disabled in config
    if not EMAIL_CONFIG['ENABLED']:
        return
    # Abort if either SMTP credential is missing to avoid authentication errors
    if not EMAIL_CONFIG['SMTP_USER'] or not EMAIL_CONFIG['SMTP_PASSWORD']:
        print("[Email] SMTP credentials not configured — skipping email.")
        return

    # Define the inner function that will run inside a background thread
    def _send():
        # Wrap everything in try/except so a failed email never crashes the app
        try:
            # Create a multipart email container that supports both plain text and HTML parts
            msg = MIMEMultipart('alternative')
            # Set the email subject line
            msg['Subject'] = subject
            # Set the From header combining the display name and the SMTP login address
            msg['From']    = f"{EMAIL_CONFIG['FROM_NAME']} <{EMAIL_CONFIG['SMTP_USER']}>"
            # Set the recipient address
            msg['To']      = to_address
            # Attach the HTML body as an HTML MIME part so email clients render it as formatted HTML
            msg.attach(MIMEText(html_body, 'html'))

            # Open an SMTP connection to the configured host and port using a context manager
            with smtplib.SMTP(EMAIL_CONFIG['SMTP_HOST'], EMAIL_CONFIG['SMTP_PORT']) as server:
                # Send the EHLO command to identify this client to the SMTP server
                server.ehlo()
                # Upgrade the plaintext connection to encrypted TLS (required before login)
                server.starttls()
                # Authenticate with the SMTP server using the configured credentials
                server.login(EMAIL_CONFIG['SMTP_USER'], EMAIL_CONFIG['SMTP_PASSWORD'])
                # Actually transmit the email from sender to recipient
                server.sendmail(EMAIL_CONFIG['SMTP_USER'], to_address, msg.as_string())
            # Log success to the console for debugging purposes
            print(f"[Email] Sent '{subject}' to {to_address}")
        except Exception as e:
            # Log any failure (network issue, bad credentials, etc.) without raising
            print(f"[Email] Failed to send to {to_address}: {e}")

    # Spin up a daemon thread so the email sends in the background;
    # daemon=True means it won't prevent the process from exiting
    threading.Thread(target=_send, daemon=True).start()


# ── EMAIL TEMPLATES ──────────────────────────────────────────────────────────

def _base_email(title: str, body_html: str) -> str:
    # Return a full HTML email document as a string using an f-string for variable injection
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  /* Light parchment background for the full email viewport */
  body {{ font-family: Georgia, serif; background: #f5f0e8; margin: 0; padding: 20px; }}
  /* Centered container capping width for readability */
  .wrapper {{ max-width: 580px; margin: 0 auto; }}
  /* Dark header bar with gold brand text */
  .header {{ background: #1a1209; color: #c9a84c; padding: 28px 32px; border-radius: 4px 4px 0 0; }}
  .header h1 {{ margin: 0; font-size: 1.5rem; letter-spacing: 0.02em; }}
  /* Muted subtitle beneath the brand name */
  .header p  {{ margin: 6px 0 0; font-size: 0.8rem; color: rgba(201,168,76,0.6); letter-spacing: 0.1em; text-transform: uppercase; }}
  /* Cream body area with a thin border connecting to the header */
  .body {{ background: #fdfaf4; padding: 32px; border: 1px solid #d4c9b0; border-top: none; }}
  .body h2 {{ color: #1a1209; font-size: 1.2rem; margin: 0 0 16px; }}
  /* Highlighted info box with a gold left accent bar */
  .detail-box {{ background: #ede5d0; border-left: 4px solid #c9a84c; padding: 16px 20px; border-radius: 0 3px 3px 0; margin: 20px 0; }}
  /* Full-width table for key-value book/member details */
  table.details {{ width: 100%; border-collapse: collapse; }}
  table.details td {{ padding: 8px 4px; border-bottom: 1px solid rgba(201,168,76,0.2); font-size: 0.9rem; vertical-align: top; }}
  /* Remove the bottom border from the last row to avoid a double line */
  table.details tr:last-child td {{ border-bottom: none; }}
  /* Left column: muted label styling */
  .lbl {{ color: #7a6e5e; font-weight: 600; width: 40%; }}
  /* Right column: dark value text */
  .val {{ color: #1a1209; }}
  /* Generic note/banner styles shared by both warning and success variants */
  .note {{ padding: 12px 16px; border-radius: 0 3px 3px 0; margin: 16px 0; font-size: 0.88rem; }}
  /* Red-tinted warning banner for overdue returns */
  .note-warn  {{ background: rgba(184,76,43,0.08);  border-left: 4px solid #b84c2b; color: #b84c2b; }}
  /* Green-tinted success banner for on-time returns */
  .note-ok    {{ background: rgba(45,90,61,0.08);   border-left: 4px solid #2d5a3d; color: #2d5a3d; }}
  /* Small centered footer with a top divider */
  .footer {{ text-align: center; font-size: 0.72rem; color: #7a6e5e; padding: 16px; border-top: 1px solid #d4c9b0; background: #fdfaf4; border-radius: 0 0 4px 4px; }}
  /* Body paragraph baseline: comfortable line-height and warm brown text */
  p {{ line-height: 1.7; color: #3a3020; font-size: 0.9rem; margin: 12px 0; }}
</style>
</head>
<body>
<div class="wrapper">
  <!-- Dark branded header with library emoji and name -->
  <div class="header">
    <h1>&#128218; Bibliotheca</h1>
    <p>Library Management System</p>
  </div>
  <!-- Main content area: accepts injected title and body HTML -->
  <div class="body">
    <h2>{title}</h2>
    {body_html}
  </div>
  <!-- Footer disclaimer discouraging replies to this automated sender -->
  <div class="footer">Automated message from Bibliotheca &mdash; please do not reply.</div>
</div>
</body>
</html>"""


def email_welcome(member_name, member_id, email, phone, joined_on):
    # Build the HTML body for the welcome email with a membership details table
    body = f"""
    <p>Welcome to <strong>Bibliotheca</strong>, {member_name}! Your membership has been activated.</p>
    <div class="detail-box">
      <table class="details">
        <!-- Member ID styled in monospace gold to stand out as an identifier -->
        <tr><td class="lbl">Member ID</td><td class="val" style="font-family:monospace;font-weight:700;color:#c9a84c">{member_id}</td></tr>
        <tr><td class="lbl">Name</td><td class="val">{member_name}</td></tr>
        <tr><td class="lbl">Email</td><td class="val">{email}</td></tr>
        <!-- Show an em dash if no phone was provided -->
        <tr><td class="lbl">Phone</td><td class="val">{phone or '&mdash;'}</td></tr>
        <tr><td class="lbl">Joined On</td><td class="val">{joined_on}</td></tr>
      </table>
    </div>
    <p>Keep your <strong>Member ID ({member_id})</strong> handy &mdash; you will need it whenever you borrow books.
    Visit the library to explore our collection and start reading today!</p>"""
    # Wrap the body in the shared base template with a celebratory subject title
    return _base_email("Membership Confirmed &#127881;", body)


def email_book_issued(member_name, book_title, author, issued_on, due_date, member_id, days):
    # Build the HTML body for the book-issued confirmation email
    body = f"""
    <p>Hi <strong>{member_name}</strong>, a book has been issued to your account.</p>
    <div class="detail-box">
      <table class="details">
        <tr><td class="lbl">Book</td><td class="val"><strong>{book_title}</strong></td></tr>
        <tr><td class="lbl">Author</td><td class="val">{author}</td></tr>
        <!-- Monospace font for the ID so digit widths are uniform -->
        <tr><td class="lbl">Member ID</td><td class="val" style="font-family:monospace">{member_id}</td></tr>
        <tr><td class="lbl">Issued On</td><td class="val">{issued_on}</td></tr>
        <tr><td class="lbl">Loan Period</td><td class="val">{days} days</td></tr>
        <!-- Due date highlighted in red to draw attention to the deadline -->
        <tr><td class="lbl">Due Date</td><td class="val" style="font-weight:700;color:#b84c2b">{due_date}</td></tr>
      </table>
    </div>
    <p>Please return the book <strong>on or before {due_date}</strong> to avoid late fees. Enjoy your reading!</p>"""
    # Wrap in base template; subject line includes the book title for quick identification in the inbox
    return _base_email(f"Book Issued: {book_title} &#128214;", body)


def email_book_returned(member_name, book_title, author, issued_on, due_date, returned_on, member_id, was_overdue):
    # Choose the appropriate status banner based on whether the return was late
    if was_overdue:
        # Red warning banner: book was returned after the due date
        note = '<div class="note note-warn">&#9888; This book was returned after the due date. Please check with the librarian regarding any applicable late fees.</div>'
    else:
        # Green success banner: book was returned on time
        note = '<div class="note note-ok">&#10003; Returned on time &mdash; thank you for being a responsible reader!</div>'
    # Build the HTML body for the return confirmation email
    body = f"""
    <p>Hi <strong>{member_name}</strong>, we have received the following book. Thank you!</p>
    <div class="detail-box">
      <table class="details">
        <tr><td class="lbl">Book</td><td class="val"><strong>{book_title}</strong></td></tr>
        <tr><td class="lbl">Author</td><td class="val">{author}</td></tr>
        <tr><td class="lbl">Member ID</td><td class="val" style="font-family:monospace">{member_id}</td></tr>
        <tr><td class="lbl">Issued On</td><td class="val">{issued_on}</td></tr>
        <tr><td class="lbl">Due Date</td><td class="val">{due_date}</td></tr>
        <tr><td class="lbl">Returned On</td><td class="val">{returned_on}</td></tr>
      </table>
    </div>
    {note}
    <p>Thanks for using Bibliotheca. We hope you enjoyed <em>{book_title}</em>. See you again soon!</p>"""
    # Wrap in base template with a checkmark in the subject to signal a completed action
    return _base_email(f"Book Returned: {book_title} &#10003;", body)


# ── DATABASE ──────────────────────────────────────────────────────────────────

def get_db():
    # Open a connection to the SQLite database file at DB_PATH
    conn = sqlite3.connect(DB_PATH)
    # Set row_factory so query results are accessible as dict-like Row objects (e.g. row['title'])
    conn.row_factory = sqlite3.Row
    # Return the open connection for use by the caller
    return conn


def init_db():
    # Open a database connection to set up schema and seed data on first run
    conn = get_db()
    # Get a cursor to execute SQL statements
    c = conn.cursor()

    # Create the books table if it doesn't already exist
    c.execute('''CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,   -- Auto-incrementing unique book record ID
        title TEXT NOT NULL,                    -- Book title (required)
        author TEXT NOT NULL,                   -- Author name (required)
        isbn TEXT UNIQUE NOT NULL,              -- ISBN must be present and globally unique
        genre TEXT,                             -- Optional genre classification
        year INTEGER,                           -- Optional publication year
        total_copies INTEGER DEFAULT 1,         -- Total physical copies owned by the library
        available_copies INTEGER DEFAULT 1,     -- Copies currently on the shelf (decrements on issue)
        description TEXT,                       -- Optional short synopsis
        added_on TEXT DEFAULT CURRENT_TIMESTAMP -- Timestamp auto-set when the row is inserted
    )''')

    # Create the members table if it doesn't already exist
    c.execute('''CREATE TABLE IF NOT EXISTS members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,   -- Auto-incrementing internal member ID
        name TEXT NOT NULL,                     -- Member's full name (required)
        email TEXT UNIQUE NOT NULL,             -- Email must be unique; used for notifications
        phone TEXT,                             -- Optional phone number
        member_id TEXT UNIQUE NOT NULL,         -- Human-readable library card ID (e.g. LIB001)
        joined_on TEXT DEFAULT CURRENT_TIMESTAMP -- Membership creation timestamp
    )''')

    # Create the transactions table tracking every book issue and return
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,   -- Auto-incrementing transaction record ID
        book_id INTEGER NOT NULL,               -- References the issued book
        member_id INTEGER NOT NULL,             -- References the borrowing member
        issued_on TEXT DEFAULT CURRENT_TIMESTAMP, -- Timestamp when the book was issued
        due_date TEXT NOT NULL,                 -- Date by which the book must be returned
        returned_on TEXT,                       -- NULL until the book is actually returned
        status TEXT DEFAULT 'issued',           -- 'issued' or 'returned'
        FOREIGN KEY(book_id) REFERENCES books(id),    -- Enforces referential integrity to books
        FOREIGN KEY(member_id) REFERENCES members(id) -- Enforces referential integrity to members
    )''')

    # Check whether the books table is empty to decide if seed data is needed
    c.execute("SELECT COUNT(*) FROM books")
    # Only insert sample data on the very first run (empty database)
    if c.fetchone()[0] == 0:
        # List of tuples representing sample books to pre-populate the catalogue
        sample_books = [
            ('The Great Gatsby', 'F. Scott Fitzgerald', '978-0743273565', 'Fiction', 1925, 3, 3, 'A story of the Jazz Age'),
            ('To Kill a Mockingbird', 'Harper Lee', '978-0061935466', 'Fiction', 1960, 2, 2, 'A classic of American literature'),
            ('1984', 'George Orwell', '978-0451524935', 'Dystopian', 1949, 4, 4, 'A dystopian social science fiction'),
            ('The Alchemist', 'Paulo Coelho', '978-0062315007', 'Fiction', 1988, 3, 3, 'A philosophical novel'),
            ('Sapiens', 'Yuval Noah Harari', '978-0062316097', 'Non-Fiction', 2011, 2, 2, 'A brief history of humankind'),
            ('Atomic Habits', 'James Clear', '978-0735211292', 'Self-Help', 2018, 5, 5, 'Build good habits, break bad ones'),
            ('The Pragmatic Programmer', 'David Thomas', '978-0135957059', 'Technology', 1999, 2, 2, 'A guide to software craftsmanship'),
            ('Dune', 'Frank Herbert', '978-0441013593', 'Sci-Fi', 1965, 3, 3, 'Epic science fiction saga'),
        ]
        # Insert all sample books in a single batch operation
        c.executemany('INSERT INTO books (title, author, isbn, genre, year, total_copies, available_copies, description) VALUES (?,?,?,?,?,?,?,?)', sample_books)

        # List of tuples representing sample library members
        sample_members = [
            ('Alice Johnson', 'alice@email.com', '9876543210', 'LIB001'),
            ('Bob Smith', 'bob@email.com', '9876543211', 'LIB002'),
            ('Carol White', 'carol@email.com', '9876543212', 'LIB003'),
        ]
        # Insert all sample members in a single batch operation
        c.executemany('INSERT INTO members (name, email, phone, member_id) VALUES (?,?,?,?)', sample_members)

    # Persist all changes (table creation and seed inserts) to disk
    conn.commit()
    # Release the database connection
    conn.close()


# ── ROUTES ────────────────────────────────────────────────────────────────────

# Register the root URL "/" to the index view function
@app.route('/')
def index():
    # Open a database connection for this request
    conn = get_db()
    # Build a stats dictionary by running four separate aggregate queries
    stats = {
        # Total number of distinct book titles in the catalogue
        'total_books':     conn.execute("SELECT COUNT(*) FROM books").fetchone()[0],
        # Total number of registered library members
        'total_members':   conn.execute("SELECT COUNT(*) FROM members").fetchone()[0],
        # Number of transactions that are currently in the 'issued' state
        'active_issues':   conn.execute("SELECT COUNT(*) FROM transactions WHERE status='issued'").fetchone()[0],
        # Sum of all available_copies across every book; defaults to 0 if NULL (empty library)
        'available_books': conn.execute("SELECT SUM(available_copies) FROM books").fetchone()[0] or 0,
    }
    # Fetch the 5 most recent transactions with joined book title, member name, and status
    recent_transactions = conn.execute("""
        SELECT t.id, b.title, m.name, m.member_id, t.issued_on, t.due_date, t.status
        FROM transactions t
        JOIN books b ON t.book_id = b.id
        JOIN members m ON t.member_id = m.id
        ORDER BY t.issued_on DESC LIMIT 5
    """).fetchall()
    # Close the connection before rendering to avoid leaving it open during template processing
    conn.close()
    # Render the dashboard template, passing stats and recent transactions as context variables
    return render_template('index.html', stats=stats, recent=recent_transactions)


# Register "/catalogue" to the catalogue view function
@app.route('/catalogue')
def catalogue():
    # Read optional search query string from URL parameters (e.g. ?q=orwell)
    query = request.args.get('q', '')
    # Read optional genre filter from URL parameters (e.g. ?genre=Fiction)
    genre = request.args.get('genre', '')
    # Open a database connection
    conn  = get_db()

    # Start with a base SELECT that always returns all books
    sql    = "SELECT * FROM books WHERE 1=1"
    # Accumulate bind parameters to safely avoid SQL injection
    params = []
    # If a search query was provided, filter by title, author, or ISBN using LIKE
    if query:
        sql += " AND (title LIKE ? OR author LIKE ? OR isbn LIKE ?)"
        # Wrap the query in % wildcards for a "contains" match
        params += [f'%{query}%', f'%{query}%', f'%{query}%']
    # If a genre filter was provided, add an exact-match clause
    if genre:
        sql += " AND genre = ?"
        params.append(genre)
    # Sort results alphabetically by title for consistent presentation
    sql += " ORDER BY title"

    # Execute the dynamically built query with the collected parameters
    books  = conn.execute(sql, params).fetchall()
    # Fetch distinct genres for the filter dropdown in the template
    genres = conn.execute("SELECT DISTINCT genre FROM books ORDER BY genre").fetchall()
    conn.close()
    # Render the catalogue template, passing books, genres, and the current filter state
    return render_template('catalogue.html', books=books, genres=genres, query=query, selected_genre=genre)


# Register "/books/add" for both GET (show form) and POST (submit form)
@app.route('/books/add', methods=['GET', 'POST'])
def add_book():
    # Only process form data on a POST request
    if request.method == 'POST':
        conn = get_db()
        try:
            # Insert the new book using values from the submitted HTML form
            conn.execute("""INSERT INTO books (title, author, isbn, genre, year, total_copies, available_copies, description)
                VALUES (?,?,?,?,?,?,?,?)""",
                # available_copies starts equal to total_copies for a brand-new book
                (request.form['title'], request.form['author'], request.form['isbn'],
                 request.form['genre'], request.form['year'], request.form['copies'],
                 request.form['copies'], request.form['description']))
            conn.commit()
            # Show a success flash message to be displayed on the next page
            flash('Book added successfully!', 'success')
        except sqlite3.IntegrityError:
            # IntegrityError is raised when the ISBN unique constraint is violated
            flash('ISBN already exists!', 'error')
        finally:
            # Always close the connection, even if an exception occurred
            conn.close()
        # Redirect to the catalogue page after adding the book
        return redirect(url_for('catalogue'))
    # For GET requests, simply render the empty add-book form
    return render_template('add_book.html')


# Register "/books/edit/<id>" for both GET (show pre-filled form) and POST (save changes)
@app.route('/books/edit/<int:book_id>', methods=['GET', 'POST'])
def edit_book(book_id):
    # Open the database to fetch the existing book data
    conn = get_db()
    # Retrieve the current record so the edit form can be pre-populated
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if request.method == 'POST':
        # Update the book record with new values submitted via the form
        conn.execute("""UPDATE books SET title=?, author=?, isbn=?, genre=?, year=?,
            total_copies=?, description=? WHERE id=?""",
            # Note: available_copies is NOT updated here to preserve current loan state
            (request.form['title'], request.form['author'], request.form['isbn'],
             request.form['genre'], request.form['year'], request.form['copies'],
             request.form['description'], book_id))
        conn.commit()
        conn.close()
        flash('Book updated successfully!', 'success')
        # Redirect back to the catalogue after a successful update
        return redirect(url_for('catalogue'))
    conn.close()
    # For GET, render the edit form pre-filled with the existing book data
    return render_template('edit_book.html', book=book)


# Register "/books/delete/<id>" accepting only POST to prevent accidental deletion via GET/link
@app.route('/books/delete/<int:book_id>', methods=['POST'])
def delete_book(book_id):
    conn = get_db()
    # Hard-delete the book record from the database
    conn.execute("DELETE FROM books WHERE id=?", (book_id,))
    conn.commit()
    conn.close()
    flash('Book deleted!', 'success')
    # Redirect back to the catalogue after deletion
    return redirect(url_for('catalogue'))


# Register "/members" to the members list view
@app.route('/members')
def members():
    conn = get_db()
    # Fetch all members and count how many books each currently has issued (active_books)
    members_list = conn.execute("""
        SELECT m.*, COUNT(CASE WHEN t.status='issued' THEN 1 END) as active_books
        FROM members m
        LEFT JOIN transactions t ON m.id = t.member_id
        GROUP BY m.id ORDER BY m.name
    """).fetchall()
    conn.close()
    # Render the members list template with the enriched member data
    return render_template('members.html', members=members_list)


# Register "/members/add" for both GET (show form) and POST (submit form)
@app.route('/members/add', methods=['GET', 'POST'])
def add_member():
    if request.method == 'POST':
        conn      = get_db()
        # Count existing members to generate the next sequential library card ID
        count     = conn.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        # Format the ID as LIB followed by a zero-padded 3-digit number (e.g. LIB004)
        member_id = f"LIB{count+1:03d}"
        # Read form fields
        name      = request.form['name']
        email     = request.form['email']
        # phone is optional; default to empty string if not submitted
        phone     = request.form.get('phone', '')
        # Format today's date as a human-readable string for the welcome email
        joined_on = datetime.now().strftime('%d %B %Y')

        try:
            # Insert the new member record into the database
            conn.execute("INSERT INTO members (name, email, phone, member_id) VALUES (?,?,?,?)",
                         (name, email, phone, member_id))
            conn.commit()
            flash(f'Member added! ID: {member_id}', 'success')

            # Build and send the welcome email to the new member in the background
            html = email_welcome(name, member_id, email, phone, joined_on)
            send_email(email, f"Welcome to Bibliotheca, {name}! \U0001f4da", html)

        except sqlite3.IntegrityError:
            # IntegrityError is raised when the email unique constraint is violated
            flash('Email already registered!', 'error')
        finally:
            conn.close()
        # Redirect to the members list after the operation
        return redirect(url_for('members'))
    # For GET, render the empty add-member form
    return render_template('add_member.html')


# Register "/desk" as the librarian's main circulation desk, accepting GET and POST
@app.route('/desk', methods=['GET', 'POST'])
def desk():
    conn = get_db()
    # Fetch only books that have at least one copy available for issue
    books        = conn.execute("SELECT id, title, author, available_copies FROM books WHERE available_copies > 0 ORDER BY title").fetchall()
    # Fetch all members for the issue-book dropdown
    members_list = conn.execute("SELECT id, name, member_id FROM members ORDER BY name").fetchall()
    # Fetch all currently issued transactions with an overdue flag computed in SQL
    active_issues = conn.execute("""
        SELECT t.id, b.title, b.id as book_id, m.name, m.member_id, t.issued_on, t.due_date,
               -- Compute overdue as 1 if today's date is past due_date, else 0
               CASE WHEN date(t.due_date) < date('now') THEN 1 ELSE 0 END as overdue
        FROM transactions t
        JOIN books b ON t.book_id = b.id
        JOIN members m ON t.member_id = m.id
        WHERE t.status = 'issued'
        ORDER BY t.due_date ASC  -- Sort soonest-due first so overdue items bubble to the top
    """).fetchall()
    conn.close()
    # Render the desk template with all data needed to issue or return books
    return render_template('desk.html', books=books, members=members_list, active_issues=active_issues)


# Register "/issue" to handle book issue form submissions (POST only)
@app.route('/issue', methods=['POST'])
def issue_book():
    conn         = get_db()
    # Get the selected book's database ID from the form
    book_id      = request.form['book_id']
    # Get the selected member's database ID from the form
    member_db_id = request.form['member_id']
    # Loan period in days; defaults to 14 days if not specified
    days         = int(request.form.get('days', 14))
    # Calculate the due date by adding the loan period to today's date
    due          = (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d')
    # Format issued_on for the email template (human-readable, not stored in DB)
    issued_on    = datetime.now().strftime('%d %B %Y')

    # Fetch full book details needed for the availability check and email
    book   = conn.execute("SELECT * FROM books   WHERE id=?", (book_id,)).fetchone()
    # Fetch full member details needed for the email
    member = conn.execute("SELECT * FROM members WHERE id=?", (member_db_id,)).fetchone()

    # Guard: refuse the issue if no physical copies remain on the shelf
    if book['available_copies'] < 1:
        flash('No copies available!', 'error')
        conn.close()
        return redirect(url_for('desk'))

    # Create a new transaction record for this loan
    conn.execute("INSERT INTO transactions (book_id, member_id, due_date) VALUES (?,?,?)",
                 (book_id, member_db_id, due))
    # Decrement the shelf count for the issued book by 1
    conn.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id=?", (book_id,))
    conn.commit()
    conn.close()
    flash('Book issued successfully!', 'success')

    # Build and send the issue confirmation email in the background
    html = email_book_issued(
        member_name=member['name'],
        book_title=book['title'],
        author=book['author'],
        issued_on=issued_on,
        due_date=due,
        member_id=member['member_id'],
        days=days,
    )
    send_email(member['email'], f"Book Issued: {book['title']}", html)

    # Redirect back to the desk after issuing
    return redirect(url_for('desk'))


# Register "/return/<id>" to handle book return form submissions (POST only)
@app.route('/return/<int:transaction_id>', methods=['POST'])
def return_book(transaction_id):
    conn = get_db()
    # Fetch the transaction record to verify it exists and is still in 'issued' state
    txn  = conn.execute("SELECT * FROM transactions WHERE id=?", (transaction_id,)).fetchone()

    # Only process the return if the transaction exists and hasn't already been returned
    if txn and txn['status'] == 'issued':
        # Capture the exact datetime of return
        returned_dt  = datetime.now()
        # Format the return date as a plain date string for storage and email
        returned_str = returned_dt.strftime('%Y-%m-%d')
        # Determine if the book is overdue by comparing today's date to the due date
        was_overdue  = returned_dt.date() > datetime.strptime(txn['due_date'], '%Y-%m-%d').date()

        # Mark the transaction as returned and record the exact return timestamp
        conn.execute("UPDATE transactions SET status='returned', returned_on=datetime('now') WHERE id=?",
                     (transaction_id,))
        # Increment the available copies for the returned book
        conn.execute("UPDATE books SET available_copies = available_copies + 1 WHERE id=?",
                     (txn['book_id'],))
        conn.commit()

        # Fetch book and member details after committing so data is consistent
        book   = conn.execute("SELECT * FROM books   WHERE id=?", (txn['book_id'],)).fetchone()
        member = conn.execute("SELECT * FROM members WHERE id=?", (txn['member_id'],)).fetchone()
        conn.close()

        flash('Book returned successfully!', 'success')

        # Build and send the return confirmation email in the background
        html = email_book_returned(
            member_name=member['name'],
            book_title=book['title'],
            author=book['author'],
            # Slice to first 10 chars to extract just the date portion from the stored timestamp
            issued_on=txn['issued_on'][:10],
            due_date=txn['due_date'],
            returned_on=returned_str,
            member_id=member['member_id'],
            was_overdue=was_overdue,
        )
        send_email(member['email'], f"Book Returned: {book['title']}", html)
    else:
        # If transaction not found or already returned, just close the connection silently
        conn.close()

    # Redirect back to the desk regardless of outcome
    return redirect(url_for('desk'))


# Register "/history" to show the full transaction log
@app.route('/history')
def history():
    conn = get_db()
    # Fetch all transactions with joined book/member info and a computed overdue flag
    transactions = conn.execute("""
        SELECT t.id, b.title, m.name, m.member_id, t.issued_on, t.due_date, t.returned_on, t.status,
               -- Mark as overdue only if still issued AND past the due date (returned books are never overdue)
               CASE WHEN t.status='issued' AND date(t.due_date) < date('now') THEN 1 ELSE 0 END as overdue
        FROM transactions t
        JOIN books b ON t.book_id = b.id
        JOIN members m ON t.member_id = m.id
        ORDER BY t.issued_on DESC  -- Most recent transactions first
    """).fetchall()
    conn.close()
    # Render the history template with the full transaction list
    return render_template('history.html', transactions=transactions)


# Only run the development server when this script is executed directly (not imported as a module)
if __name__ == '__main__':
    # Initialise the database schema and seed data before starting the server
    init_db()
    # Start Flask's built-in development server with auto-reload and detailed error pages enabled
    app.run(debug=True)