def run_app():    
    import streamlit as st
    import math
    import time
    import os
    import io
    from datetime import datetime
    from intasend import APIService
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
    
    if not SECRET_KEY or not PUBLISHABLE_KEY:
        st.error("❌ **API Keys Not Detected!**")
        st.stop()
    
    # --- 4. DATA STRUCTURES ---
    subject_groups = {
        "Group I": ["English", "Kiswahili", "Mathematics"],
        "Group II": ["Biology", "Physics", "Chemistry", "General Science"],
        "Group III": ["History & Government", "Geography", "CRE", "IRE", "HRE"],
        "Group IV": ["Home Science", "Art & Design", "Agriculture", "Computer Studies", "Music", "Business Studies"],
        "Group V": ["French", "German", "Arabic", "Kenya Sign Language", "Aviation Technology", "Power Mechanics", "Electricity", "Drawing and Design", "Building Construction", "Wood Work", "Metal Work"]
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
    
    diplomas = {
        "diploma_in_law": {"min_agg": 39, "lang": 7},
        "certificate_in_law": {"min_agg": 32, "lang": 6},  # Mean Grade C-, ENG/KIS C [cite: 32]
        "diploma_education_science_based": {"min_agg": 46, "English": 6, "Mathematics": 6},  # Mean Grade C+, ENG C, MAT C [cite: 32]
        "diploma_education_non_science_based": {"min_agg": 46, "English": 6, "Mathematics": 4},  # Mean Grade C+, ENG C, MAT D+ [cite: 32]
        "diploma_architecture": {"min_agg": 39, "Mathematics": 6, "Physics": 6, "lang": 6},  # Mean Grade C, MAT C, PHY C, ENG/KIS C [cite: 32]
        "certificate_architecture": {"min_agg": 32, "Mathematics": 5, "Physics": 5, "lang": 5},  # Mean Grade C-, MAT C-, PHY C-, ENG/KIS C- [cite: 32]
        "diploma_quantity_surveying_tvet": {"min_agg": 39, "Mathematics": 6, "Physics": 6, "lang": 6},  # Mean Grade C, MAT C, PHY C, ENG/KIS C [cite: 32]
        "certificate_quantity_surveying_tvet": {"min_agg": 32, "Mathematics": 5, "Physics": 5, "lang": 5},  # Mean Grade C-, MAT C-, PHY C-, ENG/KIS C- [cite: 38]
        # --- MEDICAL, HEALTH & PHARMACY SERVICES ---
        "diploma_in_pharmacy_tvet_alt_a": {"min_agg": 39, "Chemistry": 6, "Biology": 6, "Mathematics": 6, "Physics": 6, "lang": 6},  # Mean Grade C, CHE C, BIO C, MAT/PHY C, ENG/KIS C [cite: 38]
        "diploma_environmental_health": {"min_agg": 39, "lang": 6, "Biology": 6, "Chemistry": 5, "Mathematics": 5},  # Mean Grade C, ENG/KIS C, BIO C, CHE C-, MAT C- [cite: 38]
        "certificate_environmental_health": {"min_agg": 32, "lang": 5, "Biology": 5},  # Mean Grade C-, ENG/KIS C-, BIO C- (Plus any required D+ option) [cite: 38]
        "diploma_in_nursing_tvet": {"min_agg": 39, "Biology": 6, "lang": 6, "Chemistry": 5, "Physics": 5, "Mathematics": 5},  # Mean Grade C, BIO C, ENG/KIS C, PHY/CHE/MAT C- [cite: 38]
        "certificate_in_nursing_tvet": {"min_agg": 32, "Biology": 5, "lang": 5},  # Mean Grade C-, BIO C-, ENG/KIS C- (Plus any required D+ option) [cite: 38]
        "diploma_animal_health": {"min_agg": 39, "Biology": 6, "Chemistry": 5, "Mathematics": 5, "Physics": 5, "Agriculture": 5},  # Mean Grade C, BIO C, CHE C-, MAT/PHY/AGR C- [cite: 38]
        "certificate_animal_health": {"min_agg": 32, "Biology": 5},  # Mean Grade C-, BIO C- [cite: 38]
        "diploma_medical_laboratory_science_tvet": {"min_agg": 39, "lang": 6, "Mathematics": 6, "Physics": 6, "Biology": 6, "Chemistry": 6},  # Mean Grade C, ENG/KIS C, MAT/PHY C, BIO C, CHE C [cite: 41]
        "diploma_nutrition_dietetics": {"min_agg": 32, "Chemistry": 4, "Biology": 4, "lang": 4},  # Mean Grade C-, CHE D+, BIO D+, ENG/KIS D+ [cite: 41]
        "certificate_nutrition_dietetics": {"min_agg": 18, "Chemistry": 3, "Biology": 3, "lang": 3},  # Mean Grade D, CHE D, BIO D, ENG/KIS D [cite: 41]
        "diploma_clinical_medicine_surgery_tvet_alt_a": {"min_agg": 39, "lang": 6, "Biology": 6, "Chemistry": 5, "Mathematics": 5, "Physics": 5},  # Mean Grade C, ENG/KIS C, BIO C, CHE C-, MAT/PHY C- [cite: 41]
        "diploma_health_records_it_tvet": {"min_agg": 39, "lang": 6, "Mathematics": 5, "Biology": 4},  # Mean Grade C, ENG/KIS C, MAT C-, BIO D+ [cite: 41]
        "certificate_health_records_it_tvet": {"min_agg": 32, "lang": 5, "Mathematics": 3, "Biology": 3},  # Mean Grade C-, ENG/KIS C-, MAT D, BIO D [cite: 41]
        # --- AERONAUTICAL, SURVEYING & REVENUE ADMINISTRATION ---
        "diploma_land_surveying": {"min_agg": 32, "English": 5, "Mathematics": 5, "Physics": 5},  # Mean Grade C-, ENG C-, MAT C-, PHY C- [cite: 41]
        "certificate_land_surveying": {"min_agg": 18},  # Mean Grade D [cite: 41]
        "diploma_aeronautical_engineering_airframes": {"min_agg": 39, "Mathematics": 5, "English": 5, "Physics": 5},  # Mean Grade C, MAT C-, ENG C-, PHY C- [cite: 48]
        "diploma_aeronautical_engineering_avionics": {"min_agg": 39, "Mathematics": 5, "English": 5, "Physics": 5},  # Mean Grade C, MAT C-, ENG C-, PHY C- [cite: 53]
        "diploma_photogrammetry_remote_sensing": {"min_agg": 32, "English": 5, "Mathematics": 5, "Physics": 5},  # Mean Grade C-, ENG C-, MAT C-, PHY C- [cite: 53]
        "diploma_cartography": {"min_agg": 32, "English": 5, "Mathematics": 5, "Geography": 5},  # Mean Grade C-, ENG C-, MAT C-, GEO C- [cite: 53]
        "diploma_map_reproduction_printing": {"min_agg": 32, "English": 5, "Mathematics": 5, "Chemistry": 5},  # Mean Grade C-, ENG C-, MAT C-, CHE C- [cite: 53]
        "certificate_in_forestry": {"min_agg": 25, "Mathematics": 4, "English": 5, "Kiswahili": 5},  # Mean Grade D+, MAT D+, ENG/KIS C- (Plus high science subject) [cite: 53]
        "diploma_tax_administration": {"min_agg": 39, "English": 5, "Mathematics": 5},  # Mean Grade C, ENG C-, MAT C- [cite: 53]
        "certificate_tax_administration": {"min_agg": 32, "English": 4, "Mathematics": 4},  # Mean Grade C-, ENG D+, MAT D+ [cite: 53]
        "diploma_customs_administration": {"min_agg": 39, "English": 5, "Mathematics": 5},  # Mean Grade C, ENG C-, MAT C- [cite: 53]
        "certificate_customs_administration": {"min_agg": 32, "English": 4, "Mathematics": 4},  # Mean Grade C-, ENG D+, MAT D+ [cite: 53]
        "diploma_agricultural_irrigation_drainage_eng": {"min_agg": 32, "lang": 3, "Mathematics": 3, "Physics": 3, "Chemistry": 3},  # Mean Grade C-, ENG/KIS D, MAT D, PHY/CHE D [cite: 57]
        # --- OPEN-THRESHOLD STANDARD TECHNICAL & BUSINESS DISCIPLINES ---
        "diploma_engineering_technology_open": {"min_agg": 32},  
        "certificate_engineering_technology_open": {"min_agg": 25}, 
        "diploma_accountancy_open": {"min_agg": 32}, 
        "certificate_accountancy_open": {"min_agg": 18},  
        "diploma_business_courses_open": {"min_agg": 32},  
        "certificate_business_courses_open": {"min_agg": 18},  
        "diploma_humanities_social_sciences_open": {"min_agg": 32},  
        "certificate_humanities_social_sciences_open": {"min_agg": 18},  
        "diploma_computing_open": {"min_agg": 32},  # Mean Grade C- 
        "certificate_computing_open": {"min_agg": 18},  # Mean Grade D 
        "diploma_tourism_hotel_management_open": {"min_agg": 32}, 
        "certificate_tourism_hotel_management_open": {"min_agg": 18}, 
        "diploma_clothing_textile_open": {"min_agg": 32},  
        "certificate_clothing_textile_open": {"min_agg": 18}, 
        "diploma_applied_biology_open": {"min_agg": 32},  
        "certificate_applied_biology_open": {"min_agg": 18},  
        "diploma_applied_chemistry_open": {"min_agg": 32},  
        "certificate_applied_chemistry_open": {"min_agg": 18},  
        "diploma_analytical_chemistry_open": {"min_agg": 32},  
        "certificate_analytical_chemistry_open": {"min_agg": 18},  
        "diploma_agricultural_courses_open": {"min_agg": 32},  
        "certificate_agricultural_courses_open": {"min_agg": 18}, 
        "diploma_natural_resources_open": {"min_agg": 32},  
        "certificate_natural_resources_open": {"min_agg": 18},  
        "certificate_electrical_engineering": {"min_agg": 24, "Mathematics": 3, "Physics": 3, "lang": 3},
        "certificate_building_technology": {"min_agg": 24, "Mathematics": 3, "Physics": 2, "lang": 3},
        "certificate_automotive_engineering": {"min_agg": 24, "Mathematics": 3, "Physics": 3, "lang": 3},
        "certificate_ict": {"min_agg": 24, "Mathematics": 3, "lang": 4}
    }
    
    kmtc_courses = {
        "Diploma in Clinical Medicine and Surgery": {
            "code": "KMTC-CMS-01",
            "min_agg": 42, "Biology": 6, "Chemistry": 5, "Mathematics": 5, "Physics": 5, "lang": 6,
            "campuses": "Nairobi, Mombasa, Kisumu, Nakuru, Machakos, Nyeri"
        },
        "Diploma in Community Health Nursing": {
            "code": "KMTC-CHN-02",
            "min_agg": 42, "Biology": 6, "Chemistry": 5, "Mathematics": 5, "Physics": 5, "lang": 6,
            "campuses": "Nairobi, Eldoret, Kakamega, Embu, Garissa, Lodwar, Meru"
        },
        "Diploma in Pharmacy": {
            "code": "KMTC-PHA-03",
            "min_agg": 42, "Biology": 6, "Chemistry": 6, "Mathematics": 5, "Physics": 5, "lang": 6,
            "campuses": "Nairobi, Mombasa, Kisumu, Nakuru, Machakos"
        },
        "Diploma in Medical Laboratory Sciences": {
            "code": "KMTC-MLS-04",
            "min_agg": 42, "Biology": 6, "Chemistry": 6, "Mathematics": 5, "Physics": 5, "lang": 6,
            "campuses": "Nairobi, Nakuru, Kakamega, Machakos, Kitui"
        },
        "Diploma in Medical Imaging Sciences (Radiography)": {
            "code": "KMTC-MIS-05",
            "min_agg": 42, "Biology": 6, "Chemistry": 5, "Mathematics": 5, "Physics": 6, "lang": 6,
            "campuses": "Nairobi, Kisumu, Mombasa, Nyeri, Eldoret"
        },
        "Diploma in Dental Technology": {
            "code": "KMTC-DTE-06",
            "min_agg": 42, "Biology": 5, "Chemistry": 6, "Mathematics": 5, "Physics": 5, "lang": 6,
            "campuses": "Nairobi Campus Only"
        },
        "Diploma in Medical Engineering": {
            "code": "KMTC-MEN-07",
            "min_agg": 42, "Biology": 4, "Chemistry": 4, "Mathematics": 5, "Physics": 5, "lang": 6,
            "campuses": "Nairobi, Kilifi, Loitokitok, Eldoret"
        },
        "Diploma in Health Records and Information Technology": {
            "code": "KMTC-HRI-08",
            "min_agg": 42, "Biology": 4, "Chemistry": 4, "Mathematics": 5, "Physics": 4, "lang": 6,
            "campuses": "Nairobi, Murang'a, Kitui, Siaya, Msambweni"
        },
        "Certificate in Community Health Assistant": {
            "code": "KMTC-CHA-09",
            "min_agg": 32, "Biology": 3, "Chemistry": 2, "Mathematics": 3, "Physics": 2, "lang": 4,
            "campuses": "Lake Victoria, Kapenguria, Kuria, Kwale, Molo"
        },
        "Certificate in Health Records and Information Technology": {
            "code": "KMTC-HRC-10",
            "min_agg": 32, "Biology": 3, "Chemistry": 2, "Mathematics": 2, "Physics": 2, "lang": 3,
            "campuses": "Murang'a, Cabarnet, Othaya, Chuka"
        }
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
            table_data.append([Paragraph(sub, body_style), Paragraph(reverse_grade_map.get(score, str(score)), body_style)])
        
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
                cluster_data.append([Paragraph(f"C{cid}: {cluster_name}", body_style), Paragraph(f"{weight:.3f}", body_style)])
        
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
                    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {name}", body_style))
                    cid_link = rule.get('cid')
                    w = calc_clusters.get(cid_link, 0.0)
                    if w > 0:
                        story.append(Paragraph(f"Est. Cluster Weight: {w:.2f}", caption_style))
                    has_content = True
            story.append(Spacer(1, 5))
                    
        story.append(Paragraph("<b>• Kenya Medical Training College (KMTC) Programs:</b>", body_style))
        lang_pts = max(user_grades.get("English", 0), user_grades.get("Kiswahili", 0))
        math_or_phys = max(user_grades.get("Mathematics", 0), user_grades.get("Physics", 0))
        
        kmtc_content = False
        for k_name, k_req in kmtc_courses.items():
            if agg_pts >= k_req['min_agg']:
                eligible = True
                if user_grades.get("Biology", 0) < k_req.get("Biology", 0): eligible = False
                if user_grades.get("Chemistry", 0) < k_req.get("Chemistry", 0): eligible = False
                if lang_pts < k_req.get("lang", 0): eligible = False
                if "math_phys" in k_req:
                    if math_or_phys < k_req["math_phys"]: eligible = False
                else:
                    if user_grades.get("Mathematics", 0) < k_req.get("Mathematics", 0) and user_grades.get("Physics", 0) < k_req.get("Physics", 0): eligible = False
                    
                if eligible:
                    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {k_name} ({k_req['code']})", body_style))
                    story.append(Paragraph(f"Campuses: {k_req['campuses']}", caption_style))
                    kmtc_content = True
                    has_content = True
        if not kmtc_content:
            story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;No qualifying KMTC courses found based on your subject grades.", body_style))
        story.append(Spacer(1, 5))
    
        if agg_pts >= 25:
            story.append(Paragraph("<b>• TVET Diploma & Certificate Programs:</b>", body_style))
            for d_name, d_req in diplomas.items():
                if agg_pts >= d_req['min_agg']:
                    eligible = True
                    for key, val in d_req.items():
                        if key == 'lang' and lang_pts < val: eligible = False
                        elif key not in ['min_agg', 'lang'] and user_grades.get(key, 0) < val: eligible = False
                    if eligible:
                        story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {d_name}", body_style))
                        has_content = True
            story.append(Spacer(1, 5))
                        
        if agg_pts < 32:
            story.append(Paragraph("<b>• Artisan & Trade Courses:</b>", body_style))
            for trade in artisan_trades:
                story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;&nbsp;- {trade}", body_style))
                has_content = True
                
        if not has_content:
            story.append(Paragraph("Please complete your performance results entry to populate programs list.", body_style))
            
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
    
    # --- 6. UI SECTION ---
    st.title(":blue[🎓 KUCCPS CAREER & COURSE NAVIGATOR GUIDE KENYA]")
    # --- SAFE CSS INJECTION (Only applies styling inside clean HTML wrapper elements) ---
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
        st.markdown("### 📝 :green[Enter Your KCSE Results Here to view courses you qualify for]")
        # 1. Display your custom orange label using Markdown
        st.markdown("### :orange[Select the number of Subjects you did:]")

# 2. Display the radio buttons with an empty label
        num_subs = st.radio("", [7, 8, 9], index=1, horizontal=True)
        
        user_grades = {}
        all_subjects = sorted([s for g in subject_groups.values() for s in g])
        
        for i in range(num_subs):
            row_col1, row_col2 = st.columns([3, 1])
            current_selection = st.session_state.get(f"s{i}", "Select")
            selected_elsewhere = [
                st.session_state[f"s{j}"] 
                for j in range(num_subs) 
                if j != i and f"s{j}" in st.session_state and st.session_state[f"s{j}"] != "Select"
            ]
            available_options = ["Select"] + [sub for sub in all_subjects if sub not in selected_elsewhere]
            
            try:
                default_idx = available_options.index(current_selection)
            except ValueError:
                default_idx = 0
                
            with row_col1:
                s = st.selectbox(f"Subject {i+1}", available_options, index=default_idx, key=f"s{i}")
            with row_col2:
                g = st.selectbox(f"Grade {i+1}", list(grade_map.keys()), key=f"g{i}")
                
            if s != "Select": 
                user_grades[s] = grade_map[g]
    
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
        st.info("💡 Please fill in at least 7 subjects above to compute your aggregate score dynamically.")
    
    # Payment Logic
    
    if not st.session_state.paid:
     st.info("Ensure you have entered your KCSE results above (accurately), then follow the steps below to pay Ksh 130 and unlock your Career Report.")
    
    
    # Custom CSS to fix input text visibility and keep elements bold
    st.markdown("""
        <style>
        /* 1. High visibility styling for the text input box container */
        div[data-testid="stTextInput"] {
            border: 2px solid #FF9800 !important; /* Bold orange border */
            border-radius: 8px !important;
            padding: 4px !important;
            background-color: #262730 !important; /* Matches Streamlit's dark theme background */
        }
        
        /* Force the typed numbers to be bright white and completely visible */
        div[data-testid="stTextInput"] input {
            color: #FFFFFF !important; /* Bright white text color */
            background-color: #1E1E24 !important; /* Slightly darker crisp background for the input well */
            font-size: 20px !important; /* Larger text size for easy reading */
            font-weight: bold !important;
            text-align: center !important;
        }

        /* Adjust placeholder text color so it's visible but looks like a placeholder */
        div[data-testid="stTextInput"] input::placeholder {
            color: #A0A0A0 !important; 
            opacity: 1;
        }

        /* 2. Transform the Primary Button into a massive call-to-action */
        div.stButton > button[kind="primary"] {
            background-color: #FF9800 !important; /* Vibrant Orange background */
            color: white !important; /* Crisp white text */
            font-weight: bold !important; 
            font-size: 22px !important; /* Larger text */
            height: 3.2em !important; /* Thicker button */
            border-radius: 8px !important;
            border: none !important;
            box-shadow: 0px 4px 15px rgba(255, 152, 0, 0.4) !important; /* Soft glowing shadow */
            transition: all 0.3s ease-in-out !important;
        }
        
        /* Interactive hover effect for the button */
        div.stButton > button[kind="primary"]:hover {
            background-color: #E68A00 !important; /* Darker orange on hover */
            transform: scale(1.01) !important; /* Slight pop effect */
            box-shadow: 0px 6px 20px rgba(255, 152, 0, 0.6) !important;
        }
        </style>
    """, unsafe_allow_html=True)
    

    with st.container(border=True):
        st.markdown("<h3 style='color: #FF9800; margin-bottom: 5px; text-align: center;'>🔑 Step 1: Enter Payment Details</h3>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center; font-weight: 500;'>Enter your M-Pesa phone number below:</p>", unsafe_allow_html=True)
        
        # Phone Input
        phone = st.text_input("", placeholder="0712345678")
        
        st.write("") # Generates clean spacing between input and button
        
        # Primary Button
        if st.button("🔓 Unlock Report - KES 130.00", type="primary", use_container_width=True):
            # Keep your existing payment processing logic here!
            pass   

    
            if len(user_grades) < 7:
                st.warning("Please enter at least 7 subjects before proceeding to payment.")
            elif phone:
                try:
                    service = APIService(token=SECRET_KEY, publishable_key=PUBLISHABLE_KEY, test=False)
                    f_phone = phone.strip().replace("+", "")
                    if f_phone.startswith("0"): f_phone = "254" + f_phone[1:]
                    
                    response = service.collect.mpesa_stk_push(phone_number=f_phone, email="user@kuccps.go.ke", amount=130, narrative="KUCCPS Results")
                    invoice_id = response['invoice']['invoice_id']
                    
                    with st.spinner("Push sent! Waiting for payment..."):
                        timeout = time.time() + 60
                        while time.time() < timeout:
                            status = service.collect.status(invoice_id)
                            if status['invoice']['state'] == 'COMPLETE':
                                st.session_state.paid = True
                                st.rerun()
                            elif status['invoice']['state'] == 'FAILED':
                                st.error("Payment failed.")
                                break
                            time.sleep(2)
                except Exception as e:
                    st.error(f"Payment Error: {e}")
            else:
                st.warning("Please enter your phone number.")
    
    # --- 7. RESULTS DISPLAY ---
    if st.session_state.paid:
        st.toast("Verification Complete", icon="🔐")
        st.success("🔒 **Access Granted:** Your official career profile and eligibility report have been compiled successfully.")
        
        col1, col2 = st.columns([1, 1])
        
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
    
        with col1:
            st.subheader("📊 Cluster Weight Analysis")
            for cid, weight in calc_clusters.items():
                if weight > 0:
                    st.write(f"**C{cid}: {clusters[cid]['name']}**")
                    st.progress(weight/48.0)
                    st.caption(f"Weight: {weight:.3f}")
    
        with col2:
            st.subheader("📜 Qualifying Programs")
            
            # 1. Degree Programs - GREEN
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
    
            # 2. KMTC Programs - EMERALD TEAL
            st.markdown("### 🏥 KMTC Courses")
            lang_pts = max(user_grades.get("English", 0), user_grades.get("Kiswahili", 0))
            math_or_phys = max(user_grades.get("Mathematics", 0), user_grades.get("Physics", 0))
            
            kmtc_found = False
            for k_name, k_req in kmtc_courses.items():
                if agg_pts >= k_req['min_agg']:
                    eligible = True
                    if user_grades.get("Biology", 0) < k_req.get("Biology", 0): eligible = False
                    if user_grades.get("Chemistry", 0) < k_req.get("Chemistry", 0): eligible = False
                    if lang_pts < k_req.get("lang", 0): eligible = False
                    if user_grades.get("Mathematics", 0) < k_req.get("Mathematics", 0) and user_grades.get("Physics", 0) < k_req.get("Physics", 0): eligible = False
                    
                    if eligible:
                        st.markdown(f"""
                        <div class="program-card kmtc-card">
                            <div class="kmtc-title">🩺 {k_name}</div>
                            <div class="meta-text"><b>Code:</b> {k_req['code']} | <b>Campuses:</b> {k_req['campuses']}</div>
                        </div>
                        """, unsafe_allow_html=True)
                        kmtc_found = True
            if not kmtc_found:
                st.caption("No KMTC programs matched your grades threshold.")
    
            # 3. Diploma Programs - DEEP BLUE
            if agg_pts >= 25:
                st.markdown("### 📜 TVET Diploma / Certificate Programs")
                lang_pts = max(user_grades.get("English", 0), user_grades.get("Kiswahili", 0))
                for d_name, d_req in diplomas.items():
                    if agg_pts >= d_req['min_agg']:
                        eligible = True
                        for key, val in d_req.items():
                            if key == 'lang' and lang_pts < val: eligible = False
                            elif key not in ['min_agg', 'lang'] and user_grades.get(key, 0) < val: eligible = False
                        if eligible:
                            st.markdown(f"""
                            <div class="program-card tvet-card">
                                <div class="tvet-title">🔷 {d_name}</div>
                            </div>
                            """, unsafe_allow_html=True)
            
            # 4. Artisan Programs - LIGHT GREEN
            if agg_pts < 32:
                st.markdown("### 🛠 Artisan & Trade Courses")
                for trade in artisan_trades:
                    st.markdown(f"""
                    <div class="program-card artisan-card">
                        <div class="artisan-title">🔨 {trade}</div>
                    </div>
                    """, unsafe_allow_html=True)
    
        pdf_data = generate_pdf_report(user_grades, calc_clusters, agg_pts)
        st.download_button(
            label="📥 Download Full PDF Report",
            data=pdf_data,
            file_name="KCSE_KUCCPS_Eligibility_Report.pdf",
            mime="application/pdf"
        )
