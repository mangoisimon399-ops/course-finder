def run_app():
    import streamlit as st
    import math
    import time
    import os
    import io
    import sqlite3
    import re
    import json
    from difflib import SequenceMatcher
    from datetime import datetime
    from xml.sax.saxutils import escape
    import requests
    import uuid
    import hashlib
    import hmac
    from urllib.parse import quote
    from dotenv import load_dotenv
    
    # Import ReportLab elements for clean PDF compilation
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    
    # --- 1. ROBUST ENVIRONMENT LOADING ---
    current_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(current_dir, ".env")
    if os.path.exists(env_path):
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()
    
    # --- 2. KEY RETRIEVAL ---
    SECRET_KEY = os.getenv("INTASEND_SECRET")
    PUBLISHABLE_KEY = os.getenv("INTASEND_PUB")
    
    # --- 3. PAGE CONFIG ---
    st.set_page_config(page_title="KUCCPS Courses Eligibility portal", page_icon="🎓", layout="wide")

    # --- AGENT REFERRAL + ADMIN MANAGEMENT PORTAL ---
    # Prefer Render's persistent disk when it is mounted and writable.
    # If it is unavailable, fall back to a writable temporary directory so
    # the application can still start. The fallback is NOT persistent across
    # Render restarts/redeployments; attach a disk at /var/data to preserve data.
    configured_agent_dir = os.getenv("AGENT_DB_DIR", "").strip()
    agent_data_candidates = []
    if configured_agent_dir:
        agent_data_candidates.append(configured_agent_dir)
    agent_data_candidates.extend([
        "/var/data",
        os.path.join(current_dir, "data"),
        os.path.join("/tmp", "kuccps_course_finder_data"),
    ])

    AGENT_DB_DIR = None
    agent_dir_errors = []
    for candidate_dir in agent_data_candidates:
        try:
            os.makedirs(candidate_dir, exist_ok=True)
            if os.path.isdir(candidate_dir) and os.access(candidate_dir, os.W_OK):
                AGENT_DB_DIR = candidate_dir
                break
            agent_dir_errors.append(f"{candidate_dir}: directory is not writable")
        except OSError as exc:
            agent_dir_errors.append(f"{candidate_dir}: {exc}")

    if AGENT_DB_DIR is None:
        raise RuntimeError(
            "Unable to create a writable folder for agent records. "
            "Check the Render disk mount and AGENT_DB_DIR setting. Details: "
            + " | ".join(agent_dir_errors)
        )

    AGENT_DB = os.path.join(AGENT_DB_DIR, "agent_referrals.sqlite3")

    DIRECT_PRICE = 130.0
    SUPPORT_PHONE = "0788159013"

    def agent_db():
        conn = sqlite3.connect(AGENT_DB, timeout=20)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE COLLATE NOCASE NOT NULL,
            email TEXT UNIQUE COLLATE NOCASE NOT NULL, password_hash TEXT NOT NULL,
            referral_code TEXT UNIQUE NOT NULL, price REAL NOT NULL DEFAULT 130,
            status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS agent_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_id TEXT UNIQUE NOT NULL,
            agent_id INTEGER, student_phone TEXT, amount REAL NOT NULL,
            commission REAL NOT NULL, platform_share REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING', commission_status TEXT NOT NULL DEFAULT 'PENDING',
            created_at TEXT NOT NULL, completed_at TEXT,
            FOREIGN KEY(agent_id) REFERENCES agents(id))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS agent_payouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id INTEGER NOT NULL,
            amount REAL NOT NULL, note TEXT, paid_at TEXT NOT NULL,
            FOREIGN KEY(agent_id) REFERENCES agents(id))""")
        conn.commit()
        return conn

    def password_digest(password):
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 240000)
        return salt.hex() + '$' + digest.hex()

    def password_matches(password, stored):
        try:
            salt_hex, digest_hex = stored.split('$', 1)
            actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt_hex), 240000).hex()
            return hmac.compare_digest(actual, digest_hex)
        except Exception:
            return False

    def make_referral_code(username):
        return re.sub(r'[^A-Z0-9]', '', username.upper())[:8] + '-' + uuid.uuid4().hex[:6].upper()

    def portal_base_url():
        configured = os.getenv('APP_BASE_URL', '').strip().rstrip('/')
        if configured:
            return configured
        try:
            return str(st.context.url).split('?')[0].rstrip('/')
        except Exception:
            return ''

    def show_agent_portal():
        st.title('🤝 Agent Portal')
        st.caption('Register or sign in to manage your referrals and commissions.')
        conn = agent_db()
        tab_login, tab_register = st.tabs(['Agent Login', 'Create Agent Account'])
        with tab_login:
            with st.form('agent_login_form'):
                username = st.text_input('Username or email')
                password = st.text_input('Password', type='password')
                submitted = st.form_submit_button('Login', use_container_width=True)
            if submitted:
                row = conn.execute('SELECT * FROM agents WHERE username=? OR email=?', (username.strip(), username.strip())).fetchone()
                if row and row['status'] == 'active' and password_matches(password, row['password_hash']):
                    st.session_state['agent_logged_in_id'] = int(row['id'])
                    st.rerun()
                elif row and row['status'] != 'active':
                    st.error('Your agent account is not active. Please contact the administrator.')
                else:
                    st.error('Invalid login details.')
        with tab_register:
            with st.form('agent_register_form'):
                new_username = st.text_input('Choose a username')
                new_email = st.text_input('Email address')
                new_password = st.text_input('Create password', type='password')
                confirm_password = st.text_input('Confirm password', type='password')
                register = st.form_submit_button('Create Agent Account', use_container_width=True)
            if register:
                if not re.fullmatch(r'[A-Za-z0-9_.-]{3,30}', new_username.strip()):
                    st.error('Username must be 3–30 characters and use letters, numbers, dots, underscores or hyphens.')
                elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', new_email.strip()):
                    st.error('Enter a valid email address.')
                elif len(new_password) < 8:
                    st.error('Use a password with at least 8 characters.')
                elif new_password != confirm_password:
                    st.error('The passwords do not match.')
                else:
                    try:
                        code = make_referral_code(new_username.strip())
                        conn.execute('INSERT INTO agents(username,email,password_hash,referral_code,price,status,created_at) VALUES(?,?,?,?,?,?,?)',
                                     (new_username.strip(), new_email.strip().lower(), password_digest(new_password), code, DIRECT_PRICE, 'active', datetime.now().isoformat(timespec='seconds')))
                        conn.commit()
                        st.success('Agent account created. Sign in using your new credentials.')
                    except sqlite3.IntegrityError:
                        st.error('That username or email is already registered.')
        conn.close()
        st.divider()
        st.caption('Need help? Contact the administrator on WhatsApp.')
        st.link_button('WhatsApp Support', 'https://wa.me/254788159013?text=' + quote('Hello, I need assistance with the KUCCPS Course Finder agent portal.'), use_container_width=True)
        if st.button('Back to Student Course Finder'):
            st.query_params.clear(); st.rerun()

    def show_agent_dashboard(agent_id):
        conn = agent_db()
        agent = conn.execute('SELECT * FROM agents WHERE id=?', (agent_id,)).fetchone()
        if not agent or agent['status'] != 'active':
            st.session_state.pop('agent_logged_in_id', None)
            conn.close(); st.error('Agent account unavailable.'); st.stop()
        st.title('🤝 Agent Dashboard')
        st.write(f"Welcome, **{agent['username']}**")
        base = portal_base_url()
        referral_url = (base + '/?ref=' + quote(agent['referral_code'])) if base else ('Add `?ref=' + agent['referral_code'] + '` to your app URL')
        st.subheader('Your referral link')
        st.code(referral_url, language=None)
        st.caption('Share this link with students. Payments made through it are attributed to your account.')
        st.subheader('Set your selling price')
        with st.form('agent_price_form'):
            new_price = st.number_input('Student price (KSh)', min_value=1.0, max_value=100000.0, value=float(agent['price']), step=10.0)
            save_price = st.form_submit_button('Save selling price')
        if save_price:
            conn.execute('UPDATE agents SET price=? WHERE id=?', (float(new_price), agent_id)); conn.commit()
            st.success(f'Your selling price is now KSh {new_price:,.2f}.')
            st.rerun()
        total = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(amount),0) revenue, COALESCE(SUM(commission),0) earned, COALESCE(SUM(CASE WHEN commission_status='PENDING' AND status='COMPLETE' THEN commission ELSE 0 END),0) pending FROM agent_payments WHERE agent_id=? AND status='COMPLETE'", (agent_id,)).fetchone()
        paid_out = conn.execute('SELECT COALESCE(SUM(amount),0) amount FROM agent_payouts WHERE agent_id=?', (agent_id,)).fetchone()['amount']
        c1,c2,c3,c4 = st.columns(4)
        c1.metric('Successful students', int(total['n']))
        c2.metric('Sales revenue', f"KSh {total['revenue']:,.2f}")
        c3.metric('Commission earned (35%)', f"KSh {total['earned']:,.2f}")
        c4.metric('Paid out', f'KSh {paid_out:,.2f}')
        st.metric('Pending commission', f"KSh {total['pending']:,.2f}")
        rows = conn.execute('SELECT created_at, student_phone, amount, commission, status, commission_status FROM agent_payments WHERE agent_id=? ORDER BY id DESC LIMIT 300', (agent_id,)).fetchall()
        st.subheader('Your payment records')
        if rows:
            st.dataframe(
                [dict(r) for r in rows],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info('No referred student payments recorded yet.')
        st.divider()
        st.markdown('**Need support?** Contact the administrator directly.')
        st.link_button('Chat on WhatsApp: 0788159013', 'https://wa.me/254788159013?text=' + quote('Hello, I need assistance with my KUCCPS Course Finder agent account.'), use_container_width=True)
        if st.button('Logout', key='agent_logout'):
            st.session_state.pop('agent_logged_in_id', None); st.rerun()
        conn.close()

    def show_admin_portal():
        st.title('🔐 Administrator Portal')
        admin_user = os.getenv('ADMIN_USERNAME', '')
        admin_pass = os.getenv('ADMIN_PASSWORD', '')
        if not admin_user or not admin_pass:
            st.error('Admin login is not configured. Set ADMIN_USERNAME and ADMIN_PASSWORD in your deployment secrets or .env file.')
            st.stop()
        if not st.session_state.get('admin_authenticated'):
            with st.form('admin_login_form'):
                entered_user = st.text_input('Admin username')
                entered_pass = st.text_input('Admin password', type='password')
                login = st.form_submit_button('Admin Login', use_container_width=True)
            if login:
                if hmac.compare_digest(entered_user, admin_user) and hmac.compare_digest(entered_pass, admin_pass):
                    st.session_state['admin_authenticated'] = True; st.rerun()
                st.error('Invalid administrator credentials.')
            if st.button('Back to Student Course Finder'):
                st.query_params.clear(); st.rerun()
            st.stop()
        conn = agent_db()
        st.title('📊 Admin Dashboard')
        st.caption('Direct student price remains KSh 130. Agent prices are independently set by each agent.')
        payments = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(amount),0) gross, COALESCE(SUM(commission),0) commission, COALESCE(SUM(platform_share),0) platform FROM agent_payments WHERE status='COMPLETE'").fetchone()
        p1,p2,p3,p4 = st.columns(4)
        p1.metric('Successful payments', payments['n']); p2.metric('Gross revenue', f"KSh {payments['gross']:,.2f}")
        p3.metric('Agent commissions (35%)', f"KSh {payments['commission']:,.2f}"); p4.metric('Platform share (65%)', f"KSh {payments['platform']:,.2f}")
        st.subheader('Agent accounts')
        agents = conn.execute('SELECT id,username,email,referral_code,price,status,created_at FROM agents ORDER BY id DESC').fetchall()
        if agents:
            st.dataframe([dict(r) for r in agents], use_container_width=True, hide_index=True)
            chosen = st.selectbox('Select agent to manage', options=[int(r['id']) for r in agents], format_func=lambda x: next(f"{r['username']} ({r['email']})" for r in agents if int(r['id'])==x))
            chosen_row = conn.execute('SELECT * FROM agents WHERE id=?', (chosen,)).fetchone()
            col_a,col_b = st.columns(2)
            with col_a:
                new_status = st.selectbox('Account status', ['active','suspended'], index=0 if chosen_row['status']=='active' else 1)
                if st.button('Update agent status'):
                    conn.execute('UPDATE agents SET status=? WHERE id=?', (new_status, chosen)); conn.commit(); st.success('Agent status updated.'); st.rerun()
            with col_b:
                st.write(f"Current price: KSh {chosen_row['price']:,.2f}")
                if st.button('Reset agent password'):
                    st.info('Ask the agent to use a secure password-reset process; admin cannot view existing passwords.')
            pending = conn.execute("SELECT COALESCE(SUM(commission),0) v FROM agent_payments WHERE agent_id=? AND status='COMPLETE' AND commission_status='PENDING'", (chosen,)).fetchone()['v']
            st.metric('Selected agent pending commission', f'KSh {pending:,.2f}')
            if pending > 0 and st.button('Mark selected agent pending commissions as PAID'):
                conn.execute("UPDATE agent_payments SET commission_status='PAID' WHERE agent_id=? AND status='COMPLETE' AND commission_status='PENDING'", (chosen,))
                conn.execute('INSERT INTO agent_payouts(agent_id,amount,note,paid_at) VALUES(?,?,?,?)', (chosen,pending,'Marked paid by administrator',datetime.now().isoformat(timespec='seconds')))
                conn.commit(); st.success(f'Marked KSh {pending:,.2f} as paid.'); st.rerun()
        else:
            st.info('No agents have registered yet.')
        st.subheader('All payment records')
        all_payments = conn.execute("SELECT p.id,p.invoice_id,a.username AS agent,p.student_phone,p.amount,p.commission,p.platform_share,p.status,p.commission_status,p.created_at,p.completed_at FROM agent_payments p LEFT JOIN agents a ON a.id=p.agent_id ORDER BY p.id DESC LIMIT 2000").fetchall()
        if all_payments:
            st.dataframe(
                [dict(r) for r in all_payments],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info('No payments recorded yet.')
        st.subheader('Agent payout history')
        payouts = conn.execute('SELECT p.id,a.username,p.amount,p.note,p.paid_at FROM agent_payouts p JOIN agents a ON a.id=p.agent_id ORDER BY p.id DESC').fetchall()
        if payouts:
            st.dataframe(
                [dict(r) for r in payouts],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption('No payouts recorded yet.')
        if st.button('Admin Logout'):
            st.session_state['admin_authenticated'] = False; st.rerun()
        conn.close()

    # Portal URLs are intentionally not displayed on the student-facing page.
    portal_mode = st.query_params.get('portal', '')
    if portal_mode == 'agent':
        if st.session_state.get('agent_logged_in_id'):
            show_agent_dashboard(int(st.session_state['agent_logged_in_id']))
        else:
            show_agent_portal()
        st.stop()
    if portal_mode == 'admin':
        show_admin_portal()
        st.stop()

    # Record the referral code for this student session. Agent attribution is kept
    # server-side and copied to the payment record when IntaSend creates an invoice.
    referral_code = st.query_params.get('ref', '')
    active_agent_id = None
    if referral_code:
        referral_conn = agent_db()
        referral_agent = referral_conn.execute("SELECT id FROM agents WHERE referral_code=? AND status='active'", (referral_code,)).fetchone()
        referral_conn.close()
        if referral_agent:
            st.session_state['referral_agent_id'] = int(referral_agent['id'])
    active_agent_id = st.session_state.get('referral_agent_id')
    if active_agent_id:
        referral_conn = agent_db()
        active_agent = referral_conn.execute("SELECT price FROM agents WHERE id=? AND status='active'", (active_agent_id,)).fetchone()
        referral_conn.close()
        if not active_agent:
            st.session_state.pop('referral_agent_id', None); active_agent_id = None
            student_price = DIRECT_PRICE
        else:
            student_price = float(active_agent['price'])
    else:
        student_price = DIRECT_PRICE

    if not SECRET_KEY or not PUBLISHABLE_KEY:
        st.error("❌ **API Keys Not Detected!**")
        st.stop()
    
    # --- 4. DATA STRUCTURES ---
    subject_groups = {
        "Group I": ["English", "Kiswahili", "Mathematics"],
        "Group II": ["Chemistry", "Biology", "Physics",  "General Science"],
        "Group III": [ "Geography","History & Government", "CRE", "IRE", "HRE"],
        "Group IV": ["Business Studies", "Agriculture",  "Computer Studies", "Home Science", "Art & Design",  "Music"],
        "Group V": ["French", "Drawing and Design", "Wood Work", "Metal Work", "Arabic","Aviation Technology",  "German","Kenya Sign Language", "Building Construction" , "Power Mechanics", "Electricity"]
    }
    
    clusters = {
        1: {"name": "Law & Legal Studies", "req": ["English", "Kiswahili", "Mathematics", ["Group II", "Group III"]]},
        2: {"name": "Business, Hospitality & Management", "req": ["English", "Mathematics", ["Group II"], ["Group III", "Group IV"]]},
        3: {"name": "Social Sciences, Media & Arts", "req": ["English", "Kiswahili", "Mathematics", ["Group III", "Group II"]]},
        4: {"name": "Geosciences & Environmental Studies", "req": ["English", "Kiswahili", "Mathematics", "Geography"]},
        5: {"name": "Engineering & Technology", "req": ["Mathematics", "Physics", "English", "Chemistry"]},
        6: {"name": "Architecture & Construction", "req": ["Mathematics", "Physics", ("English", "Kiswahili"), "Geography"]},
        7: {"name": "Computing & Information Technology", "req": ["Mathematics", "English", "Chemistry", "Physics"]},
        8: {"name": "Agribusiness & Entrepreneurship", "req": ["Chemistry", "Biology", ("Mathematics", "Physics"), "English"]},
        9: {"name": "General & Biological Sciences", "req": ["Mathematics", "Biology", "Chemistry", ("English", "Kiswahili")]},
        10: {"name": "Actuarial Science, Math & Economics", "req": ["Mathematics", "English", ["Group II", "Group III"], ["Group IV","Group III"]]},
        11: {"name": "Design & Creative Arts", "req": ["English", "Kiswahili", "Mathematics",["Group IV","Group III"]]},
        12: {"name": "Sports Science & Physical Education", "req": ["English", "Kiswahili", "Mathematics", "Biology"]},
        13: {"name": "Medicine & Health Sciences", "req": [("Mathematics", "Physics"), "Biology", "Chemistry", "English"]},
        14: {"name": "History & Archaeology", "req": [("English", "Kiswahili"), ["Group II", "Group III"], "Mathematics", "History & Government"]},
        15: {"name": "Agriculture & Environmental Sciences", "req": ["Chemistry", "Biology", ("Mathematics", "Physics"), ["Group IV"]]}, 
        16: {"name": "Geography & Urban Studies", "req": ["English", ["Group II", "Group III"], "Mathematics", "Geography"]},
        17: {"name": "Languages & International Studies", "req": [("English", "Kiswahili"), ("French", "German", "Arabic"), "Mathematics", ["Group II", "Group III"]]},
        18: {"name": "Music & Performing Arts", "req": [("English", "Kiswahili"), ["Group II", "Group III"], "Mathematics", "Music"]},
        19: {"name": "Education & Teaching", "req": ["English", ["Group III", "Kiswahili"], "Mathematics", ["Group II"]]}, 
        20: {"name": "Religious & Theological Studies", "req": [("English", "Kiswahili"), ["Group III"], ["Group III"], ("CRE", "IRE", "HRE")]}
    }
    
    
    min_grades = {
        "Law (LLB)": {"cid": 1, "points": 46, "subs": [("English", "Kiswahili"),("Mathematics"),["Group III"]], "min_grade": 9},
        "Bachelor in Business Administration": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor in Business Administration, With IT": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Business and Office Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Business Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Business Management (Marine Business Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Business Management (Civil Aviation Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Arts (Business Studies, With IT)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Records Management and Information Technology)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Co-operative Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Co-operative Business": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Co-operative and Community Development": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Secretarial Management and Administration": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Technology (Office Administration and Technology)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Commerce": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Entrepreneurship": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Entrepreneurship & Small Business Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Entrepreneurship and Small Business": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Entrepreneurship and Small Enterprises Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Entrepreneurship)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Entrepreneurship Studies)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Entrepreneurship": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Procurement and Contract Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Procurement and Supply Chain Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Purchasing & Supplies Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Supply Chain Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Logistics and Supply Chain Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Procurement and Logistics Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Purchasing and Supplies Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Management Science)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Strategic Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Strategic Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in International Business Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Marketing With IT": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Co-operative and Entrepreneurship Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Library & Information Science": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Library and Information Studies": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Information Sciences": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Business Information and Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Information Sciences and Knowledge Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Information Studies)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Information Science": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Innovation Technology Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Business Information Technology": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Business Information Systems)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Technology (Business Information Technology)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Project Planning and Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science (Project Planning Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Project Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Project Planning and Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Human Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 2},
        "Bachelor of Human Resources Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 2},
        "Bachelor of Science (Human Resource Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Human Resource Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Science in Human Resource Management, With IT": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 6},
        "Bachelor of Hotel & Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Hotel Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Hotels and Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Catering & Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Ecotourism & Hospitality Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science in Ecotourism": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Eco-tourism and Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Eco-tourism, Hotel and Institution Management, With IT)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Hospitality & Tourism Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Hospitality Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Sustainable Tourism & Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Tourism & Hotel Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Travel & Tourism Operations Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science in Travel and Tourism Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Catering & Hotel Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Hotel and Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of International Tourism Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Hospitality and Tourism Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Tourism Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science in Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Technology (Institutional Catering and Accommodation)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Technology in Hotel & Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Tourism Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Travel and Tours Operations Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science in Food Service and Hospitality Management": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        "Bachelor of Science (Food service and Hospitality Management)": {"cid": 2, "points": 46, "subs": ["Mathematics", ["Group II", "Group III"]], "min_grade": 1},
        # --- CLUSTER 3: MEDIA, COMMUNICATION & LINGUISTICS ---
        "Bachelor of Applied Communication": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Applied Linguistics)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Communication & Media)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Drama and Theatre Studies, With IT)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (International Relations and Diplomacy, With IT)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (International Relations and Diplomacy)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts in Government and International Relations": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts in International Relations": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Language and Communication, With IT)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Linguistics, Media and Communication)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Linguistics)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Literature, With IT)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Literature)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts in Linguistics and Literature": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Theatre Arts & Film Technology)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Translation and Interpretation)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Communication & Journalism": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Communication and Media Studies": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Journalism & Mass Communication": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts in Communication and Journalism": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts in Communication Studies": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science (Communication and Public Relations)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science (Communication & Journalism)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science (Comm. & Public Relations)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Communication & Public Relations": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Communication and Public Relations": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science (Communication and Journalism)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Communication & Media Technology, With IT)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts (Communication and Media)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Broadcast Journalism": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Journalism": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Journalism and Mass Communication": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Corporate Communication and Management": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science (Corporate Communication and Management)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science (Media Science)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Technology (Journalism and Mass Communication)": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Film Animation": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Film Production and Animation": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Arts in Mass Communication": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Science in Mass Communication": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        "Bachelor of Mass Communication": {"cid": 3, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics"], "custom": {"English": 2, "Kiswahili": 2, "Mathematics": 1}},
        # --- CLUSTER 4: GEOSPATIAL & EARTH SCIENCES (MAT C+, PHY C+, GEO C) ---
        "Bachelor of Science (Geomatic & Geospatial Information Systems)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Geospatial Information Science and Remote Sensing)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Geospatial Information Science, With IT)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Technology (Geoinformation Technology)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Geospatial Engineering)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Engineering (Geospatial Engineering)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Applied Science (Geo-informatics)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Geomatic Engineering and Geospatial Information Systems)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Technology (Geospatial Engineering Technology)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Geospatial Information Science)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Spatial Management)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science in Geomatic Engineering and Geospatial Information Systems": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", "Geography"], "custom": {"Mathematics": 7, "Physics": 7, "Geography": 6}},
        "Bachelor of Science (Geophysical and Mineralogy)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science (Meteorology)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science (Astronomy and Astrophysics)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science in Mining Physics (Geophysics)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science (Earth Science, With IT)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science (Geology)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science (Geophysics)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science in Geophysics": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        "Bachelor of Science (Hydrology and Water Resources Management)": {"cid": 4, "points": 46, "subs": ["Mathematics", "Physics", ["Chemistry", "Geography"]], "custom": {"Mathematics": 7, "Physics": 7, "Chemistry": 6, "Geography": 6}},
        # --- CLUSTER 5: HEAVY ENGINEERING (ALL REQ C+ / 7) ---
        "Bachelor of Engineering (Aeronautical Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Chemical and Process Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Civil & Structural Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Civil and Structural Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Civil Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Civil Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Civil Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Electrical and Electronics Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Electrical and Electronic Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Electrical and Telecommunication Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Mechanical & Production Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Mechanical and Production Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Mechanical Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Industrial and Textile Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Mechatronic Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Electrical and Electronics Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Electrical & Electronics Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Water and Environmental Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Agricultural Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Telecommunication and Information Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Telecommunication and Information Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Electrical and Communication Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Electronic and Computer Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Electronic and Computer Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Mechanical and Industrial Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Mechanical & Manufacturing Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Mechanical Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Mechanical Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Electrical and Electronic Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Aerospace Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Engineering (Chemical Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Marine Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Marine Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Petroleum Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Mining and Mineral Process Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", ("English", "Kiswahili")], "min_grade": 7},
         # --- CLUSTER 5B: APPLIED CHEMISTRY (MIXED REQ: MAT C / PHY C / CHE C+) ---
        "Bachelor of Science (Analytical Chemistry With Management)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science in Analytical Chemistry": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science (Analytical Chemistry)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science in Analytical Chemistry With Computing": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science Chemistry (Inorganic, Physical and Organic Options)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Technology in Applied Chemistry (Analytical & Industrial Options)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science (Industrial Chemistry With Management)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science (Industrial Chemistry, With IT)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science in Industrial Chemistry": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science (Industrial Chemistry)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Science (Petroleum Chemistry)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
        "Bachelor of Technology (Industrial and Applied Chemistry)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "custom": {"Mathematics": 6, "Physics": 6, "Chemistry": 7}},
         # --- CLUSTER 5C: RENEWABLE ENERGY & CONTROLS (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science (Control and Instrumentation)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Instrumentation & Control)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Control and Instrumentation": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Microprocessor Technology and Instrumentation)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Instrumentation & Control Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Telecommunication & Information Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Manufacturing Engineering & Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Applied Optics and Lasers)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Electronics)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science Engineering Physics": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Engineering Physics": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Applied Bioengineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Applied Bioengineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Biomedical Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Renewable Energy and Environmental Physics)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Renewable Energy and Environmental Physics": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Renewable Energy)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Renewable Energy Technology and Management)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Renewable Energy and Bio-fuels Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Renewable Energy and Biofuels Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Energy Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 6},
        # --- CLUSTER 5D: BIOSYSTEMS ENGINEERING (ALL REQ C+ / 7) ---
        "Bachelor of Science (Agricultural and Biosystems Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", "Biology"], "min_grade": 7},
        "Bachelor of Engineering (Agricultural & Bio-systems Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", "Biology"], "min_grade": 7},
        "Bachelor of Science (Agricultural & Biosystems Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", "Biology"], "min_grade": 7},
        "Bachelor of Science in Agricultural and Biosystems Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry", "Biology"], "min_grade": 7},
         # --- CLUSTER 5E: TECHNOLOGY SPECIALIZED TRACKS (ALL REQ C+ / 7) ---
        "Bachelor of Technology (Civil Engineering Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Technology in Electrical and Electronic Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Technology in Medical Engineering": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Industrial Technology": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Science (Renewable Energy and Technology)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Science in Renewable Energy and Technology": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Technology in Renewable Energy & Environmental Physics": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        "Bachelor of Technology (Chemical Engineering)": {"cid": 5, "points": 46, "subs": ["Mathematics", "Physics", "Chemistry"], "min_grade": 7},
        # --- CLUSTER 5F: EDUCATION IN TECHNOLOGY (ALL REQ C+ / 7) ---
        "Bachelor of Education in Technology (Civil Engineering)": {"cid": 5, "points": 46, "subs": ["Physics", "Mathematics", "Chemistry"], "min_grade": 7},
        "Bachelor of Education in Technology (Mechanical Engineering)": {"cid": 5, "points": 46, "subs": ["Physics", "Mathematics", "Chemistry"], "min_grade": 7},
        "Bachelor of Education in Technology (Electrical & Electronics Engineering)": {"cid": 5, "points": 46, "subs": ["Physics", "Mathematics", "Chemistry"], "min_grade": 7},
        # --- CLUSTER 6A: ARCHITECTURE & QUANTITY SURVEYING (ALL REQ C+ / 7) ---
        "Bachelor of Architectural Studies/Bachelor of Architecture": {"cid": 6, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Architecture": {"cid": 6, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Architectural Technology": {"cid": 6, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Landscape Architecture": {"cid": 6, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Quantity Surveying": {"cid": 6, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Quantity Surveying)": {"cid": 6, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "min_grade": 7},
        # --- CLUSTER 6B: PLANNING & CONSTRUCTION MANAGEMENT (MIXED REQ) ---
        "Bachelor of Arts (Planning)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Arts (Spatial Planning)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Arts (Design)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Technology (Design)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Technology (Building Construction)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Construction Management": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Science (Construction Management)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Science (Construction Management)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of The Built Environment (Construction Management)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of The Built Environment (Urban and Regional Planning)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Arts (Urban and Regional Planning, With IT)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        "Bachelor of Science (Urban Design and Development)": {"cid": 6, "points": 46, "subs": [("English", "Kiswahili"), "Mathematics", "Geography"], "custom": {"English": 7, "Kiswahili": 7, "Mathematics": 6, "Geography": 6}},
        # --- CLUSTER 6C: REAL ESTATE & LAND ADMINISTRATION (MAT A C+ / 7) ---
        "Bachelor of Real Estate": {"cid": 6, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Real Estate)": {"cid": 6, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Technology (Real Estate and Property Management)": {"cid": 6, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Land Administration)": {"cid": 6, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
         # --- CLUSTER 7A: CORE COMPUTER SCIENCE (MIXED REQ) ---
        "Bachelor of Science (Computer Science)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Computer Science": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Applied Computer Science)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Applied Computer Science": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Applied Physics and Computer Science": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Software Engineering": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Computer Technology)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Computer Technology": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Technology Computer Systems)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Computer Information Systems": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Mathematics & Computer Science)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Electronics and Computer Systems)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Mathematics and Computer Science": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Statistics & Computer Science": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Technology (Communication and Computer Networks)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Applied Computer Science": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Computer Security and Forensics)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Computer Security and Forensics": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 7, "English": 6, "Kiswahili": 6}},
         # --- CLUSTER 7B: APPLIED COMPUTING & STATISTICS (MIXED REQ) ---
        "Bachelor of Science (Applied Statistics With Computing)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Applied Statistics With Computing": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Mathematics and Computing)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Statistics & Programming)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Applied Statistics With Programming)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Statistics and Programming": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Informatics and Mathematics)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Business Computing)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Business Computing": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science in Informatics": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Informatics)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Biometry and Informatics)": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science Statistics and Information Technology": {"cid": 7, "points": 46, "subs": ["Mathematics", "Physics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "Physics": 6, "English": 6, "Kiswahili": 6}},
        # --- CLUSTER 7C: INFORMATION TECHNOLOGY (ALL REQ C PLAIN / 6) ---
        "Bachelor of Information Technology": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Information Technology)": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Information Technology": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Technology (Information Technology)": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Computer Technology": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Information and Communication Technology)": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Technology in Information & Communication Technology": {"cid": 7, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
         # --- CLUSTER 8A: AGRIBUSINESS & AGRICULTURAL ECONOMICS (MIXED REQ) ---
        "Bachelor of Science (Agribusiness)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Agribusiness Management": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agribusiness Management)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science Agribusiness Management": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agricultural Resource Management)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science in Agribusiness Management and Marketing": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science in Agri-Business Management": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science in Agricultural Resource Economics and Management": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science Agribusiness Management and Enterprise Development": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agribusiness Management)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agri Business Management)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agribusiness Management & Trade)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science Management and Trade": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agribusiness Management, With IT)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agricultural Economics & Resource Management)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agricultural Economics, With IT)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agribusiness Economics and Food Industry Management)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agricultural Economics and Rural Development)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agricultural Economics and Rural Development)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science (Agricultural Economics)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science in Agricultural Economics": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        "Bachelor of Science in Agricultural Resource Management": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", ("Agriculture", "Business Studies")], "custom": {"Mathematics": 6, "Biology": 6, "Agriculture": 7, "Business Studies": 7}},
        # --- CLUSTER 8B: PURE SCIENCE BASICS (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science": {"cid": 8, "points": 46, "subs": ["Mathematics", ("Biology", "Chemistry", "Physics")], "min_grade": 6},
        "Bachelor of Science (Basic Science, With IT)": {"cid": 8, "points": 46, "subs": ["Mathematics", ("Biology", "Chemistry", "Physics")], "min_grade": 6},
        "Bachelor of Science (B.Sc)": {"cid": 8, "points": 46, "subs": ["Mathematics", ("Biology", "Chemistry", "Physics")], "min_grade": 6},
        # --- CLUSTER 8C: BIOLOGICAL SCIENCES (MIXED REQ) ---
        "Bachelor of Science in Biology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Biological Sciences)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Applied Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Applied Biology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Technology (Applied Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Microbiology and Biotechnology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Microbiology and Biotechnology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Microbiology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Microbiology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Biology (Botany or Zoology Option)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science Industrial Biotechnology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Technology (Biotechnology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Technology in Industrial Microbiology & Biotechnology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Biotechnology and Biosafety": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Forensic Science)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Biosciences": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Medical Microbiology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Medical Biochemistry)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Cellular and Molecular Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Molecular & Cellular Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Entomology and Parasitology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Biotechnology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Biotechnology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Conservation Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Genomic Sciences)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Forensic Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Genomic Science": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Zoology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Zoology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Molecular Biology and Forensic Technology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Botany)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Biochemistry and Molecular Biology)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Biochemistry and Molecular Biology": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science (Biochemistry)": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        "Bachelor of Science in Biochemistry": {"cid": 8, "points": 46, "subs": ["Mathematics", "Biology", "Chemistry"], "custom": {"Mathematics": 6, "Biology": 7, "Chemistry": 6}},
        # --- CLUSTER 9A: GENERAL BASIC SCIENCES (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science": {"cid": 9, "points": 46, "subs": ["Mathematics", ("Biology", "Chemistry", "Physics")], "min_grade": 6},
        "Bachelor of Science (Basic Science, With IT)": {"cid": 9, "points": 46, "subs": ["Mathematics", ("Biology", "Chemistry", "Physics")], "min_grade": 6},
        "Bachelor of Science (B.Sc)": {"cid": 9, "points": 46, "subs": ["Mathematics", ("Biology", "Chemistry", "Physics")], "min_grade": 6},
        # --- CLUSTER 9C: PHYSICAL SCIENCES (MIXED REQ) ---
        "Bachelor of Science (Physics)": {"cid": 9, "points": 46, "subs": ["Mathematics", "Physics"], "custom": {"Mathematics": 6, "Physics": 7}},
        "Bachelor of Science in Physics": {"cid": 9, "points": 46, "subs": ["Mathematics", "Physics"], "custom": {"Mathematics": 6, "Physics": 7}},
        "Bachelor of Science (Physics, With IT)": {"cid": 9, "points": 46, "subs": ["Mathematics", "Physics"], "custom": {"Mathematics": 6, "Physics": 7}},
        "Bachelor of Technology (Technical and Applied Physics)": {"cid": 9, "points": 46, "subs": ["Mathematics", "Physics"], "custom": {"Mathematics": 6, "Physics": 7}},
        "Bachelor of Technology in Applied Physics (Electronics & Instrumentation Options)": {"cid": 9, "points": 46, "subs": ["Mathematics", "Physics"], "custom": {"Mathematics": 6, "Physics": 7}},
        # --- CLUSTER 9D: CHEMICAL SCIENCES (MIXED REQ) ---
        "Bachelor of Science (Chemistry)": {"cid": 9, "points": 46, "subs": ["Mathematics", "Chemistry"], "custom": {"Mathematics": 6, "Chemistry": 7}},
        "Bachelor of Science in Chemistry": {"cid": 9, "points": 46, "subs": ["Mathematics", "Chemistry"], "custom": {"Mathematics": 6, "Chemistry": 7}},
        "Bachelor of Science (Environmental Chemistry)": {"cid": 9, "points": 46, "subs": ["Mathematics", "Chemistry"], "custom": {"Mathematics": 6, "Chemistry": 7}},
        # --- CLUSTER 10A: MATHEMATICAL ECONOMICS (MIXED REQ) ---
        "Bachelor of Science (Economics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Science (Accountancy)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "custom": {"Mathematics": 7, "English": 6, "Kiswahili": 6}},
        # --- CLUSTER 10B: APPLIED ECONOMICS & SOCIOLOGY (ALL REQ C PLAIN / 6) ---
        "Bachelor of Economics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts (Economics & Sociology)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Economics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Economics & Statistics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Economics & Statistics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Economics and Statistics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Economics and Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Economics & Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Mathematics and Economics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Mathematics and Economics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Mathematics & Business Studies, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Economics & Finance": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Economics (Economics & Finance, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Economics and Finance": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Finance": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Finance)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts (Economics and Sociology)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts in Economics and Sociology": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts (Economics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts in Economics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Economics, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts (History & Economics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Arts (History and Economics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Financial Engineering)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Mathematics and Finance and Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Mathematics & Economics, With IT": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Financial Economics": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Mathematics and Finance": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Operations Research)": {"cid": 10, "points": 46, "subs": ["Mathematics", ("English", "Kiswahili")], "min_grade": 6},
        # --- CLUSTER 10C: ACTUARIAL & ADVANCED STATISTICS (ALL REQ C+ / 7) ---
        "Bachelor of Actuarial Science": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science in Actuarial Science": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Actuarial Science)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Actuarial Science With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Financial Engineering)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Applied Statistics, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Applied Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science in Applied Statistics": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Technology (Applied Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Mathematics and Economics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Mathematics & Business Studies, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science in Mathematics (Pure Mathematics, Applied Mathemat": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Mathematics & Economics, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science in Mathematics and Finance and Statistics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Industrial Mathematics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Mathematical Sciences, With IT)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science (Mathematics)": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        "Bachelor of Science in Mathematics": {"cid": 10, "points": 46, "subs": ["Mathematics"], "min_grade": 7},
        # --- CLUSTER 11A: CLOTHING, TEXTILES & DESIGN (ALL REQ C PLAIN / 6) ---
        "Bachelor of Arts (Interior Design, With IT)": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
        "Bachelor of Science (Apparel & Fashion Technology)": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
        "Bachelor of Science (Fashion Design & Marketing)": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
        "Bachelor of Science in Fashion Design and Marketing": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
        "Bachelor of Arts (Textiles, Apparel Design and Fashion Merchandising, With": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
        "Bachelor of Science (Clothing Textile & Interior Design)": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
        "Bachelor of Science (Fashion Design and Textile Technology)": {"cid": 11, "points": 46, "subs": ["Chemistry", ("Mathematics", "Physics"), ("Biology", "Home Science")], "min_grade": 6},
         # --- CLUSTER 12A: SPORTS & EXERCISE SCIENCE (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science (Health Promotion and Sports Science)": {"cid": 12, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 6},
        "Bachelor of Science (Exercise & Sport Science)": {"cid": 12, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 6},
        "Bachelor of Science (Recreation and Sports Management)": {"cid": 12, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 6},
        "Bachelor of Sports Science & Management": {"cid": 12, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 6},
        "Bachelor of Sports Management": {"cid": 12, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 6},
        # --- CLUSTER 13A: DENTAL & MEDICAL SURGERY (ALL REQ B PLAIN / 8) ---
        "Bachelor of Dental Surgery": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 8},
        "Bachelor of Medicine & Bachelor of Surgery (M.B.Ch.B)": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 8},
        "Bachelor of Medicine and Bachelor of Surgery (M.B.Ch.B)": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 8},
        "Bachelor of Medicine and Bachelor of Surgery (With IT)": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 8},
        # --- CLUSTER 13B: PHARMACY, NURSING & PUBLIC HEALTH (ALL REQ C+ / 7) ---
        "Bachelor of Pharmacy": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Pharmaceutical Sciences, With IT)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Environmental Health)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Environmental Health": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science of Environmental Health Sciences (Public Health)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Optometry and Vision Sciences)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Physical Therapy)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Physiotherapy": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Physiotherapy": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Public Health, With IT)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Public Health": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Public Health)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Nursing, With IT)": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Nursing)": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Nursing": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Nursing Science)": {"cid": 13, "points": 60, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Medical Laboratory Science & Technology)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Medical Laboratory Sciences)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Medical Laboratory)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Medical Laboratory Sciences": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Technology (Medical Laboratory Sciences)": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Clinical Medicine and Community Health": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science Clinical Medicine": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Clinical Medicine, Surgery and Community Health": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Midwifery with Reproductive Health": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Occupational Therapy": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Population Health": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Community Health and Development)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Community Health and Development": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Community Health Education": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Population Health)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science (Community Health & Development)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Community Health": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Global Health and Empathics": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Science in Health Systems Management": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        "Bachelor of Health Services Management": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 7},
        # --- CLUSTER 13C: COMMUNITY SAFETY & PUBLIC HEALTH BASICS (ALL REQ C PLAIN / 6) ---
        "Bachelor of Technology (Community and Public Health)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Occupational Health & Safety)": {"cid": 13, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics"), ("English", "Kiswahili")], "min_grade": 6},
        # --- CLUSTER 13D: VETERINARY MEDICINE TRACK (ALL REQ C+ / 7) ---
        "Bachelor of Veterinary Medicine": {"cid": 13, "points": 53, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Agriculture")], "min_grade": 7},
        # --- CLUSTER 13E: BIOSTATISTICS (MIXED REQ) ---
        "Bachelor of Science (Biostatistics)": {"cid": 13, "points": 53, "subs": ["Biology", "Mathematics"], "custom": {"Biology": 5, "Mathematics": 7}},
        "Bachelor of Science in Biostatistics": {"cid": 13, "points": 53, "subs": ["Biology", "Mathematics"], "custom": {"Biology": 5, "Mathematics": 7}},
        "Bachelor of Science in Epidemiology and Biostatistics": {"cid": 13, "points": 53, "subs": ["Biology", "Mathematics"], "custom": {"Biology": 5, "Mathematics": 7}},
        # --- CLUSTER 13F: BIOMEDICAL & LABORATORY TECHNOLOGY (ALL REQ C+ / 7) ---
        "Bachelor of Science (Biomedical Science and Technology)": {"cid": 13, "points": 53, "subs": ["Biology", ("Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science in Biomedical Science and Technology": {"cid": 13, "points": 53, "subs": ["Biology", ("Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science (Biomedical Science & Technology)": {"cid": 13, "points": 53, "subs": ["Biology", ("Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science (Laboratory Sciences)": {"cid": 13, "points": 53, "subs": ["Biology", ("Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Technology (Science Laboratory Technology)": {"cid": 13, "points": 53, "subs": ["Biology", ("Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science (Medical Psychology)": {"cid": 13, "points": 53, "subs": ["Biology", ("Mathematics", "Physics")], "min_grade": 7},
        # --- CLUSTER 13G: HEALTH RECORDS & INFORMATICS (MIXED REQ) ---
        "Bachelor of Science (Health Records and Informatics)": {"cid": 13, "points": 53, "subs": [("Biology", "General Science"), "Mathematics", ("English", "Kiswahili"), ("Physics", "Chemistry", "Physical Science")], "custom": {"Biology": 5, "General Science": 5, "Mathematics": 6, "English": 7, "Kiswahili": 7, "Physics": 6, "Chemistry": 6, "Physical Science": 6}},
        "Bachelor of Science in Health Records and Information Management": {"cid": 13, "points": 53, "subs": [("Biology", "General Science"), "Mathematics", ("English", "Kiswahili"), ("Physics", "Chemistry", "Physical Science")], "custom": {"Biology": 5, "General Science": 5, "Mathematics": 6, "English": 7, "Kiswahili": 7, "Physics": 6, "Chemistry": 6, "Physical Science": 6}},
        "Bachelor of Science (Health Records & Information Management)": {"cid": 13, "points": 53, "subs": [("Biology", "General Science"), "Mathematics", ("English", "Kiswahili"), ("Physics", "Chemistry", "Physical Science")], "custom": {"Biology": 5, "General Science": 5, "Mathematics": 6, "English": 7, "Kiswahili": 7, "Physics": 6, "Chemistry": 6, "Physical Science": 6}},
        "Bachelor of Science (Health Records and Information Management, with IT)": {"cid": 13, "points": 53, "subs": [("Biology", "General Science"), "Mathematics", ("English", "Kiswahili"), ("Physics", "Chemistry", "Physical Science")], "custom": {"Biology": 5, "General Science": 5, "Mathematics": 6, "English": 7, "Kiswahili": 7, "Physics": 6, "Chemistry": 6, "Physical Science": 6}},
        "Bachelor of Science in Health Records Management & Informatics": {"cid": 13, "points": 53, "subs": [("Biology", "General Science"), "Mathematics", ("English", "Kiswahili"), ("Physics", "Chemistry", "Physical Science")], "custom": {"Biology": 5, "General Science": 5, "Mathematics": 6, "English": 7, "Kiswahili": 7, "Physics": 6, "Chemistry": 6, "Physical Science": 6}},
         # --- CLUSTER 14A: HISTORY & ARCHAEOLOGY TRACKS (MIXED REQ) ---
        "Bachelor of Arts (History and Archaeology)": {"cid": 14, "points": 46, "subs": ["History", ("English", "Kiswahili")], "custom": {"History": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Arts (History)": {"cid": 14, "points": 46, "subs": ["History", ("English", "Kiswahili")], "custom": {"History": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Arts (History and Archaeology, With IT)": {"cid": 14, "points": 46, "subs": ["History", ("English", "Kiswahili")], "custom": {"History": 7, "English": 6, "Kiswahili": 6}},
        "Bachelor of Arts in History & International Studies": {"cid": 14, "points": 46, "subs": ["History", ("English", "Kiswahili")], "custom": {"History": 7, "English": 6, "Kiswahili": 6}},
        # --- CLUSTER 15A: ANIMAL HEALTH & PRODUCTION (ALL REQ C+ / 7) ---
        "Bachelor of Science (Animal Health & Production)": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science (Animal Health, Production & Processing)": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science in Animal Health Management": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science (Animal Health and Production)": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science (Animal Production & Health Management)": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science in Animal Production": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        "Bachelor of Science in Applied Animal Laboratory Science": {"cid": 15, "points": 46, "subs": ["Biology", ("Chemistry", "Mathematics", "Physics")], "min_grade": 7},
        # --- CLUSTER 15B: ANIMAL SCIENCE MANAGEMENT (MIXED REQ) ---
        "Bachelor of Science (Animal Science & Management)": {"cid": 15, "points": 46, "subs": ["Biology", ("Mathematics", "Physics", "Chemistry")], "custom": {"Biology": 7, "Mathematics": 5, "Physics": 5, "Chemistry": 5}},
        "Bachelor of Science (Animal Science, With IT)": {"cid": 15, "points": 46, "subs": ["Biology", ("Mathematics", "Physics", "Chemistry")], "custom": {"Biology": 7, "Mathematics": 5, "Physics": 5, "Chemistry": 5}},
        "Bachelor of Science in Animal Science": {"cid": 15, "points": 46, "subs": ["Biology", ("Mathematics", "Physics", "Chemistry")], "custom": {"Biology": 7, "Mathematics": 5, "Physics": 5, "Chemistry": 5}},
        "Bachelor of Science in Animal Science & Technology": {"cid": 15, "points": 46, "subs": ["Biology", ("Mathematics", "Physics", "Chemistry")], "custom": {"Biology": 7, "Mathematics": 5, "Physics": 5, "Chemistry": 5}},
        "Bachelor of Science in Animal Products Technology": {"cid": 15, "points": 46, "subs": ["Biology", ("Mathematics", "Physics", "Chemistry")], "custom": {"Biology": 7, "Mathematics": 5, "Physics": 5, "Chemistry": 5}},
        # --- CLUSTER 15C: FOOD NUTRITION & DIETETICS (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science (Food Nutrition and Dietetics)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Food Science and Nutrition)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Nutrition and Dietetics, With IT)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Food Nutrition & Dietetics)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Food Science & Nutrition)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Food, Nutrition & Dietetics)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Food Nutrition and Dietetics": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science (Human Nutrition and Dietetics)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Food Science and Nutrition": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Science in Human Nutrition and Dietetics": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        "Bachelor of Technology (Nutrition and Dietetics)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry", ("Mathematics", "Physics", "Geography"), ("English", "Kiswahili")], "min_grade": 6},
        # --- CLUSTER 15D: FISHERIES & MARINE SCIENCES (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science (Fisheries and Aquaculture Management)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science Fisheries Management and Aquaculture Technology": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Coastal & Marine Resource Management)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Fisheries & Aquatic Sciences)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Fisheries and Oceanography": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Maritime Management (Commercial)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Applied Aquatic Science)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Fisheries and Aquaculture, With IT)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Fisheries and Aquaculture": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science (Marine Biology & Fisheries)": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Aquaculture and Fisheries Technology": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        "Bachelor of Science in Marine Resource Management": {"cid": 15, "points": 46, "subs": ["Biology", "Chemistry"], "min_grade": 6},
        # --- CLUSTER 15E: FOOD PROCESSING & TECHNOLOGY (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science (Food Processing Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        "Bachelor of Science in Food Science & Technology": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        "Bachelor of Science (Food Science & Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        "Bachelor of Science (Food Science and Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        "Bachelor of Science (Food Science and Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        "Bachelor of Science (Food Security)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        "Bachelor of Science in Food Technology & Quality Assurance": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture", "Home Science"), "Chemistry", "Mathematics"], "min_grade": 6},
        # --- CLUSTER 15F: ENVIRONMENTAL & EARTH SCIENCES (ALL REQ C+ / 7) ---
        "Bachelor of Environmental Science": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Studies": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science in Environmental Studies": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Studies (Arts)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Studies (Science)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science in Environmental Science": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science (Environmental Resource Conservation)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science (Bio-resources Management and Conservation)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Education": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Technology (Environmental Resource Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science (Environmental Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science (Environmental Science, With IT)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science (Environmental Science)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science in Environmental Science and Technology": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Sciences": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Studies (Community Development)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Planning & Development Management": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Environmental Studies and Community Development": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Science in Environment, Lands and Sustainable Development": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        "Bachelor of Arts (Disaster Management, With IT)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), ("Chemistry", "Geography")], "min_grade": 7},
        # --- CLUSTER 15G: FORESTRY, DRYLAND & AGRO-BIOLOGY (ALL REQ C PLAIN / 6) ---
        "Bachelor of Science in Natural Resources": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Natural Resource Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Natural Resources Management": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Nutraceutical Science and Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Nutraceutical Science and Technology": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Utilization & Sustainability of Arid Lands (Usal)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Wildlife Enterprises & Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Wildlife Enterprise & Management": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Natural Resource Management": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Soil Environment & Land Use Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Environmental Horticulture & Landscaping Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Forestry)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Horticulture)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Horticulture": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Horticultural Science & Management": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science Horticulture": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Horticultural Science & Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Horticulture, With IT)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Range Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Bio-resources Management and Conservation)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Integrated Forest Resources Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Natural Products)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Natural Resources Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Soil Science, With IT)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Wildlife Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Agricultural Biotechnology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Agriculture": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Sustainable Energy & Climate Change Systems)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Fisheries and Aquaculture": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Agriculture and Biotechnology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Agroforestry & Rural Development)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Aquatic Resources Conservation and Development, With IT)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Climate Change and Sustainability, With IT)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Crop Improvement & Protection)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Dryland, Agriculture & Enterprise Development)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Dryland Animal Science)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Seed Science & Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Waste Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Water Resource Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science in Ethno botany": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Agriculture & Human Ecology Extension)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Agriculture)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Agriculture and Enterprise Development)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Dairy Technology & Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Leather Technology)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Soil Science)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Soils & Land Use Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Water and Environment Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Wood Science and Industrial Processes)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        "Bachelor of Science (Leather Technology Management)": {"cid": 15, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry", ("Mathematics", "Physics", "Geography")], "min_grade": 6},
        # --- CLUSTER 16A: GEOGRAPHY & NATURAL RESOURCE MANAGEMENT (C+ / 7) ---
        "Bachelor of Arts (Geography)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Geography)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Geography and Economics)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Arts (Kiswahili and Geography)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Geography and Natural Resource Management, With IT)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Dryland Agriculture)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Environmental Conservation and Natural Resources Management)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Agronomy, With IT)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science in Water and Environment Management": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Land Resource Management)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science (Land Resource Planning & Management)": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        "Bachelor of Science in Land Resource Planning & Management": {"cid": 16, "points": 46, "subs": ["Geography", "Mathematics"], "min_grade": 7},
        # --- CLUSTER 17A: FOREIGN LANGUAGES (C+ / 7) ---
        "Bachelor of Arts (French)": {"cid": 17, "points": 46, "subs": [("French", "German"), "English", "Kiswahili"], "min_grade": 7},
        "Bachelor of Arts (French, With IT)": {"cid": 17, "points": 46, "subs": [("French", "German"), "English", "Kiswahili"], "min_grade": 7},
        "Bachelor of Arts (German)": {"cid": 17, "points": 46, "subs": [("French", "German"), "English", "Kiswahili"], "min_grade": 7},
        # --- CLUSTER 18A: MUSIC (C+ / 7) ---
        "Bachelor of Arts (Music)": {"cid": 18, "points": 46, "subs": ["Music", "English", "Kiswahili"], "min_grade": 7},
        "Bachelor of Arts (Music, With IT)": {"cid": 18, "points": 46, "subs": ["Music", "English", "Kiswahili"], "min_grade": 7},
        "Bachelor of Music": {"cid": 18, "points": 46, "subs": ["Music", "English", "Kiswahili"], "min_grade": 7},
        "Bachelor of Music (Technology)": {"cid": 18, "points": 46, "subs": ["Music", "English", "Kiswahili"], "min_grade": 7},
        # --- CLUSTER 19A: GENERAL EDUCATION (SCIENCE) (C+ / 7) ---
        "Bachelor of Education (Science)": {"cid": 19, "points": 46, "subs": [("Mathematics", "Physics", "Chemistry", "Biology")], "min_grade": 7},
        "Bachelor of Science with Education": {"cid": 19, "points": 46, "subs": [("Mathematics", "Physics", "Chemistry", "Biology")], "min_grade": 7},
        "Bachelor of Education (Science, With IT)": {"cid": 19, "points": 46, "subs": [("Mathematics", "Physics", "Chemistry", "Biology")], "min_grade": 7},
        "Bachelor of Education (Science with IT)": {"cid": 19, "points": 46, "subs": [("Mathematics", "Physics", "Chemistry", "Biology")], "min_grade": 7},
        # --- CLUSTER 19B TO 19K: SPECIALIZED EDUCATION & ARTS (C+ / 7) ---
        "Bachelor of Education (Arts)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili", "Mathematics"), ("History & Government", "Geography", "CRE", "IRE", "HRE")], "min_grade": 7},
        "Bachelor of Education (Arts) Fine Art": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), "Art and Design"], "min_grade": 7},
        "Bachelor of Education (Arts) With Guidance and Counselling": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), ("History & Government", "Geography")], "min_grade": 7},
        "Bachelor of Education (Arts, With IT)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), ("History & Government", "Geography")], "min_grade": 7},
        "Bachelor of Education (Guidance and Counselling)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), ("History & Government", "Geography")], "min_grade": 7},
        "Bachelor of Education (Home Science and Technology)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), "Home Science"], "min_grade": 7},
        "Bachelor of Education (Library Science)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), "History & Government"], "min_grade": 7},
        "Bachelor of Education Arts (Home Economics)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), "Home Science"], "min_grade": 7},
        "Bachelor of Education Arts": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), ("History & Government", "Geography")], "min_grade": 7},
        "Bachelor of Education Arts (With Education)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), ("History & Government", "Geography")], "min_grade": 7},
        "Bachelor of Education Arts(Business Studies)": {"cid": 19, "points": 46, "subs": [("English", "Kiswahili"), "Business Studies"], "min_grade": 7},
        "Bachelor of Education (Physical Education and Sports)": {"cid": 19, "points": 46, "subs": [("Biology", "General Science"), "English"], "min_grade": 7},
        "Bachelor of Education (Physical Education)": {"cid": 19, "points": 46, "subs": [("Biology", "General Science"), "English"], "min_grade": 7},
        "Bachelor of Education (Special Needs Education - Secondary Option)": {"cid": 19, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 7},
        "Bachelor of Education (Special Needs Education)": {"cid": 19, "points": 46, "subs": [("Biology", "General Science"), "Mathematics"], "min_grade": 7},
        "Bachelor of Education (Visual and Performing Arts)": {"cid": 19, "points": 46, "subs": [("French", "German", "Music"), "English"], "min_grade": 7},
        "Bachelor of Education (French)": {"cid": 19, "points": 46, "subs": ["French", "English"], "min_grade": 7},
        "Bachelor of Education (French, With IT)": {"cid": 19, "points": 46, "subs": ["French", "English"], "min_grade": 7},
        "Bachelor of Education (Music)": {"cid": 19, "points": 46, "subs": ["Music", "English"], "min_grade": 7},
        "Bachelor of Education (Music, With IT)": {"cid": 19, "points": 46, "subs": ["Music", "English"], "min_grade": 7},
        "Bachelor of Education (German)": {"cid": 19, "points": 46, "subs": ["German", "English"], "min_grade": 7},
        "Bachelor of Education (Arts) German": {"cid": 19, "points": 46, "subs": ["German", "English"], "min_grade": 7},
        "Bachelor of Agricultural Education & Extension": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Science Agricultural Education and Extension": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Science in Agricultural Extension": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Science in Agricultural Education and Extension": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Science Agricultural Extension and Education": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Science (Agricultural Extension Education)": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Science (Agricultural Education and Extension)": {"cid": 19, "points": 46, "subs": [("Biology", "Agriculture"), "Chemistry"], "min_grade": 7},
        "Bachelor of Education (Computer Studies)": {"cid": 19, "points": 46, "subs": ["Computer Studies", "Mathematics"], "min_grade": 7},
        "Bachelor of Education (ICT)": {"cid": 19, "points": 46, "subs": ["Computer Studies", "Mathematics"], "min_grade": 7},
        "Bachelor of Education (Early Childhood Development Education)": {"cid": 19, "points": 46, "subs": [("Biology", "Chemistry"), "Agriculture"], "min_grade": 7},
        # --- CLUSTER 20A: RELIGIOUS STUDIES, THEOLOGY & SOCIAL WORK (C PLAIN / 6) ---
        "Bachelor of Arts (Religion, With IT)": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Arts (Religious Studies)": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Arts (Sociology & Religion)": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Arts in Intercultural Studies": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Arts in Biblical Studies": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Arts in Sociology and Religious Studies": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Arts (Theology, With IT)": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6},
        "Bachelor of Theology": {"cid": 20, "points": 46, "subs": [("CRE", "IRE", "HRE"), "English"], "min_grade": 6}
        
    }
    
    artisan_trades = ["Artisan in Electrical Installation", "Artisan in Masonry & Building", "Artisan in Plumbing", "Artisan in Food & Beverage","cert_plumbing","Welding","motorvehicle mechanic"]
    grade_map = {'A': 12, 'A-': 11, 'B+': 10, 'B': 9, 'B-': 8, 'C+': 7, 'C': 6, 'C-': 5, 'D+': 4, 'D': 3, 'D-': 2, 'E': 1}
    reverse_grade_map = {v: k for k, v in grade_map.items()}
    
    # --- 5. LOGIC FUNCTIONS ---
    def find_best_from_groups(groups, user_grades, used):
        best_sub, best_pts = None, -1
        for g_name in groups:
            if g_name in subject_groups:
                for sub in subject_groups[g_name]:
                    if sub in user_grades and sub not in used:
                        if user_grades[sub] > best_pts:
                            best_pts, best_sub = user_grades[sub], sub
        return best_sub, best_pts
    
    def check_eligibility(rule, agg_points, user_grades):
        if agg_points < rule["points"]: return False
        for req in rule["subs"]:
            if isinstance(req, tuple):
                avail = [user_grades[s] for s in req if s in user_grades]
                if not avail or max(avail) < rule.get("min_grade", 0): return False
            elif isinstance(req, list):
                res_sub, res_pts = find_best_from_groups(req, user_grades, [])
                if not res_sub or res_pts < rule.get("min_grade", 0): return False
            else:
                if req not in user_grades: return False
                thr = rule.get("custom", {}).get(req, rule.get("min_grade", 0))
                if user_grades[req] < thr: return False
        return True
    
    # --- KUCCPS UNIVERSITY CUT-OFF DATABASE SUPPORT ---
    DB_PATH = os.path.join(current_dir, "kuccps_cutoffs.sqlite3")
    # Display the comparison as 2026, using the latest (2024) column in the supplied PDF.
    DISPLAY_CUTOFF_YEAR = 2026
    SOURCE_CUTOFF_YEAR = 2024

    # --- CACHED KMTC AND TVET DATABASE ELIGIBILITY SUPPORT ---
    # Read each relatively static reference table once, then filter in Python for
    # each student. This avoids opening SQLite repeatedly and avoids one query per
    # eligible TVET programme.
    @st.cache_data(ttl=3600, show_spinner=False)
    def _load_kmtc_rows(db_mtime):
        if not os.path.exists(DB_PATH):
            return []
        try:
            with sqlite3.connect(DB_PATH, timeout=10) as conn:
                conn.execute("PRAGMA query_only = ON")
                return conn.execute("""
                    SELECT programme_name, min_mean_grade, min_mean_points,
                           requirements_json, MIN(requirements_text),
                           GROUP_CONCAT(campus, ' | '), GROUP_CONCAT(programme_code, ' | ')
                    FROM kmtc_programmes
                    GROUP BY programme_name, min_mean_grade, min_mean_points, requirements_json
                    ORDER BY programme_name
                """).fetchall()
        except sqlite3.Error:
            return []

    @st.cache_data(ttl=3600, show_spinner=False)
    def _load_tvet_rows(db_mtime):
        if not os.path.exists(DB_PATH):
            return [], {}
        try:
            with sqlite3.connect(DB_PATH, timeout=10) as conn:
                conn.execute("PRAGMA query_only = ON")
                rules = conn.execute("""
                    SELECT rule_id, programme_name, level, variant, min_mean_grade,
                           min_mean_points, requirements_json, source_document, source_year, notes
                    FROM tvet_rules
                    ORDER BY level, programme_name, variant
                """).fetchall()
                option_rows = conn.execute("""
                    SELECT rule_id, institution_name, listed_programme_name,
                           programme_code, legacy_mean_grade, source_page
                    FROM tvet_institution_options
                    ORDER BY rule_id, institution_name, listed_programme_name
                """).fetchall()
            options_by_rule = {}
            for row in option_rows:
                options_by_rule.setdefault(row[0], []).append({
                    "institution": row[1], "programme": row[2], "code": row[3],
                    "legacy_mean": row[4], "page": row[5]
                })
            return rules, options_by_rule
        except sqlite3.Error:
            return [], {}

    def _database_version():
        try:
            return os.path.getmtime(DB_PATH)
        except OSError:
            return 0

    def requirement_groups_are_met(requirements_json, grades):
        try:
            groups = json.loads(requirements_json or "[]")
        except (TypeError, json.JSONDecodeError):
            return False
        for group in groups:
            threshold = grade_map.get(str(group.get("min_grade", "")).upper(), 99)
            required_count = int(group.get("count", 1))
            eligible_subjects = {
                subject for subject in group.get("any_of", [])
                if subject in grades and grades[subject] >= threshold
            }
            if len(eligible_subjects) < required_count:
                return False
        return True

    def get_kmtc_eligible_programmes(grades, aggregate_points):
        rows = _load_kmtc_rows(_database_version())
        eligible = []
        for row in rows:
            name, mean_label, mean_points, req_json, req_text, campuses, codes = row
            if aggregate_points < int(mean_points) * 7:
                continue
            if requirement_groups_are_met(req_json, grades):
                eligible.append({
                    "name": name, "mean": mean_label, "campuses": campuses or "",
                    "codes": codes or "", "requirements": req_text or ""
                })
        return eligible

    def get_tvet_eligible_programmes(grades, aggregate_points, level=None):
        rows, options_by_rule = _load_tvet_rows(_database_version())
        grouped = {}
        for row in rows:
            (rule_id, name, rule_level, variant, mean_label, mean_points,
             req_json, source_doc, source_year, notes) = row
            if level and rule_level != level:
                continue
            key = (name, rule_level)
            grouped.setdefault(key, []).append({
                "rule_id": rule_id, "variant": variant or "", "mean": mean_label,
                "mean_points": int(mean_points), "requirements_json": req_json,
                "source": source_doc, "source_year": int(source_year), "notes": notes or ""
            })

        results = []
        for (name, rule_level), variants in grouped.items():
            passed = [v for v in variants
                      if aggregate_points >= v["mean_points"] * 7
                      and requirement_groups_are_met(v["requirements_json"], grades)]
            if not passed:
                continue
            # Preserve the previous behaviour: institutions are attached for all
            # variants of a qualifying programme category, not just the passed variant.
            institutions = []
            for variant in variants:
                institutions.extend(options_by_rule.get(variant["rule_id"], []))
            # Remove duplicate institution/programme combinations without changing order.
            seen = set()
            unique_institutions = []
            for item in institutions:
                identity = (item["institution"], item["programme"], item["code"], item["legacy_mean"], item["page"])
                if identity not in seen:
                    seen.add(identity)
                    unique_institutions.append(item)
            unique_institutions.sort(key=lambda item: (item["institution"], item["programme"]))
            results.append({
                "name": name, "level": rule_level,
                "mean": min(passed, key=lambda x: x["mean_points"])["mean"],
                "variants": [v["variant"] for v in passed if v["variant"]],
                "institutions": unique_institutions,
                "source": passed[0]["source"], "source_year": passed[0]["source_year"],
                "notes": passed[0]["notes"]
            })
        return results


    # Add an entry here if a course in min_grades uses a different name
    # from the official programme name/group in the KUCCPS cut-off document.
    COURSE_GROUP_OVERRIDES = {
        "Law (LLB)": "BACHELOR OF LAWS (LL.B.)",
        "Bachelor in Business Administration": "BACHELOR IN BUSINESS ADMINISTRATION",
    }

    def normalize_course_name(value):
        value = str(value or "").upper()
        value = re.sub(r"[^A-Z0-9 ]", " ", value)
        ignored = {"BACHELOR", "BACHELORS", "OF", "IN", "THE", "WITH", "AND", "A", "FOR"}
        return " ".join(word for word in value.split() if word not in ignored)

    def course_name_score(left, right):
        a, b = normalize_course_name(left), normalize_course_name(right)
        if not a or not b:
            return 0.0
        seq_score = SequenceMatcher(None, a, b).ratio()
        wa, wb = set(a.split()), set(b.split())
        token_score = len(wa & wb) / max(1, len(wa | wb))
        # A short course label may be contained in a longer official title.
        containment_score = 0.86 if (wa and wb and (wa <= wb or wb <= wa)) else 0.0
        return max(seq_score, token_score, containment_score)

    @st.cache_data(ttl=3600, show_spinner=False)
    def _load_university_groups(db_mtime):
        if not os.path.exists(DB_PATH):
            return []
        try:
            with sqlite3.connect(DB_PATH, timeout=10) as conn:
                conn.execute("PRAGMA query_only = ON")
                return [r[0] for r in conn.execute(
                    "SELECT DISTINCT programme_group FROM programmes ORDER BY programme_group"
                ).fetchall()]
        except sqlite3.Error:
            return []

    @st.cache_data(ttl=3600, show_spinner=False)
    def _load_university_group_rows(selected_group, source_year, db_mtime):
        if not os.path.exists(DB_PATH):
            return None
        try:
            with sqlite3.connect(DB_PATH, timeout=10) as conn:
                conn.execute("PRAGMA query_only = ON")
                return conn.execute("""
                    SELECT p.programme_code, p.institution, p.programme_name,
                           c.cutoff_points, c.raw_cutoff, c.was_imputed
                    FROM programmes p
                    JOIN programme_cutoffs c ON c.programme_code = p.programme_code
                    WHERE p.programme_group = ? AND c.year = ?
                    ORDER BY c.cutoff_points DESC, p.institution
                """, (selected_group, source_year)).fetchall()
        except sqlite3.Error:
            return None

    def get_university_cutoffs(course_name, student_points):
        """Use cached programme groups and cached per-group cutoff rows."""
        if not os.path.exists(DB_PATH):
            return {"database_missing": True, "group": None, "rows": [], "matched": []}

        db_version = _database_version()
        groups = _load_university_groups(db_version)
        override = COURSE_GROUP_OVERRIDES.get(course_name)
        if override:
            selected_group = override
        else:
            selected_group = max(groups, key=lambda g: course_name_score(course_name, g), default=None)
            if selected_group and course_name_score(course_name, selected_group) < 0.72:
                selected_group = None

        if not selected_group:
            return {"database_missing": False, "group": None, "rows": [], "matched": []}

        raw_rows = _load_university_group_rows(selected_group, SOURCE_CUTOFF_YEAR, db_version)
        if raw_rows is None:
            return {"database_missing": True, "group": None, "rows": [], "matched": []}
        rows = [
            {"code": r[0], "institution": r[1], "programme": r[2],
             "cutoff": r[3], "raw_cutoff": r[4], "imputed": bool(r[5])}
            for r in raw_rows if r[3] is not None
        ]
        matched = [r for r in rows if student_points >= r["cutoff"]]
        return {"database_missing": False, "group": selected_group,
                "rows": rows, "matched": matched}

    def show_university_cutoff_results(course_name, student_points):
        result = get_university_cutoffs(course_name, student_points)
        if result["database_missing"]:
            st.error("University cut-off database not found or could not be read. Run setup_kuccps_database.py and keep kuccps_cutoffs.sqlite3 beside this program.")
            return
        if not result["group"] or not result["rows"]:
            st.caption("No matching university programme record was found in the supplied KUCCPS cut-off document. The course is still shown as meeting the programme's subject/aggregate requirements.")
            return

        st.caption(f"KUCCPS programme record: {result['group']} | {DISPLAY_CUTOFF_YEAR} comparison")
        if result["matched"]:
            st.success(f"Your estimated cluster weight meets the recorded cut-off at {len(result['matched'])} university/universities.")
        else:
            st.info("You meet the course's minimum subject and aggregate requirements, but your cluster points do not meet any university cut-off recorded for this course in the available KUCCPS data.")

        table_rows = []
        for row in result["rows"]:
            table_rows.append({
                "University": row["institution"],
                "Programme": row["programme"],
                "Cut-off points": f"{row['cutoff']:.3f}" + ("*" if row["imputed"] else ""),
                "Your cluster points": f"{student_points:.3f}",
                "Comparison": "Meets cut-off" if row in result["matched"] else "Below cut-off",
            })
        st.dataframe(table_rows, use_container_width=True, hide_index=True)
        if any(r["imputed"] for r in result["rows"]):
            st.caption("* An estimated cut-off: the original document had a dash, so the highest valid cut-off among universities offering the same programme in the same programme group was used.")

    def generate_pdf_report(user_grades, calc_clusters, agg_pts):
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
        story = []
        
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=20, textColor=colors.HexColor('#002b49'), spaceAfter=15, alignment=1)
        section_style = ParagraphStyle('SectionStyle', parent=styles['Heading2'], fontSize=14, textColor=colors.HexColor('#005587'), spaceBefore=12, spaceAfter=8)
        body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=10, leading=14)
        caption_style = ParagraphStyle('CaptionStyle', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#555555'), leftIndent=15)
        header_cell_style = ParagraphStyle('HeaderCellStyle', parent=styles['Normal'], fontSize=10, fontName='Helvetica-Bold', textColor=colors.white)
        
        story.append(Paragraph("KCSE CAREER & COURSE ELIGIBILITY REPORT", title_style))
        story.append(Paragraph(f"<b>Generated On:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/><b>Aggregate Points:</b> {agg_pts} / 84", body_style))
        story.append(Spacer(1, 15))
        
        story.append(Paragraph("1. Subject Grading Summary", section_style))
        table_data = [[Paragraph("Subject", header_cell_style), Paragraph("Grade Entered", header_cell_style)]]
        for sub, score in user_grades.items():
            table_data.append([Paragraph(escape(sub), body_style), Paragraph(reverse_grade_map.get(score, str(score)), body_style)])
        
        perf_table = Table(table_data, colWidths=[300, 150])
        perf_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#002b49')),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9f9f9')])
        ]))
        story.append(perf_table)
        story.append(Spacer(1, 15))
        
        story.append(Paragraph("2. Calculated Cluster Weights", section_style))
        cluster_data = [[Paragraph("Cluster ID & Domain", header_cell_style), Paragraph("Calculated Weight", header_cell_style)]]
        for cid, weight in calc_clusters.items():
            if weight > 0:
                cluster_name = clusters.get(cid, {}).get('name', f"Cluster {cid}")
                cluster_data.append([Paragraph(escape(f"C{cid}: {cluster_name}"), body_style), Paragraph(f"{weight:.3f}", body_style)])
        
        if len(cluster_data) > 1:
            cluster_table = Table(cluster_data, colWidths=[350, 100])
            cluster_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#005587')),
                ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9f9f9')])
            ]))
            story.append(cluster_table)
        else:
            story.append(Paragraph("No cluster weights calculated (Requires Minimum Aggregate Points of 46).", body_style))
        
        story.append(Spacer(1, 15))
        story.append(Paragraph("3. Qualified Higher Education Programs", section_style))
        
        has_content = False
        if agg_pts >= 46:
            story.append(Paragraph("<b>• University Degree Courses:</b>", body_style))
            for name, rule in min_grades.items():
                if check_eligibility(rule, agg_pts, user_grades):
                    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {escape(name)}", body_style))
                    cid_link = rule.get('cid')
                    w = calc_clusters.get(cid_link, 0.0)
                    if w > 0:
                        story.append(Paragraph(escape(f"Est. Cluster Weight: {w:.2f}"), caption_style))
                        cutoff_result = get_university_cutoffs(name, w)
                        if cutoff_result.get("group") and cutoff_result.get("rows"):
                            story.append(Paragraph(escape(f"University cut-off comparison ({DISPLAY_CUTOFF_YEAR}) — {cutoff_result['group']}:"), caption_style))
                            if cutoff_result.get("matched"):
                                for uni in cutoff_result["matched"]:
                                    suffix = " (estimated)" if uni["imputed"] else ""
                                    story.append(Paragraph(escape(f"Meets: {uni['institution']} — {uni['cutoff']:.3f}{suffix}"), caption_style))
                            else:
                                story.append(Paragraph("No university cut-off matched your cluster points in the available KUCCPS data.", caption_style))
                        else:
                            story.append(Paragraph("No matching university cut-off record found in the database.", caption_style))
                    has_content = True
            story.append(Spacer(1, 5))
                    
        story.append(Paragraph("<b>• Kenya Medical Training College (KMTC) Programmes:</b>", body_style))
        kmtc_results = get_kmtc_eligible_programmes(user_grades, agg_pts)
        if kmtc_results:
            for item in kmtc_results:
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {escape(item['name'])} ({escape(item['mean'])})", body_style))
                story.append(Paragraph(f"Campuses: {escape(item['campuses'])} | Programme codes: {escape(item['codes'])}", caption_style))
            has_content = True
        else:
            story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;No KMTC programmes matched the entered mean grade and subject requirements.", body_style))
        story.append(Spacer(1, 5))

        story.append(Paragraph("<b>• TVET Diploma and Certificate Programmes:</b>", body_style))
        tvet_results = get_tvet_eligible_programmes(user_grades, agg_pts)
        if tvet_results:
            for item in tvet_results:
                variant_text = f" — {', '.join(item['variants'])}" if item["variants"] else ""
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {escape(item['name'])} ({escape(item['level'])}){escape(variant_text)} — minimum mean grade {escape(item['mean'])}", body_style))
                if item["notes"]:
                    story.append(Paragraph(escape(item["notes"]), caption_style))
                if item["institutions"]:
                    for option in item["institutions"]:
                        story.append(Paragraph(
                            f"Institution: {escape(option['institution'])} | Listed programme: {escape(option['programme'])}",
                            caption_style
                        ))
                else:
                    story.append(Paragraph("No institution was listed for this programme in the supplied 2020/21 diploma document; this result confirms qualification against the supplied minimum requirements only.", caption_style))
            story.append(Paragraph("Institution listings are taken from the 2020/21 KUCCPS diploma document and may not represent current intakes. Confirm current availability before applying.", caption_style))
            has_content = True
        else:
            story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;No TVET diploma or certificate programmes matched the entered mean grade and subject requirements.", body_style))
        story.append(Spacer(1, 5))

        if agg_pts < 32:
            story.append(Paragraph("<b>• Artisan & Trade Courses:</b>", body_style))
            for trade in artisan_trades:
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {escape(trade)}", body_style))
                has_content = True

        if not has_content:
            story.append(Paragraph("Please complete your performance results entry to populate programs list.", body_style))
            
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
    
    # --- 6. UI SECTION ---
    st.title(":blue[🎓 KUCCPS CAREER & COURSE NAVIGATOR GUIDE KENYA]")
    # --- SAFE CSS INJECTION ---
    st.markdown("""
    <style>
        .program-card {
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 12px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
            font-family: 'Segoe UI', sans-serif;
        }
        .degree-card {
            background: linear-gradient(135deg, #eef9f6 0%, #d8f3dc 100%);
            border-left: 6px solid #2e7d32;
        }
        .degree-title {
            color: #1b5e20;
            font-weight: bold;
        }
        .kmtc-card {
            background: linear-gradient(135deg, #e0f2f1 0%, #b2dfdb 100%);
            border-left: 6px solid #004d40;
        }
        .kmtc-title {
            color: #004d40;
            font-weight: bold;
        }
        .tvet-card {
            background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%);
            border-left: 6px solid #1565c0;
        }
        .tvet-title {
            color: #0d47a1;
            font-weight: bold;
        }
        .artisan-card {
            background: linear-gradient(135deg, #f1f8e9 0%, #dcedc8 100%);
            border-left: 6px solid #558b2f;
        }
        .artisan-title {
            color: #33691e;
            font-weight: bold;
        }
        .meta-text {
            font-size: 0.85rem;
            color: #455a64;
            margin-top: 4px;
        }
    </style>
    """, unsafe_allow_html=True)
    
    if 'paid' not in st.session_state: st.session_state.paid = False
    
    with st.container(border=True):
        st.markdown("### 📝 :green[Follow the steps below to discover the courses you qualify for and check your cluster points]")

        
        # Step A: Select total number of subjects taken
        num_subjects_taken = st.selectbox("**Select the number of subjects you did during KCSE:**", [7, 8, 9], index=1)
        
        st.markdown(f"### :orange[Step 1: Select all the subjects you did in KCSE. Then, scroll down ⬇️⬇️ and select the grade you got for each selected subject:]")
        
        # Count how many are currently checked across all groups to enforce limit dynamically
        total_checked = 0
        for group_name, subjects in subject_groups.items():
            for sub in subjects:
                if st.session_state.get(f"chk_{sub}", False):
                    total_checked += 1

        selected_subjects = []
        for group_name, subjects in subject_groups.items():
            st.markdown(f"#### **{group_name}**")
            cols = st.columns(len(subjects))
            for idx, sub in enumerate(subjects):
                with cols[idx]:
                    current_state = st.session_state.get(f"chk_{sub}", False)
                    # If max limit is reached and this one isn't checked, disable it
                    disable_checkbox = (total_checked >= num_subjects_taken) and not current_state
                    checked = st.checkbox(sub, key=f"chk_{sub}", disabled=disable_checkbox)
                    if checked:
                        selected_subjects.append(sub)
        
        if len(selected_subjects) < 7:
            user_grades = {}
            st.info(f"💡 Please select at least 7 subjects (currently selected: {len(selected_subjects)}) to proceed to grade entry.")
        else:
         st.markdown(
        "### :orange[Step 2: Select the grade you got for each selected subject below:]"
    )

    # High-visibility styling for selected pills
    st.markdown("""
        <style>
        /* Make selected pill punchy and highly visible */
        div[data-baseweb="tag"] span, 
        div[data-testid="stPills"] button[aria-selected="true"] {
            background-color: #ff4b4b !important; /* Bright primary color */
            color: white !important;
            font-size: 16px !important;
            font-weight: 700 !important;
            border: 2px solid #ff4b4b !important;
        }
        
        /* Make unselected pills look clean and easy to tap */
        div[data-testid="stPills"] button[aria-selected="false"] {
            background-color: #f0f2f6 !important;
            color: #31333F !important;
            font-weight: 500 !important;
        }
        </style>
    """, unsafe_allow_html=True)

    user_grades = {}

    for sub in selected_subjects:
        # Default grade state
        if f"selected_grade_{sub}" not in st.session_state:
            st.session_state[f"selected_grade_{sub}"] = list(grade_map.keys())[0]

        st.markdown(
            f"""
            <div style="font-size: 18px; font-weight: 600; margin-top: 15px;">
                {sub} <span style="color:red;">*</span>
            </div>
            """,
            unsafe_allow_html=True
        )

        # Using st.pills for a cleaner, modern button layout
        selected_option = st.pills(
            "Grade",
            options=list(grade_map.keys()),
            key=f"selected_grade_{sub}",
            label_visibility="collapsed"
        )

        if selected_option is None:
            selected_option = list(grade_map.keys())[0]

        user_grades[sub] = grade_map[selected_option]
        
        st.divider()
        
    # --- OFFICIAL DYNAMIC KUCCPS 7-SUBJECT AGGREGATE CALCULATION ---
    agg_pts = 0
    if len(user_grades) >= 7:
        math_points = user_grades.get("Mathematics", 0)
        eng_points = user_grades.get("English", 0)
        kis_points = user_grades.get("Kiswahili", 0)
        
        if eng_points >= kis_points:
            chosen_lang = "English"
            lang_points = eng_points
        else:
            chosen_lang = "Kiswahili"
            lang_points = kis_points
            
        remaining_pool = []
        for sub, pts in user_grades.items():
            if sub != "Mathematics" and sub != chosen_lang:
                remaining_pool.append(pts)
                
        remaining_pool.sort(reverse=True)
        top_five_remaining = remaining_pool[:5]
        agg_pts = math_points + lang_points + sum(top_five_remaining)
        
        st.success(f"📊 **Calculated Aggregate KCSE points:** {agg_pts} / 84 Points")
    else:
        st.info("💡 Please complete selecting and filling in at least 7 subjects above to compute your aggregate score dynamically.")
    
    # Payment Logic
    if "paid" not in st.session_state:
        st.session_state.paid = False
    if "pending_invoice_id" not in st.session_state:
        st.session_state.pending_invoice_id = None
    # Keep the phone number and the last payment outcome across Streamlit reruns.
    if "mpesa_phone" not in st.session_state:
        st.session_state.mpesa_phone = ""
    if "payment_notice" not in st.session_state:
        st.session_state.payment_notice = None

    INTASEND_API_BASE = "https://api.intasend.com/api/v1"
    INTASEND_HEADERS = {
        "Authorization": f"Bearer {SECRET_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    def check_intasend_payment(invoice_id):
        """Check an existing invoice; never initiate another payment here."""
        response = requests.post(
            f"{INTASEND_API_BASE}/payment/status/",
            headers=INTASEND_HEADERS,
            json={"invoice_id": invoice_id},
            timeout=(8, 20),
        )
        response.raise_for_status()
        payload = response.json()
        invoice = payload.get("invoice") or {}
        return invoice.get("state", "UNKNOWN")

    if not st.session_state.paid:
        st.info(f"**Ensure your KCSE results are entered accurately, then pay KSh {student_price:,.2f} to unlock your Career Report.**")

    # Custom CSS to fix input text visibility and keep elements bold
    st.markdown("""
        <style>
        div[data-testid="stTextInput"] {
            border: 2px solid #FF9800 !important;
            border-radius: 8px !important;
            padding: 4px !important;
            background-color: #262730 !important;
        }
        div[data-testid="stTextInput"] input {
            color: #FFFFFF !important;
            background-color: #1E1E24 !important;
            font-size: 20px !important;
            font-weight: bold !important;
            text-align: center !important;
        }
        div[data-testid="stTextInput"] input::placeholder {
            color: #A0A0A0 !important; opacity: 1;
        }
        div.stButton > button[kind="primary"] {
            background-color: #FF9800 !important; color: white !important;
            font-weight: bold !important; font-size: 22px !important;
            height: 3.2em !important; border-radius: 8px !important;
            border: none !important;
            box-shadow: 0px 4px 15px rgba(255, 152, 0, 0.4) !important;
            transition: all 0.3s ease-in-out !important;
        }
        div.stButton > button[kind="primary"]:hover {
            background-color: #E68A00 !important; transform: scale(1.01) !important;
            box-shadow: 0px 6px 20px rgba(255, 152, 0, 0.6) !important;
        }
        </style>
    """, unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("<h3 style='color: #FF9800; margin-bottom: 5px; text-align: center;'>🔑 Step 3: Enter Payment Details</h3>", unsafe_allow_html=True)
        st.markdown(f"<p style='text-align: center; font-weight: 500;'>Enter your M-Pesa phone number below then click <b>Unlock Report-KES{student_price:,.2f}</b>:</p>", unsafe_allow_html=True)

        # Show the result of the previous attempt after the app returns to the
        # phone-number form. This notice survives the rerun triggered below.
        if st.session_state.get("payment_notice") and not st.session_state.pending_invoice_id:
            st.warning(st.session_state.payment_notice)

        if st.session_state.pending_invoice_id:
            st.info(
                f"Payment request submitted. Reference: "
                f"{st.session_state.pending_invoice_id}. "
                "Complete the M-Pesa prompt on your phone. "
                "This page will check your payment automatically every few seconds."
            )

            # Streamlit fragment polls IntaSend in the background without
            # requiring the student to press a status-check button.
            @st.fragment(run_every="3s")
            def automatic_payment_check():
                invoice_id = st.session_state.get("pending_invoice_id")
                if not invoice_id or st.session_state.get("paid", False):
                    return

                try:
                    state = check_intasend_payment(invoice_id)

                    if state == "COMPLETE":
                        ledger_conn = agent_db()
                        ledger_conn.execute("UPDATE agent_payments SET status='COMPLETE', completed_at=? WHERE invoice_id=?", (datetime.now().isoformat(timespec='seconds'), invoice_id))
                        ledger_conn.commit(); ledger_conn.close()
                        st.session_state.paid = True
                        st.session_state.pending_invoice_id = None
                        st.session_state.payment_notice = None
                        st.success("Payment confirmed. Opening your results...")
                        st.rerun()
                    elif str(state).upper() in {
                        "FAILED", "CANCELED", "CANCELLED", "EXPIRED", "DECLINED", "REJECTED"
                    }:
                        terminal_state = str(state).upper()
                        failed_conn = agent_db()
                        failed_conn.execute(
                            "UPDATE agent_payments SET status=? WHERE invoice_id=?",
                            (terminal_state, invoice_id),
                        )
                        failed_conn.commit()
                        failed_conn.close()
                        # Clear only the finished invoice. Keep mpesa_phone so the
                        # student can retry without typing the number again.
                        st.session_state.pending_invoice_id = None
                        st.session_state.payment_notice = (
                            "Payment was not completed. Your report is still locked. "
                            "Your phone number has been kept below; check it and tap "
                            "Unlock Report to request a new M-Pesa prompt."
                        )
                        st.rerun()
                    elif state == "ON-HOLD":
                        st.warning(
                            "IntaSend has placed this payment on hold. "
                            "Access will remain locked until the invoice state becomes COMPLETE."
                        )
                    else:
                        st.info(
                            f"Payment status: {state.lower()}. "
                            "Waiting for confirmation from M-Pesa..."
                        )

                except requests.exceptions.ConnectionError:
                    st.warning(
                        "Unable to reach IntaSend temporarily. "
                        "Your payment reference has been retained and the app will try again automatically."
                    )
                except requests.exceptions.Timeout:
                    st.warning(
                        "IntaSend is taking longer than expected. "
                        "The app will automatically check again shortly."
                    )
                except requests.exceptions.HTTPError as exc:
                    status_code = (
                        exc.response.status_code
                        if exc.response is not None else "unknown"
                    )
                    st.warning(
                        f"IntaSend status check returned HTTP {status_code}. "
                        "Your payment reference has been retained; checking will continue automatically."
                    )
                except (ValueError, KeyError):
                    st.warning(
                        "IntaSend returned an unexpected status response. "
                        "The app will try again automatically."
                    )

            automatic_payment_check()
        else:
            phone = st.text_input(
                "M-Pesa phone number",
                placeholder="0712345678",
                key="mpesa_phone",
            )
            st.write("")
            if st.button(f"🔓 Unlock Report - KES {student_price:,.2f}", type="primary", use_container_width=True):
                if len(user_grades) < 7:
                    st.warning("Please complete selecting grades for at least 7 subjects before proceeding to payment.")
                elif not phone.strip():
                    st.warning("Please enter your phone number.")
                else:
                    digits = re.sub(r"\D", "", phone)
                    if digits.startswith("0") and len(digits) == 10:
                        f_phone = "254" + digits[1:]
                    elif digits.startswith("254") and len(digits) == 12:
                        f_phone = digits
                    elif digits.startswith("+254") and len(digits) == 13:
                        f_phone = digits[1:]
                    else:
                        f_phone = None

                    if not f_phone:
                        st.warning("Enter a valid Kenyan mobile number, for example 0712345678 or 254712345678.")
                    else:
                        # A fresh request is being started; clear the previous
                        # failed-payment notice but retain the entered phone number.
                        st.session_state.payment_notice = None
                        api_ref = "KUCCPS-" + uuid.uuid4().hex[:16].upper()
                        try:
                            with st.spinner("Connecting to IntaSend and sending your M-Pesa prompt..."):
                                response = requests.post(
                                    f"{INTASEND_API_BASE}/payment/mpesa-stk-push/",
                                    headers=INTASEND_HEADERS,
                                    json={"phone_number": f_phone, "amount": student_price, "api_ref": api_ref},
                                    timeout=(8, 25),
                                )
                                response.raise_for_status()
                                payload = response.json()
                                invoice_id = (payload.get("invoice") or {}).get("invoice_id")
                                if not invoice_id:
                                    detail = payload.get("detail") or payload.get("message") or "No invoice ID was returned."
                                    st.error(f"IntaSend did not create a payment invoice: {detail}")
                                else:
                                    st.session_state.pending_invoice_id = invoice_id
                                    st.session_state.pending_payment_amount = float(student_price)
                                    st.session_state.pending_agent_id = active_agent_id
                                    commission_amount = round(float(student_price) * 0.35, 2) if active_agent_id else 0.0
                                    platform_amount = round(float(student_price) - commission_amount, 2)
                                    payment_conn = agent_db()
                                    payment_conn.execute("INSERT OR IGNORE INTO agent_payments(invoice_id,agent_id,student_phone,amount,commission,platform_share,status,commission_status,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                                        (invoice_id, active_agent_id, f_phone, float(student_price), commission_amount, platform_amount, 'PENDING', 'PENDING', datetime.now().isoformat(timespec='seconds')))
                                    payment_conn.commit(); payment_conn.close()
                                    st.success("M-Pesa prompt requested. Check your phone and complete the payment. Your results will open automatically once payment is confirmed.")
                                    st.rerun()
                        except requests.exceptions.ConnectionError:
                            st.error("Unable to connect to IntaSend. This is usually an internet or DNS problem. Check your connection, then try again. No payment confirmation was received.")
                        except requests.exceptions.Timeout:
                            st.error("IntaSend did not respond before the connection timed out. Check your IntaSend dashboard before retrying, because the request may have reached the payment service.")
                        except requests.exceptions.HTTPError as exc:
                            status_code = exc.response.status_code if exc.response is not None else "unknown"
                            try:
                                detail = exc.response.json().get("detail", "") if exc.response is not None else ""
                            except ValueError:
                                detail = ""
                            st.error(f"IntaSend rejected the payment request (HTTP {status_code}). {detail or 'Check that your API key belongs to the correct environment and that your IntaSend account is enabled.'}")
                        except (ValueError, KeyError):
                            st.error("IntaSend returned an unreadable response. No payment has been marked as complete.")

    # --- 7. RESULTS DISPLAY ---
    if st.session_state.paid:
        st.toast("Verification Complete", icon="🔐")
        st.success("🔒 **Access Granted:** Your official career profile and eligibility report have been compiled successfully.")

        # Calculate cluster weights before creating the report download at the top.
        calc_clusters = {}
        for cid, cinfo in clusters.items():
            used, c_sum, possible = [], 0, True
            for req in cinfo["req"]:
                sub, pts = None, 0
                if isinstance(req, str):
                    if req in user_grades: sub, pts = req, user_grades[req]
                    else: possible = False
                elif isinstance(req, tuple):
                    avail = [s for s in req if s in user_grades]
                    sub = max(avail, key=lambda x: user_grades[x]) if avail else None
                    pts = user_grades[sub] if sub else 0
                    if not sub: possible = False
                elif isinstance(req, list):
                    sub, pts = find_best_from_groups(req, user_grades, used)
                    if not sub: possible = False
                
                if not possible: break
                c_sum += pts
                used.append(sub)
            
            weight = math.sqrt((c_sum/48.0)*(agg_pts/84.0))*48 if possible and agg_pts >= 46 else 0.0
            calc_clusters[cid] = weight

        # Keep the on-screen results fast: PDF compilation is deliberately
        # deferred until the student requests it. ReportLab can take noticeable
        # time on large programme lists and should not block the results view.
        st.markdown("### 📥 Downloadable PDF report")
        pdf_key = json.dumps(
            {"grades": user_grades, "clusters": calc_clusters, "aggregate": agg_pts},
            sort_keys=True
        )
        if st.session_state.get("kuccps_pdf_key") != pdf_key:
            st.session_state.pop("kuccps_pdf_data", None)
        if st.button("🧾 PREPARE PDF REPORT", key="prepare_pdf_report", use_container_width=True):
            with st.spinner("Preparing your PDF report..."):
                try:
                    pdf_data = generate_pdf_report(user_grades, calc_clusters, agg_pts)
                    st.session_state["kuccps_pdf_data"] = pdf_data
                    st.session_state["kuccps_pdf_key"] = pdf_key
                    st.success("Your PDF report has been prepared.")
                except Exception as pdf_error:
                    st.error(f"PDF generation issue: {pdf_error}")

        if st.session_state.get("kuccps_pdf_data"):
            st.download_button(
                label="📥 DOWNLOAD YOUR FULL PDF REPORT",
                data=st.session_state["kuccps_pdf_data"],
                file_name="KCSE_KUCCPS_Eligibility_Report.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True
            )
        st.divider()

        col1, col2 = st.columns([1, 1])
        with col1:
            st.subheader("📊 Cluster Weight Analysis")
            for cid, weight in calc_clusters.items():
                if weight > 0:
                    st.write(f"**C{cid}: {clusters[cid]['name']}**")
                    st.progress(weight/48.0)
                    st.caption(f"Weight: {weight:.3f}")
    
        with col2:
            st.subheader("📜 Qualifying Programs")
            
            st.caption(f"University comparison: {DISPLAY_CUTOFF_YEAR} (based on the latest 2024 cut-off column in the supplied KUCCPS document).")

            if agg_pts >= 46:
                st.markdown("### 🎓 University Degree Courses")
                for name, rule in min_grades.items():
                    if check_eligibility(rule, agg_pts, user_grades):
                        cid_link = rule.get('cid')
                        w = calc_clusters.get(cid_link, 0.0)
                        weight_html = f'<div class="meta-text">Est. Cluster Weight: <b>{w:.2f}</b></div>' if w > 0 else ''
                        st.markdown(f"""
                        <div class="program-card degree-card">
                            <div class="degree-title">🎓 {name}</div>
                            {weight_html}
                        </div>
                        """, unsafe_allow_html=True)
                        with st.expander(f"🏛️ Universities matching {name}"):
                            show_university_cutoff_results(name, w)
    
            st.markdown("### 🏥 KMTC Programmes")
            kmtc_results = get_kmtc_eligible_programmes(user_grades, agg_pts)
            if kmtc_results:
                st.success(f"You meet the recorded minimum requirements for {len(kmtc_results)} KMTC programme options.")
                for item in kmtc_results:
                    st.markdown(f"""
                    <div class="program-card kmtc-card">
                        <div class="kmtc-title">🩺 {escape(item['name'])}</div>
                        <div class="meta-text"><b>Minimum mean grade:</b> {escape(item['mean'])}</div>
                    </div>
                    """, unsafe_allow_html=True)
                    with st.expander(f"View campuses and programme codes — {item['name']}"):
                        st.write("**Available campuses in the supplied KMTC document:**")
                        st.write(item["campuses"])
                        st.caption(f"Programme code(s): {item['codes']}")
                        if item["requirements"]:
                            st.caption(f"Recorded subject requirements: {item['requirements']}")
                        else:
                            st.caption("The supplied KMTC document does not list specific subject requirements for this programme. The result is based on the recorded minimum mean grade only; confirm current entry requirements with KMTC before applying.")
            else:
                st.caption("No KMTC programmes matched the entered mean grade and subject requirements.")
            st.caption("KMTC programme names, campuses and minimum grades are taken from the supplied KMTC programmes document.")

            st.markdown("### 📜 TVET Diploma and Certificate Programmes")
            tvet_results = get_tvet_eligible_programmes(user_grades, agg_pts)
            if tvet_results:
                st.success(f"You meet the recorded minimum requirements for {len(tvet_results)} TVET programme categories/options.")
                for item in tvet_results:
                    variant_text = f" — {', '.join(item['variants'])}" if item["variants"] else ""
                    st.markdown(f"""
                    <div class="program-card tvet-card">
                        <div class="tvet-title">🔷 {escape(item['name'])} ({escape(item['level'])})</div>
                        <div class="meta-text"><b>Minimum mean grade:</b> {escape(item['mean'])}{escape(variant_text)}</div>
                    </div>
                    """, unsafe_allow_html=True)
                    if item["notes"]:
                        st.caption(item["notes"])
                    if item["institutions"]:
                        with st.expander(f"Institutions listed for {item['name']} ({len(item['institutions'])})"):
                            st.dataframe(
                                [{"Institution": option["institution"],
                                  "Listed programme": option["programme"],
                                  "Programme code": option["code"],
                                  "2020/21 mean grade": option["legacy_mean"]}
                                 for option in item["institutions"]],
                                use_container_width=True, hide_index=True
                            )
                    else:
                        st.caption("No institution is listed for this option in the supplied 2020/21 diploma document. You meet the programme requirements; the app cannot name an institution from the supplied sources.")
                    if item["source_year"] == 2020:
                        st.caption("This is a legacy programme entry based on the 2020/21 diploma document because no matching category was found in the 2025 TVET requirements document.")
                st.info("TVET minimum qualifications are based on the supplied KUCCPS 2025 requirements document. Institution options come from the 2020/21 diploma list and may not reflect current intakes; confirm availability before applying.")
            else:
                st.caption("No TVET diploma or certificate programmes matched the entered mean grade and subject requirements.")

            if agg_pts < 32:
                st.markdown("### 🛠 Artisan & Trade Courses")
                for trade in artisan_trades:
                    st.markdown(f"""
                    <div class="program-card artisan-card">
                        <div class="artisan-title">🔨 {trade}</div>
                    </div>
                    """, unsafe_allow_html=True)
        

if __name__ == "__main__":
    run_app()
