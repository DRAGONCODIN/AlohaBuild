import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, date
import sqlite3
import os
from PIL import Image
import hashlib

st.set_page_config(page_title="AlohaBuild Pro", page_icon="🏗️", layout="wide")

# ==================== DATABASE SETUP ====================
conn = sqlite3.connect('alohabuild.db', check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY, name TEXT, client TEXT, status TEXT, progress INTEGER,
    start_date TEXT, end_date TEXT, budget_planned REAL, budget_actual REAL, team TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY, project_id INTEGER, task TEXT, done INTEGER
)''')

c.execute('''CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY, project_id INTEGER, date TEXT, category TEXT, amount REAL, description TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS inventory (
    id INTEGER PRIMARY KEY, project_id INTEGER, material TEXT, quantity REAL, unit TEXT, cost REAL
)''')

c.execute('''CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY, date TEXT, worker TEXT, project_id INTEGER, status TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY, password_hash TEXT, role TEXT
)''')

# Default users
if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
    c.execute("INSERT INTO users VALUES ('admin', ?, 'Admin')", 
              (hashlib.sha256('admin123'.encode()).hexdigest(),))
    c.execute("INSERT INTO users VALUES ('supervisor', ?, 'Supervisor')", 
              (hashlib.sha256('super123'.encode()).hexdigest(),))
conn.commit()

# ==================== SESSION STATE ====================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.username = None
    st.session_state.role = None

# ==================== LOGIN ====================
def login():
    st.title("🏗️ AlohaBuild Pro - Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        pw_hash = hashlib.sha256(password.encode()).hexdigest()
        user = c.execute("SELECT role FROM users WHERE username=? AND password_hash=?", 
                        (username, pw_hash)).fetchone()
        if user:
            st.session_state.logged_in = True
            st.session_state.username = username
            st.session_state.role = user[0]
            st.success(f"Welcome, {username}!")
            st.rerun()
        else:
            st.error("Invalid credentials")

if not st.session_state.logged_in:
    login()
    st.stop()

# ==================== SIDEBAR ====================
st.sidebar.title("🏗️ AlohaBuild Pro")
st.sidebar.write(f"**User:** {st.session_state.username} ({st.session_state.role})")
if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.rerun()

page = st.sidebar.radio("Menu", [
    "📊 Dashboard", "📋 Projects", "➕ New Project", 
    "📦 Inventory", "💰 Expenses", "👷 Attendance", 
    "📸 Site Photos", "📈 Reports"
])

# Load projects
projects = pd.read_sql("SELECT * FROM projects", conn)
if len(projects) == 0:
    # Seed some data
    sample_projects = [
        (1, "Luxury Villa - Hoshiarpur", "Mr. Raj Singh", "In Progress", 68, "2026-03-15", "2026-07-10", 4500000, 2920000, "Ramesh,Suresh,Vikas"),
        (2, "24-Unit Apartment", "Green Homes", "In Progress", 45, "2026-02-01", "2026-08-30", 12500000, 6800000, "Amit,Balwinder")
    ]
    c.executemany("INSERT OR IGNORE INTO projects VALUES (?,?,?,?,?,?,?,?,?,?)", sample_projects)
    conn.commit()
    projects = pd.read_sql("SELECT * FROM projects", conn)

# ==================== DASHBOARD ====================
if page == "📊 Dashboard":
    st.title("🏗️ AlohaBuild Pro Dashboard")
    col1, col2, col3, col4 = st.columns(4)
    with col1: st.metric("Total Projects", len(projects))
    with col2: st.metric("In Progress", len(projects[projects['status']=='In Progress']))
    with col3: st.metric("Total Budget", f"₹{projects['budget_planned'].sum()/100000:.1f} Cr")
    with col4: st.metric("Avg Progress", f"{int(projects['progress'].mean())}%")

    st.subheader("Project Progress")
    fig = px.bar(projects, x="name", y="progress", color="progress", color_continuous_scale="Viridis")
    st.plotly_chart(fig, use_container_width=True)

# ==================== PROJECTS & TASKS ====================
elif page == "📋 Projects":
    st.title("📋 All Projects")
    for _, p in projects.iterrows():
        with st.expander(f"🏗️ {p['name']} - {p['progress']}%"):
            st.write(f"**Client:** {p['client']} | **Timeline:** {p['start_date']} — {p['end_date']}")
            st.progress(p['progress']/100)
            
            # Tasks
            tasks = pd.read_sql(f"SELECT * FROM tasks WHERE project_id={p['id']}", conn)
            st.subheader("Tasks")
            for _, t in tasks.iterrows():
                done = st.checkbox(t['task'], value=bool(t['done']), key=f"task_{t['id']}")
                if done != bool(t['done']):
                    c.execute("UPDATE tasks SET done=? WHERE id=?", (int(done), t['id']))
                    conn.commit()
                    st.rerun()

# ==================== NEW PROJECT ====================
elif page == "➕ New Project":
    st.title("➕ New Project")
    with st.form("new_proj"):
        name = st.text_input("Project Name*")
        client = st.text_input("Client")
        start = st.date_input("Start Date")
        end = st.date_input("End Date")
        budget = st.number_input("Budget (₹)", min_value=100000)
        team = st.text_input("Team Members (comma separated)")
        if st.form_submit_button("Create"):
            c.execute("INSERT INTO projects (name,client,status,progress,start_date,end_date,budget_planned,budget_actual,team) VALUES (?,?,?,?,?,?,?,?,?)",
                      (name, client, "In Progress", 10, str(start), str(end), budget, 0, team))
            conn.commit()
            st.success("Project Created!")
            st.rerun()

# ==================== INVENTORY ====================
elif page == "📦 Inventory":
    st.title("📦 Material Inventory")
    proj_id = st.selectbox("Project", projects['id'], format_func=lambda x: projects[projects['id']==x]['name'].iloc[0])
    
    with st.form("add_material"):
        mat = st.text_input("Material")
        qty = st.number_input("Quantity", 0.0)
        unit = st.selectbox("Unit", ["Bags", "Ton", "Cft", "Nos", "Kg"])
        cost = st.number_input("Cost (₹)", 0.0)
        if st.form_submit_button("Add Material"):
            c.execute("INSERT INTO inventory (project_id,material,quantity,unit,cost) VALUES (?,?,?,?,?)",
                      (proj_id, mat, qty, unit, cost))
            conn.commit()
            st.success("Added!")

    st.subheader("Current Stock")
    inv = pd.read_sql(f"SELECT * FROM inventory WHERE project_id={proj_id}", conn)
    st.dataframe(inv, use_container_width=True)

# ==================== EXPENSES ====================
elif page == "💰 Expenses":
    st.title("💰 Daily Expense Logging")
    proj_id = st.selectbox("Project", projects['id'], format_func=lambda x: projects[projects['id']==x]['name'].iloc[0])
    
    with st.form("add_exp"):
        exp_date = st.date_input("Date", date.today())
        category = st.selectbox("Category", ["Cement", "Steel", "Labour", "Machinery", "Transport", "Other"])
        amount = st.number_input("Amount (₹)", min_value=100.0)
        desc = st.text_input("Description")
        if st.form_submit_button("Log Expense"):
            c.execute("INSERT INTO expenses (project_id,date,category,amount,description) VALUES (?,?,?,?,?)",
                      (proj_id, str(exp_date), category, amount, desc))
            # Update actual budget
            c.execute("UPDATE projects SET budget_actual = budget_actual + ? WHERE id=?", (amount, proj_id))
            conn.commit()
            st.success("Expense Logged!")

    st.subheader("Expense History")
    exps = pd.read_sql(f"SELECT * FROM expenses WHERE project_id={proj_id} ORDER BY date DESC", conn)
    st.dataframe(exps, use_container_width=True)

# ==================== ATTENDANCE ====================
elif page == "👷 Attendance":
    st.title("👷 Worker Attendance")
    today = date.today().isoformat()
    workers = ["Ramesh Kumar", "Suresh", "Vikas", "Amit Sharma", "Balwinder Singh", "Gurpreet"]
    proj_id = st.selectbox("Project", projects['id'], format_func=lambda x: projects[projects['id']==x]['name'].iloc[0])
    
    st.subheader(f"Mark Attendance - {today}")
    for worker in workers:
        status = st.radio(f"{worker}", ["Present", "Absent", "Half Day"], horizontal=True, key=f"att_{worker}")
        if st.button(f"Save {worker}", key=f"save_{worker}"):
            c.execute("INSERT OR REPLACE INTO attendance (date,worker,project_id,status) VALUES (?,?,?,?)",
                      (today, worker, proj_id, status))
            conn.commit()
            st.success(f"{worker} marked {status}")

    st.subheader("Today's Attendance")
    att = pd.read_sql(f"SELECT * FROM attendance WHERE date='{today}'", conn)
    st.dataframe(att)

# ==================== SITE PHOTOS ====================
elif page == "📸 Site Photos":
    st.title("📸 Site Progress Photos")
    proj_id = st.selectbox("Project", projects['id'], format_func=lambda x: projects[projects['id']==x]['name'].iloc[0])
    
    uploaded = st.file_uploader("Upload Site Photo", type=["jpg","png","jpeg"], accept_multiple_files=True)
    if uploaded:
        os.makedirs("site_photos", exist_ok=True)
        for file in uploaded:
            img = Image.open(file)
            path = f"site_photos/{proj_id}_{file.name}"
            img.save(path)
            st.success(f"Saved: {file.name}")
            st.image(img, width=400)

    st.subheader("Uploaded Photos")
    photos = [f for f in os.listdir("site_photos") if f.startswith(str(proj_id))]
    for p in photos:
        st.image(f"site_photos/{p}", caption=p, width=500)

# ==================== REPORTS ====================
else:
    st.title("📈 Reports")
    st.download_button("Download All Projects CSV", projects.to_csv(index=False), "projects.csv")
    
    total_exp = pd.read_sql("SELECT SUM(amount) as total FROM expenses", conn)['total'].iloc[0] or 0
    st.metric("Total Expenses Logged", f"₹{total_exp:,.0f}")

st.caption("AlohaBuild Pro v2.0 – All data saved in alohabuild.db 🌺\nHoshiarpur, Punjab")

# Alert placeholders
if st.sidebar.button("Send WhatsApp Alert (Demo)"):
    st.info("In production: Use Twilio or WhatsApp Business API to notify team")
if st.sidebar.button("Send Email Summary (Demo)"):
    st.info("In production: Use smtplib or SendGrid")
