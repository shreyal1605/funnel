import pandas as pd
import matplotlib
matplotlib.use('Agg')  # <--- THIS IS THE CRITICAL LINE
import matplotlib.pyplot as plt
import io
import base64
import sqlite3
from flask import Flask, render_template, redirect, url_for, request

app = Flask(__name__)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('project.db')
    cursor = conn.cursor()
    
    # 1. Accounts
    cursor.execute('CREATE TABLE IF NOT EXISTS accounts (user_id INTEGER PRIMARY KEY, username TEXT, password TEXT)')
    
    # 2. Activity (Table 2)
    cursor.execute('CREATE TABLE IF NOT EXISTS activity_log (user_id INTEGER, event_type TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)')
    
    # 3. Personal Info (Table 3) - MAKE SURE THIS MATCHES
    cursor.execute('''CREATE TABLE IF NOT EXISTS personal_info (
                        user_id INTEGER, fname TEXT, sname TEXT, email TEXT, 
                        address TEXT, pin TEXT, city TEXT, pay_mode TEXT)''')
    
    conn.commit()
    conn.close()
    print("✅ Database Initialized: All 3 tables created.")

init_db()

# This is the "Tracking" route for your buttons
@app.route('/track/<event_type>')
def track_event(event_type):
    conn = sqlite3.connect('project.db')
    cursor = conn.cursor()
    
    # Record the event in Table 2
    cursor.execute('INSERT INTO activity_log (user_id, event_type) VALUES (1, ?)', (event_type,))
    
    if event_type == 'purchase':
        # Use .get('name', 'default_value') to prevent crashes
        f = request.args.get('first_name', 'Unknown')
        s = request.args.get('surname', 'User')
        e = request.args.get('email', 'no-email')
        a = request.args.get('address', 'no-address')
        p = request.args.get('pincode', '000000')
        c = request.args.get('city', 'no-city')
        pm = request.args.get('pay_mode', 'COD')

        # Insert into Table 3
        cursor.execute('''INSERT INTO personal_info (user_id, fname, sname, email, address, pin, city, pay_mode) 
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (1, f, s, e, a, p, c, pm))
        
        print(f"✅ Purchase Recorded for: {f}") # This will show in your VS Code terminal
        conn.commit()
        conn.close()
        return redirect(url_for('thanks'))

    conn.commit()
    conn.close()
    return redirect(url_for('product_page'))

# --- ROUTES (The Pages) ---
@app.route('/')
def home():
    log_event(1, 'visit_website')
    return render_template('login.html')

@app.route('/login_process', methods=['POST'])
def login_process():
    username = request.form.get('username')
    password = request.form.get('password')

    ADMINUSER ='admin'
    ADMINPASS ='password123'
    # Simple logic: If username is 'admin', show the dashboard
    if username == ADMINUSER and password ==ADMINPASS:
        return redirect(url_for('admin_dashboard'))
    else:
        # Everyone else goes to the bag shop
        return redirect(url_for('product_page'))

@app.route('/product')
def product_page():
    log_event(1, 'view_product')
    return render_template('product.html')

@app.route('/admin')
def admin_dashboard():
    conn = sqlite3.connect('project.db')
    # Pull data from Table 2 for the Funnel
    df_events = pd.read_sql_query("SELECT event_type FROM activity_log", conn)
    # Pull data from Table 3 for the Payments
    df_payments = pd.read_sql_query("SELECT pay_mode FROM personal_info", conn)
    conn.close()

    if df_events.empty:
        return render_template('admin.html', funnel_url=None, pay_url=None)

    # --- THE 5 FUNNEL STAGES ---
    funnel_stages = ['visit_website', 'view_product', 'add_to_cart', 'enter_details', 'purchase']
    
    counts = df_events['event_type'].value_counts().reindex(funnel_stages).fillna(0)
    
    plt.figure(figsize=(10, 6))
    colors = ['#34495e', '#3498db', '#9b59b6', '#f1c40f', '#2ecc71'] # Dark to Bright
    
    bars = plt.bar(funnel_stages, counts.values, color=colors)
    
    # Add the actual numbers on top of each bar
    for bar in bars:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2, yval + 0.1, int(yval), ha='center', va='bottom')

    plt.title('E-Commerce Conversion Funnel', fontsize=16)
    plt.ylabel('Number of Actions')
    plt.xticks(rotation=10)
    
    funnel_url = plot_to_base64(plt)

    # --- PAYMENT PIE CHART (Table 3) ---
    pay_url = None
    if not df_payments.empty:
        pay_counts = df_payments['pay_mode'].value_counts()
        plt.figure(figsize=(6, 4))
        plt.pie(pay_counts.values, labels=pay_counts.index, autopct='%1.1f%%', colors=['#e67e22', '#1abc9c'])
        plt.title('Payment Methods')
        pay_url = plot_to_base64(plt)

    return render_template('admin.html', funnel_url=funnel_url, pay_url=pay_url)

def log_event(u_id, e_type):
    conn = sqlite3.connect('project.db')
    cursor = conn.cursor()
    cursor.execute('INSERT INTO activity_log (user_id, event_type) VALUES (?, ?)', (u_id, e_type))
    conn.commit()
    conn.close()

# Helper function to avoid repeating code
def plot_to_base64(plt_obj):
    img = io.BytesIO()
    plt_obj.savefig(img, format='png', bbox_inches='tight')
    img.seek(0)
    url = base64.b64encode(img.getvalue()).decode()
    plt_obj.close()
    return url


@app.route('/checkout_step')
def checkout_step():
    # When they arrive here, we record that they "Entered Details"
    conn = sqlite3.connect('project.db')
    cursor = conn.cursor()
    cursor.execute('INSERT INTO activity_log (user_id, event_type) VALUES (?, ?)', (1, 'enter_details'))
    conn.commit()
    conn.close()
    log_event(1, 'enter_details')
    return render_template('checkout.html')

@app.route('/thanks')
def thanks():
    return render_template('thank_you.html')

if __name__ == '__main__':
    app.run(debug=True)