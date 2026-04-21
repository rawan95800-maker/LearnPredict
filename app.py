from flask import Flask, render_template, request, redirect, url_for, session
from database import (get_user_by_email, create_user, save_response,
                      save_report, save_notification, get_user_report, get_notifications)
import database

app = Flask(__name__)
app.secret_key = "learnpredict2025"

def analyze_gaps(answers):
    scores = {
        'Problem Solving':   int(answers.get('q1', 2)),
        'Technical Skills':  int(answers.get('q2', 2)),
        'Critical Thinking': int(answers.get('q3', 2)),
        'Time Management':   int(answers.get('q4', 2)),
        'Communication':     int(answers.get('q5', 3)),
    }
    gaps = [k for k, v in scores.items() if v <= 2]
    risk = 'High' if len(gaps) >= 3 else 'Moderate' if len(gaps) >= 1 else 'Low'
    return scores, gaps, risk

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        if get_user_by_email(email):
            error = "Email already registered."
        else:
            user_id = create_user(name, email, password)
            session['user_id'] = user_id
            session['user_name'] = name
            return redirect(url_for('quiz'))
    return render_template('register.html', error=error)

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = get_user_by_email(email)
        if user and user['password'] == password:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            if user['role'] == 'admin':
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('dashboard'))
        else:
            error = "Invalid email or password."
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        answers = request.form.to_dict()
        scores, gaps, risk = analyze_gaps(answers)
        save_response(session['user_id'], answers)
        save_report(session['user_id'], str(gaps), risk, str(scores))
        session['major'] = answers.get('q6', 'Computer Science')
        session['level'] = answers.get('q7', 'Year 1')
        if risk in ['High', 'Moderate']:
            save_notification(session['user_id'],
                f"Your risk level is {risk}. Please check your skill gap report.")
        return redirect(url_for('dashboard'))
    return render_template('quiz.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    report = get_user_report(session['user_id'])
    notifs = get_notifications(session['user_id'])
    return render_template('dashboard.html',
                           report=report,
                           notifs=notifs,
                           user_name=session.get('user_name'))

@app.route('/admin')
def admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = database.get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT u.name, u.email, r.risk_level, r.gaps, r.created_at
        FROM users u
        LEFT JOIN skill_gap_reports r ON u.id = r.user_id
        WHERE u.role = 'student'
        ORDER BY r.created_at DESC
    """)
    students = cursor.fetchall()
    conn.close()
    total = len(set(s['name'] for s in students)) if students else 0
    high = sum(1 for s in students if s['risk_level'] == 'High')
    moderate = sum(1 for s in students if s['risk_level'] == 'Moderate')
    low = sum(1 for s in students if s['risk_level'] == 'Low')
    return render_template('admin.html',
                           students=students,
                           total_students=total,
                           high_risk=high,
                           moderate_risk=moderate,
                           low_risk=low)

@app.route('/about')
def about():
    return render_template('about.html')

if __name__ == '__main__':
    app.run(debug=True)