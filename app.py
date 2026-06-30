import sqlite3
import os
import json
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

# VAPID keys for Web Push (generate once and store securely)
# In production, use: from pywebpush import generate_vapid_keys
VAPID_PRIVATE_KEY = os.environ.get('VAPID_PRIVATE_KEY', 'your-vapid-private-key-here')
VAPID_PUBLIC_KEY = os.environ.get('VAPID_PUBLIC_KEY', 'your-vapid-public-key-here')
VAPID_CLAIMS = {
    'sub': 'mailto:admin@medidose.local'
}

app = Flask(__name__)
app.secret_key = 'medidose-secret-key-change-in-production'

# Use absolute path for database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, 'medidose.db')

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS medicine_reference (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            generic_name TEXT,
            brand TEXT,
            strength TEXT,
            dosage_form TEXT,
            manufacturer TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_medicine_name ON medicine_reference(name)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_medicine_generic ON medicine_reference(generic_name)')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            generic_name TEXT,
            brand TEXT,
            strength TEXT,
            dosage_form TEXT,
            manufacturer TEXT,
            dosage TEXT NOT NULL,
            frequency TEXT NOT NULL,
            time TEXT NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')
    # Push notification subscriptions table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            endpoint TEXT NOT NULL,
            p256dh TEXT NOT NULL,
            auth TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')
    # Medicine reminders table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS medicine_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            reminder_time TEXT NOT NULL,
            days TEXT NOT NULL,  -- JSON array of days (0-6, Sun-Sat)
            enabled INTEGER DEFAULT 1,
            last_sent TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (medicine_id) REFERENCES medicines (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')
    # Medicine doses tracking table (for taken/upcoming doses)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS medicine_doses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            dose_date TEXT NOT NULL,  -- YYYY-MM-DD
            dose_time TEXT NOT NULL,  -- HH:MM
            status TEXT NOT NULL DEFAULT 'pending',  -- 'pending', 'taken', 'skipped'
            taken_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (medicine_id) REFERENCES medicines (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            UNIQUE(medicine_id, dose_date, dose_time)
        )
    ''')
    # Create index for faster dose queries
    conn.execute('CREATE INDEX IF NOT EXISTS idx_medicine_doses_user_date ON medicine_doses(user_id, dose_date)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_medicine_doses_status ON medicine_doses(status)')
    conn.commit()
    conn.close()


# ============ EXISTING FUNCTIONS ============

def get_current_user():
    if 'user_id' not in session:
        return None
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    conn.close()
    return user

@app.before_request
def load_user():
    g.user = get_current_user()

@app.context_processor
def inject_user():
    return dict(user=g.user)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if g.user is None:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route("/")
def index():
    if g.user:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route("/login")
def login():
    if g.user:
        return redirect(url_for('dashboard'))
    return render_template("login.html")

@app.route("/login", methods=['POST'])
def login_post():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')

    if not username or not password:
        flash('Please enter both username and password', 'error')
        return redirect(url_for('login'))

    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()

    if user and check_password_hash(user['password_hash'], password):
        session['user_id'] = user['id']
        session['username'] = user['username']
        flash('Welcome back!', 'success')
        return redirect(url_for('dashboard'))
    else:
        flash('Invalid username or password', 'error')
        return redirect(url_for('login'))

@app.route("/signup")
def signup():
    if g.user:
        return redirect(url_for('dashboard'))
    return render_template("signup.html")

@app.route("/signup", methods=['POST'])
def signup_post():
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    confirm_password = request.form.get('confirm_password', '')

    if not username or not email or not password or not confirm_password:
        flash('Please fill in all fields', 'error')
        return redirect(url_for('signup'))

    if password != confirm_password:
        flash('Passwords do not match', 'error')
        return redirect(url_for('signup'))

    if len(password) < 6:
        flash('Password must be at least 6 characters', 'error')
        return redirect(url_for('signup'))

    conn = get_db()
    try:
        existing_user = conn.execute('SELECT * FROM users WHERE username = ? OR email = ?', (username, email)).fetchone()
        if existing_user:
            if existing_user['username'] == username:
                flash('Username already taken', 'error')
            else:
                flash('Email already registered', 'error')
            return redirect(url_for('signup'))

        password_hash = generate_password_hash(password)
        conn.execute('INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)', (username, email, password_hash))
        conn.commit()
        flash('Account created successfully! Please sign in.', 'success')
        return redirect(url_for('login'))
    except sqlite3.IntegrityError:
        flash('Username or email already exists', 'error')
        return redirect(url_for('signup'))
    finally:
        conn.close()

@app.route("/logout")
def logout():
    session.clear()
    flash('You have been logged out', 'success')
    return redirect(url_for('login'))

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    current_time = datetime.now().strftime('%H:%M')
    
    # Total medicines count
    medicines_count = conn.execute(
        'SELECT COUNT(*) as count FROM medicines WHERE user_id = ?', 
        (g.user['id'],)
    ).fetchone()['count']
    
    # Upcoming doses today - medicines scheduled for today that are not yet taken
    upcoming_doses = conn.execute('''
        SELECT COUNT(*) as count FROM medicine_doses 
        WHERE user_id = ? AND dose_date = ? AND status = 'pending' 
        AND dose_time > ?
    ''', (g.user['id'], today, current_time)).fetchone()['count']
    
    # Also include doses from earlier today that are still pending
    pending_earlier = conn.execute('''
        SELECT COUNT(*) as count FROM medicine_doses 
        WHERE user_id = ? AND dose_date = ? AND status = 'pending' 
        AND dose_time <= ?
    ''', (g.user['id'], today, current_time)).fetchone()['count']
    
    # Total upcoming (both future and missed earlier today)
    upcoming_today = upcoming_doses + pending_earlier
    
    # Taken today
    taken_today = conn.execute('''
        SELECT COUNT(*) as count FROM medicine_doses 
        WHERE user_id = ? AND dose_date = ? AND status = 'taken'
    ''', (g.user['id'], today)).fetchone()['count']
    
    conn.close()
    return render_template('dashboard.html', 
                           user=g.user, 
                           medicines_count=medicines_count,
                           upcoming_doses=upcoming_today,
                           taken_today=taken_today)


# ============ OFFLINE ROUTE ============
@app.route("/offline")
def offline():
    """Offline fallback page for Service Worker."""
    return render_template('offline.html'), 200


@app.route("/sw.js")
def service_worker():
    """Serve Service Worker from root scope."""
    return app.send_static_file('sw.js'), 200, {'Content-Type': 'application/javascript'}


# ============ MEDICINE DOSES API ============

@app.route("/api/doses/today")
@login_required
def get_today_doses():
    """Get all doses scheduled for today."""
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    
    doses = conn.execute('''
        SELECT md.*, m.name, m.strength, m.dosage, m.frequency
        FROM medicine_doses md
        JOIN medicines m ON md.medicine_id = m.id
        WHERE md.user_id = ? AND md.dose_date = ?
        ORDER BY md.dose_time
    ''', (g.user['id'], today)).fetchall()
    
    conn.close()
    return jsonify([dict(d) for d in doses])

@app.route("/api/doses/mark-taken", methods=['POST'])
@login_required
def mark_dose_taken():
    """Mark a dose as taken."""
    data = request.get_json()
    if not data or 'dose_id' not in data:
        return jsonify({'error': 'dose_id required'}), 400
    
    dose_id = data['dose_id']
    conn = get_db()
    
    # Verify dose belongs to user and is pending
    dose = conn.execute(
        'SELECT * FROM medicine_doses WHERE id = ? AND user_id = ? AND status = ?',
        (dose_id, g.user['id'], 'pending')
    ).fetchone()
    
    if not dose:
        conn.close()
        return jsonify({'error': 'Dose not found or already taken'}), 404
    
    # Mark as taken
    taken_at = datetime.now().isoformat()
    conn.execute(
        'UPDATE medicine_doses SET status = ?, taken_at = ? WHERE id = ?',
        ('taken', taken_at, dose_id)
    )
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'taken_at': taken_at})

@app.route("/api/doses/generate-today", methods=['POST'])
@login_required
def generate_today_doses():
    """Generate today's doses from user's medicines."""
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    current_weekday = datetime.now().weekday()  # 0=Monday, 6=Sunday
    
    # Convert to 0=Sunday format for database
    db_weekday = (current_weekday + 1) % 7
    
    # Get all user's medicines
    medicines = conn.execute('''
        SELECT * FROM medicines WHERE user_id = ?
    ''', (g.user['id'],)).fetchall()
    
    generated = 0
    for med in medicines:
        # Parse frequency to determine if dose should be scheduled today
        frequency = med['frequency'].lower()
        time_str = med['time']  # HH:MM format
        
        should_schedule = False
        
        if frequency == 'once daily':
            should_schedule = True
        elif frequency == 'twice daily':
            should_schedule = True
        elif frequency == 'three times daily':
            should_schedule = True
        elif frequency == 'four times daily':
            should_schedule = True
        elif frequency == 'every 4 hours':
            should_schedule = True
        elif frequency == 'every 6 hours':
            should_schedule = True
        elif frequency == 'every 8 hours':
            should_schedule = True
        elif frequency == 'every 12 hours':
            should_schedule = True
        elif frequency == 'as needed (prn)':
            should_schedule = False  # PRN - not scheduled automatically
        elif frequency == 'weekly':
            # Would need specific day - skip for now
            should_schedule = False
        elif frequency == 'alternate days':
            # Schedule every other day - simplified
            should_schedule = True
        
        if should_schedule:
            # Check if dose already exists for today
            existing = conn.execute('''
                SELECT id FROM medicine_doses 
                WHERE medicine_id = ? AND dose_date = ? AND dose_time = ?
            ''', (med['id'], today, time_str)).fetchone()
            
            if not existing:
                conn.execute('''
                    INSERT INTO medicine_doses (medicine_id, user_id, dose_date, dose_time, status)
                    VALUES (?, ?, ?, ?, ?)
                ''', (med['id'], g.user['id'], today, time_str, 'pending'))
                generated += 1
    
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'generated': generated})

@app.route("/api/doses/reset-midnight", methods=['POST'])
@login_required
def reset_midnight_doses():
    """Reset pending doses from previous days (called at midnight or manually)."""
    conn = get_db()
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    # Mark yesterday's pending doses as skipped
    conn.execute('''
        UPDATE medicine_doses 
        SET status = 'skipped' 
        WHERE user_id = ? AND dose_date < ? AND status = 'pending'
    ''', (g.user['id'], datetime.now().strftime('%Y-%m-%d')))
    
    # Generate today's doses
    today = datetime.now().strftime('%Y-%m-%d')
    current_weekday = datetime.now().weekday()
    db_weekday = (current_weekday + 1) % 7
    
    medicines = conn.execute('SELECT * FROM medicines WHERE user_id = ?', (g.user['id'],)).fetchall()
    
    generated = 0
    for med in medicines:
        frequency = med['frequency'].lower()
        time_str = med['time']
        
        should_schedule = frequency not in ['as needed (prn)', 'weekly']
        
        if should_schedule:
            existing = conn.execute('''
                SELECT id FROM medicine_doses 
                WHERE medicine_id = ? AND dose_date = ? AND dose_time = ?
            ''', (med['id'], today, time_str)).fetchone()
            
            if not existing:
                conn.execute('''
                    INSERT INTO medicine_doses (medicine_id, user_id, dose_date, dose_time, status)
                    VALUES (?, ?, ?, ?, ?)
                ''', (med['id'], g.user['id'], today, time_str, 'pending'))
                generated += 1
    
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'generated': generated})

@app.route("/profile")
@login_required
def profile():
    return render_template('profile.html', user=g.user)

@app.route("/profile/delete", methods=['POST'])
@login_required
def delete_account():
    password = request.form.get('password', '')
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (g.user['id'],)).fetchone()
    
    if not user or not check_password_hash(user['password_hash'], password):
        conn.close()
        flash('Incorrect password', 'error')
        return redirect(url_for('profile'))
    
    conn.execute('DELETE FROM users WHERE id = ?', (g.user['id'],))
    conn.commit()
    conn.close()
    session.clear()
    flash('Your account has been deleted', 'success')
    return redirect(url_for('login'))

@app.route("/medicines/add", methods=['GET', 'POST'])
@login_required
def add_medicine():
    if request.method == 'GET':
        return render_template('add_medicine.html')
    
    name = request.form.get('name', '').strip()
    generic_name = request.form.get('generic_name', '').strip()
    brand = request.form.get('brand', '').strip()
    strength = request.form.get('strength', '').strip()
    dosage_form = request.form.get('dosage_form', '').strip()
    manufacturer = request.form.get('manufacturer', '').strip()
    dosage = request.form.get('dosage', '').strip()
    frequency = request.form.get('frequency', '').strip()
    time = request.form.get('time', '').strip()
    notes = request.form.get('notes', '').strip()

    if not name or not dosage or not frequency or not time:
        flash('Please fill in all required fields', 'error')
        return redirect(url_for('add_medicine'))

    conn = get_db()
    conn.execute('''
        INSERT INTO medicines (user_id, name, generic_name, brand, strength, dosage_form, manufacturer, dosage, frequency, time, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (g.user['id'], name, generic_name, brand, strength, dosage_form, manufacturer, dosage, frequency, time, notes))
    conn.commit()
    conn.close()
    flash('Medicine added successfully!', 'success')
    return redirect(url_for('view_medicines'))

@app.route("/api/medicines/autocomplete")
@login_required
def autocomplete_medicines():
    query = request.args.get('q', '').strip()
    if not query or len(query) < 1:
        return jsonify([])
    
    conn = get_db()
    medicines = conn.execute('''
        SELECT DISTINCT name, generic_name, brand, strength, dosage_form, manufacturer
        FROM medicine_reference
        WHERE name LIKE ? OR generic_name LIKE ? OR brand LIKE ?
        ORDER BY 
            CASE WHEN name LIKE ? THEN 0 ELSE 1 END,
            name
        LIMIT 10
    ''', (f'{query}%', f'{query}%', f'{query}%', f'{query}%')).fetchall()
    conn.close()
    
    results = []
    for med in medicines:
        results.append({
            'name': med['name'],
            'generic_name': med['generic_name'],
            'brand': med['brand'],
            'strength': med['strength'],
            'dosage_form': med['dosage_form'],
            'manufacturer': med['manufacturer'],
            'display': f"{med['name']} ({med['strength']}) - {med['brand']}" if med['brand'] else f"{med['name']} ({med['strength']})"
        })
    return jsonify(results)

@app.route("/medicines/search", methods=['GET', 'POST'])
@login_required
def search_medicine():
    medicines = []
    query = ''
    if request.method == 'POST':
        query = request.form.get('query', '').strip()
        if query:
            conn = get_db()
            medicines = conn.execute('''
                SELECT * FROM medicines 
                WHERE user_id = ? AND (name LIKE ? OR generic_name LIKE ? OR brand LIKE ? OR dosage LIKE ? OR frequency LIKE ? OR strength LIKE ?)
                ORDER BY created_at DESC
            ''', (g.user['id'], f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%')).fetchall()
            conn.close()
    return render_template('search_medicine.html', medicines=medicines, query=query)

@app.route("/medicines/view")
@login_required
def view_medicines():
    conn = get_db()
    medicines = conn.execute('''
        SELECT * FROM medicines 
        WHERE user_id = ? 
        ORDER BY created_at DESC
    ''', (g.user['id'],)).fetchall()
    conn.close()
    return render_template('view_medicines.html', medicines=medicines)

@app.route("/medicines/delete/<int:medicine_id>", methods=['POST'])
@login_required
def delete_medicine(medicine_id):
    conn = get_db()
    medicine = conn.execute('SELECT * FROM medicines WHERE id = ? AND user_id = ?', (medicine_id, g.user['id'])).fetchone()
    if medicine:
        conn.execute('DELETE FROM medicines WHERE id = ?', (medicine_id,))
        conn.commit()
        flash('Medicine deleted successfully', 'success')
    else:
        flash('Medicine not found', 'error')
    conn.close()
    return redirect(url_for('view_medicines'))

# ============ PUSH NOTIFICATION ROUTES ============

@app.route("/api/push/vapid-key")
@login_required
def get_vapid_key():
    """Return VAPID public key for push subscription."""
    return jsonify({'publicKey': VAPID_PUBLIC_KEY})

@app.route("/api/push/subscribe", methods=['POST'])
@login_required
def push_subscribe():
    """Save push subscription for the current user."""
    data = request.get_json()
    if not data or 'endpoint' not in data or 'keys' not in data:
        return jsonify({'error': 'Invalid subscription data'}), 400
    
    endpoint = data['endpoint']
    p256dh = data['keys'].get('p256dh')
    auth = data['keys'].get('auth')
    
    if not p256dh or not auth:
        return jsonify({'error': 'Missing encryption keys'}), 400
    
    conn = get_db()
    try:
        # Check if subscription already exists
        existing = conn.execute(
            'SELECT id FROM push_subscriptions WHERE user_id = ? AND endpoint = ?',
            (g.user['id'], endpoint)
        ).fetchone()
        
        if existing:
            # Update existing
            conn.execute(
                'UPDATE push_subscriptions SET p256dh = ?, auth = ? WHERE id = ?',
                (p256dh, auth, existing['id'])
            )
        else:
            # Insert new
            conn.execute(
                'INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth) VALUES (?, ?, ?, ?)',
                (g.user['id'], endpoint, p256dh, auth)
            )
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route("/api/push/unsubscribe", methods=['POST'])
@login_required
def push_unsubscribe():
    """Remove push subscription for the current user."""
    data = request.get_json()
    endpoint = data.get('endpoint') if data else None
    
    conn = get_db()
    if endpoint:
        conn.execute(
            'DELETE FROM push_subscriptions WHERE user_id = ? AND endpoint = ?',
            (g.user['id'], endpoint)
        )
    else:
        # Remove all subscriptions for user
        conn.execute('DELETE FROM push_subscriptions WHERE user_id = ?', (g.user['id'],))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ============ MEDICINE REMINDER ROUTES ============

@app.route("/api/medicines/<int:medicine_id>/reminder", methods=['POST'])
@login_required
def set_medicine_reminder(medicine_id):
    """Set or update reminder for a medicine."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    reminder_time = data.get('reminder_time')  # HH:MM format
    days = data.get('days', [0,1,2,3,4,5,6])  # Default all days
    enabled = data.get('enabled', True)
    
    if not reminder_time:
        return jsonify({'error': 'reminder_time required'}), 400
    
    conn = get_db()
    # Verify medicine belongs to user
    medicine = conn.execute(
        'SELECT id FROM medicines WHERE id = ? AND user_id = ?',
        (medicine_id, g.user['id'])
    ).fetchone()
    
    if not medicine:
        conn.close()
        return jsonify({'error': 'Medicine not found'}), 404
    
    try:
        # Check if reminder exists
        existing = conn.execute(
            'SELECT id FROM medicine_reminders WHERE medicine_id = ? AND user_id = ?',
            (medicine_id, g.user['id'])
        ).fetchone()
        
        days_json = json.dumps(days)
        
        if existing:
            conn.execute(
                '''UPDATE medicine_reminders 
                   SET reminder_time = ?, days = ?, enabled = ?, last_sent = NULL
                   WHERE id = ?''',
                (reminder_time, days_json, 1 if enabled else 0, existing['id'])
            )
        else:
            conn.execute(
                '''INSERT INTO medicine_reminders (medicine_id, user_id, reminder_time, days, enabled)
                   VALUES (?, ?, ?, ?, ?)''',
                (medicine_id, g.user['id'], reminder_time, days_json, 1 if enabled else 0)
            )
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route("/api/medicines/<int:medicine_id>/reminder", methods=['DELETE'])
@login_required
def delete_medicine_reminder(medicine_id):
    """Delete reminder for a medicine."""
    conn = get_db()
    conn.execute(
        'DELETE FROM medicine_reminders WHERE medicine_id = ? AND user_id = ?',
        (medicine_id, g.user['id'])
    )
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route("/api/medicines/<int:medicine_id>/reminder", methods=['GET'])
@login_required
def get_medicine_reminder(medicine_id):
    """Get reminder settings for a medicine."""
    conn = get_db()
    reminder = conn.execute(
        'SELECT * FROM medicine_reminders WHERE medicine_id = ? AND user_id = ?',
        (medicine_id, g.user['id'])
    ).fetchone()
    conn.close()
    
    if reminder:
        return jsonify({
            'reminder_time': reminder['reminder_time'],
            'days': json.loads(reminder['days']),
            'enabled': bool(reminder['enabled'])
        })
    return jsonify({'reminder_time': None, 'days': [0,1,2,3,4,5,6], 'enabled': False})


# ============ NOTIFICATION API ROUTES ============

@app.route("/api/notifications/pending-doses")
@login_required
def get_pending_doses_for_notification():
    """Get pending doses that need notifications (for client-side polling)."""
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    current_time = datetime.now().strftime('%H:%M')
    
    # Get pending doses that are due (dose_time <= current_time)
    pending_doses = conn.execute('''
        SELECT md.*, m.name, m.dosage, m.frequency, 
               (SELECT last_sent FROM medicine_reminders mr 
                WHERE mr.medicine_id = md.medicine_id AND mr.user_id = md.user_id
                ORDER BY mr.last_sent DESC LIMIT 1) as last_sent
        FROM medicine_doses md
        JOIN medicines m ON md.medicine_id = m.id
        WHERE md.user_id = ? 
        AND md.dose_date = ?
        AND md.dose_time <= ?
        AND md.status = 'pending'
        ORDER BY md.dose_time
    ''', (g.user['id'], today, current_time)).fetchall()
    
    conn.close()
    
    # Check which doses haven't been notified recently (last 2 minutes)
    now = datetime.now()
    result = []
    for dose in pending_doses:
        last_notified = None
        if dose['last_sent']:
            try:
                last_notified = datetime.fromisoformat(dose['last_sent'])
            except:
                pass
        
        should_notify = True
        if last_notified:
            if (now - last_notified).total_seconds() < 120:  # 2 minutes
                should_notify = False
        
        if should_notify:
            result.append({
                'dose_id': dose['id'],
                'medicine_id': dose['medicine_id'],
                'name': dose['name'],
                'dosage': dose['dosage'],
                'frequency': dose['frequency'],
                'dose_time': dose['dose_time'],
                'dose_date': dose['dose_date']
            })
    
    return jsonify({'pending_doses': result})


@app.route("/api/notifications/mark-notified", methods=['POST'])
@login_required
def mark_dose_notified():
    """Mark a dose as notified (updates last_sent timestamp)."""
    data = request.get_json()
    if not data or 'dose_id' not in data:
        return jsonify({'error': 'dose_id required'}), 400
    
    dose_id = data['dose_id']
    conn = get_db()
    
    # Verify dose belongs to user and is pending
    dose = conn.execute(
        'SELECT * FROM medicine_doses WHERE id = ? AND user_id = ? AND status = ?',
        (dose_id, g.user['id'], 'pending')
    ).fetchone()
    
    if not dose:
        conn.close()
        return jsonify({'error': 'Dose not found or not pending'}), 404
    
    # Update last_sent in medicine_reminders
    now = datetime.now().isoformat()
    conn.execute('''
        INSERT OR REPLACE INTO medicine_reminders (medicine_id, user_id, reminder_time, days, enabled, last_sent)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (dose['medicine_id'], g.user['id'], dose['dose_time'], 
          json.dumps([0,1,2,3,4,5,6]), 1, now))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'notified_at': now})


@app.route("/api/notifications/vapid-key")
@login_required
def get_notification_vapid_key():
    """Return VAPID public key for push subscription."""
    return jsonify({'publicKey': VAPID_PUBLIC_KEY})


# ============ NOTIFICATION ACTION ROUTES ============

@app.route("/api/medicines/taken", methods=['POST'])
@login_required
def mark_medicine_taken_from_notification():
    """Mark medicine as taken from notification action."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Extract dose_id from notification tag (format: medicine-{dose_id})
    notification_tag = data.get('notificationTag', '')
    dose_id = None
    
    if notification_tag.startswith('medicine-'):
        try:
            dose_id = int(notification_tag.replace('medicine-', ''))
        except ValueError:
            pass
    
    if not dose_id:
        return jsonify({'error': 'Invalid notification tag'}), 400
    
    conn = get_db()
    
    # Verify dose belongs to user and is pending
    dose = conn.execute(
        'SELECT * FROM medicine_doses WHERE id = ? AND user_id = ? AND status = ?',
        (dose_id, g.user['id'], 'pending')
    ).fetchone()
    
    if not dose:
        conn.close()
        return jsonify({'error': 'Dose not found or already taken'}), 404
    
    # Mark as taken
    taken_at = datetime.now().isoformat()
    conn.execute(
        'UPDATE medicine_doses SET status = ?, taken_at = ? WHERE id = ?',
        ('taken', taken_at, dose_id)
    )
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'taken_at': taken_at})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)