from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'cs303_secret_key'
DB_NAME = 'clinic.db'

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'patient')''')
    # Appointments table
    c.execute('''CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    patient_name TEXT NOT NULL,
                    doctor TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Pending')''')
    
    # Create default admin if not exists
    c.execute("SELECT * FROM users WHERE username = 'admin'")
    if not c.fetchone():
        hashed_pw = generate_password_hash('admin123')
        c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                  ('admin', hashed_pw, 'admin'))
    conn.commit()
    conn.close()

@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('admin_dashboard' if session['role'] == 'admin' else 'dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        try:
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, 'patient')", (username, password))
            conn.commit()
            conn.close()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists!', 'danger')
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = c.fetchone()
        conn.close()
        if user and check_password_hash(user[2], password):
            session['username'] = user[1]
            session['role'] = user[3]
            return redirect(url_for('admin_dashboard' if user[3] == 'admin' else 'dashboard'))
        flash('Invalid username or password!', 'danger')
    return render_template('login.html')

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'username' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    if request.method == 'POST':
        doctor = request.form['doctor']
        date = request.form['date']
        time = request.form['time']
        
        # Prevent double-booking (FR4)
        c.execute("SELECT * FROM appointments WHERE doctor=? AND date=? AND time=? AND status != 'Canceled'", 
                  (doctor, date, time))
        if c.fetchone():
            flash('This time slot is already booked for this doctor! Choose another.', 'danger')
        else:
            c.execute("INSERT INTO appointments (patient_name, doctor, date, time) VALUES (?, ?, ?, ?)",
                      (session['username'], doctor, date, time))
            conn.commit()
            flash('Appointment booked successfully!', 'success')
            
    c.execute("SELECT * FROM appointments WHERE patient_name = ?", (session['username'],))
    my_appointments = c.fetchall()
    conn.close()
    return render_template('dashboard.html', appointments=my_appointments)

@app.route('/cancel/<int:app_id>')
def cancel_appointment(app_id):
    if 'username' in session:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("UPDATE appointments SET status = 'Canceled' WHERE id = ?", (app_id,))
        conn.commit()
        conn.close()
        flash('Appointment canceled.', 'warning')
    return redirect(url_for('dashboard'))

@app.route('/admin')
def admin_dashboard():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM appointments")
    all_appointments = c.fetchall()
    conn.close()
    return render_template('admin.html', appointments=all_appointments)

@app.route('/update_status/<int:app_id>/<status>')
def update_status(app_id, status):
    if 'username' in session and session['role'] == 'admin':
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("UPDATE appointments SET status = ? WHERE id = ?", (status, app_id))
        conn.commit()
        conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
