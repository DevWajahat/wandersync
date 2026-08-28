import os
import json
import urllib.parse
import time
import requests
import logging
from datetime import datetime, timezone
import streamlit as st

from groq import Groq
from google import genai
from google.genai import types
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from core.firebase import (
    init_firebase,
    map_firebase_error,
    get_google_auth_url,
    exchange_google_code,
    sync_google_user_to_firebase
)

# --- LOGGING SETUP ---
logging.basicConfig(
    filename='wander_errors.log',
    level=logging.ERROR,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

st.set_page_config(
    page_title="WanderSync",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded" if st.session_state.get("user") else "collapsed"
)

def load_css(*paths: str) -> None:
    css = "".join(open(p).read() for p in paths)
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

def fetch_location_image(location_name):
    try:
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(location_name)}"
        headers = {"User-Agent": "WanderSync/1.0 (contact@example.com)"}
        response = requests.get(url, headers=headers, timeout=4).json()
        
        if "originalimage" in response and "source" in response["originalimage"]:
            return response["originalimage"]["source"]
        elif "thumbnail" in response and "source" in response["thumbnail"]:
            return response["thumbnail"]["source"]
    except Exception as e:
        logging.error(f"Image Fetch Error for {location_name}", exc_info=True)
    
    return "https://images.unsplash.com/photo-1436491865332-7a61a109cc05?q=80&w=1000&auto=format&fit=crop"

db, auth, FIREBASE_WEB_API_KEY = init_firebase()

# --- INITIALIZE BOTH CLIENTS ---
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
genai_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))

MODEL_MAP = {
    "GPT OSS 120B (Groq)": "openai/gpt-oss-120b", 
    "GPT OSS 20B (Groq)": "openai/gpt-oss-20b",
    "Qwen 3.6 27B (Groq)": "qwen/qwen3.6-27b",
    "Qwen 3.8 27B (Groq)": "qwen/qwen3.8-27b",
    "Gemini 3.7 Flash": "gemini-3.7-flash",
    "Gemini 3.6 Flash": "gemini-3.6-flash"
}

# --- STATE MANAGEMENT ---
if "auth_mode" not in st.session_state:
    st.session_state.auth_mode = "signup"
if "user" not in st.session_state:
    st.session_state.user = None
if "active_session_id" not in st.session_state:
    st.session_state.active_session_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "message_cursor" not in st.session_state:
    st.session_state.message_cursor = None
if "has_more_messages" not in st.session_state:
    st.session_state.has_more_messages = False
if "is_generating" not in st.session_state:
    st.session_state.is_generating = False
if "suggestions" not in st.session_state:
    st.session_state.suggestions = ["Plan a 5-day trip from Seattle to Tokyo.", "Budget honeymoon in Amalfi Coast", "Family vacation in Orlando"]
if "suggestion_clicked" not in st.session_state:
    st.session_state.suggestion_clicked = None

def toggle_auth():
    st.session_state.auth_mode = "login" if st.session_state.auth_mode == "signup" else "signup"

def logout():
    st.session_state.user = None
    st.session_state.active_session_id = None
    st.session_state.messages = []
    st.session_state.message_cursor = None
    st.session_state.has_more_messages = False
    st.session_state.suggestions = ["Plan a 5-day trip from Seattle to Tokyo.", "Budget honeymoon in Amalfi Coast", "Family vacation in Orlando"]
    st.rerun()

def clear_chat():
    st.session_state.active_session_id = None
    st.session_state.messages = []
    st.session_state.message_cursor = None
    st.session_state.has_more_messages = False
    st.session_state.suggestions = ["Plan a 5-day trip from Seattle to Tokyo.", "Budget honeymoon in Amalfi Coast", "Family vacation in Orlando"]
    st.rerun()

# --- DATABASE HELPERS ---
def create_chat_session(uid, first_prompt):
    try:
        title = first_prompt[:30] + "..." if len(first_prompt) > 30 else first_prompt
        doc_ref = db.collection("chat_sessions").document()
        doc_ref.set({
            "uid": uid,
            "title": title,
            "updated_at": firestore.SERVER_TIMESTAMP
        })
        return doc_ref.id
    except Exception as e:
        logging.error("DB Create Session Error", exc_info=True)
        return None

def save_message_to_db(session_id, role, content):
    if not session_id:
        return
    try:
        db.collection("chat_sessions").document(session_id).collection("messages").add({
            "role": role,
            "content": content,
            "timestamp": firestore.SERVER_TIMESTAMP
        })
        db.collection("chat_sessions").document(session_id).update({
            "updated_at": firestore.SERVER_TIMESTAMP
        })
    except Exception as e:
        logging.error("DB Save Message Error", exc_info=True)

def load_paginated_messages(session_id, limit=10):
    try:
        query = db.collection("chat_sessions").document(session_id).collection("messages").order_by("timestamp", direction=firestore.Query.DESCENDING).limit(limit)
        
        if st.session_state.message_cursor:
            query = query.start_after(st.session_state.message_cursor)
            
        docs = list(query.stream())
        
        if docs:
            st.session_state.message_cursor = docs[-1]
            st.session_state.has_more_messages = len(docs) == limit
            
            new_messages = [{"role": doc.to_dict()["role"], "content": doc.to_dict()["content"]} for doc in docs]
            new_messages.reverse()
            st.session_state.messages = new_messages + st.session_state.messages
        else:
            st.session_state.has_more_messages = False
    except Exception as e:
        logging.error("DB Load Pagination Error", exc_info=True)

def switch_session(session_id):
    st.session_state.active_session_id = session_id
    st.session_state.messages = []
    st.session_state.message_cursor = None
    st.session_state.has_more_messages = True
    st.session_state.suggestions = [] 
    load_paginated_messages(session_id)
    st.rerun()

# --- AUTH INTERCEPTOR ---
if "code" in st.query_params and st.session_state.user is None:
    code = st.query_params.get("code")
    load_css("assets/css/base.css")
    st.markdown(
        """
        <style>
            [data-testid="stAppViewContainer"] { background: #ffffff !important; background-image: none !important; }
            [data-testid="stSidebar"] { display: none !important; }
            .loader-container { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 85vh; text-align: center; }
            .loader-title { font-family: 'Poppins', sans-serif !important; font-weight: 800; font-size: 2.8rem; color: #0B1528; margin-bottom: 0.8rem; letter-spacing: -1px; }
            .loader-subtitle { font-family: 'Montserrat', sans-serif !important; font-weight: 600; font-size: 1.1rem; color: #64748b; }
        </style>
        <div class="loader-container">
            <div class="loader-title">Authenticating...</div>
            <div class="loader-subtitle">Securely connecting your account to WanderSync.</div>
        </div>
        """,
        unsafe_allow_html=True
    )

    user_info = exchange_google_code(code)

    if user_info:
        uid = sync_google_user_to_firebase(user_info, db, auth)
        st.session_state.user = uid
        st.session_state.auth_mode = "login"
        st.query_params.clear()
        st.rerun()
    else:
        st.query_params.clear()
        st.error("Google authentication failed. Please try again.")
        st.stop()

def auth_page():
    load_css("assets/css/base.css", "assets/css/auth.css")
    st.markdown(
        """
        <style>
            [data-testid="stAppViewContainer"] {
                background: linear-gradient(to right, rgba(255, 255, 255, 0.95) 0%, rgba(255, 255, 255, 0.15) 50%, rgba(255, 255, 255, 0.9) 100%),
                            url("https://i.ibb.co/qHDn6xT/screen.png") !important;
                background-size: cover !important;
                background-position: center top !important;
                background-attachment: fixed !important;
            }
        </style>
        """,
        unsafe_allow_html=True
    )
    st.markdown(
        """
        <div class="nav-bar">
            <div class="nav-logo">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B1528" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg>
                WanderSync
            </div>
            <div class="nav-links"><span>Features</span><span>About</span><span>Support</span></div>
            <div class="nav-user">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )
    st.markdown('<div class="hero-wrapper"></div>', unsafe_allow_html=True)
    col_left, col_spacer, col_right = st.columns([1.1, 0.15, 0.85])

    with col_left:
        st.markdown(
            """
            <div class="pill-badge">✦ Premium AI Travel Companion</div>
            <div class="hero-heading">Synchronize Your<br>Wanderlust with<br><span class="highlight">Precision.</span></div>
            <div class="hero-desc">Experience travel planning elevated by artificial intelligence. Curated itineraries, intelligent forecasting, and seamless logistics—designed for the modern explorer.</div>
            """,
            unsafe_allow_html=True
        )
        cta_col1, cta_col2, _ = st.columns([0.45, 0.45, 0.10])
        with cta_col1:
            st.button("Start Your Journey", key="cta_start")
        with cta_col2:
            st.button("See How It Works", key="cta_video")

    with col_right:
        with st.form(key="auth_form", clear_on_submit=False):
            title = "Join WanderSync Premium" if st.session_state.auth_mode == "signup" else "Welcome Back"
            subtitle = "Unlock personalized, AI-driven itineraries." if st.session_state.auth_mode == "signup" else "Log in to your account."
            st.markdown(f'<div class="card-title">{title}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="card-subtitle">{subtitle}</div>', unsafe_allow_html=True)

            google_url = get_google_auth_url()
            st.markdown(
                f"""
                <a href="{google_url}" target="_self" style="text-decoration: none;">
                    <div class="social-btn social-google">
                        <svg width="18" height="18" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/></svg>
                        Continue with Google
                    </div>
                </a>
                <div class="auth-divider">OR</div>
                """,
                unsafe_allow_html=True
            )

            if st.session_state.auth_mode == "signup":
                full_name = st.text_input("Full Name", placeholder="Full Name", key="su_name")
                phone = st.text_input("Phone Number", placeholder="Phone Number", key="su_phone")
                email = st.text_input("Email address", placeholder="Email address", key="su_email")
                password = st.text_input("Password", type="password", placeholder="Password", key="su_pass")
                submitted = st.form_submit_button("Create Premium Account")

                if submitted:
                    if not full_name.strip() or not phone.strip() or not email.strip() or not password.strip():
                        st.error("All fields are required.")
                    else:
                        try:
                            user = auth.create_user(email=email.strip(), password=password.strip(), display_name=full_name.strip())
                            name_parts = full_name.strip().split(" ", 1)
                            first_name = name_parts[0]
                            last_name = name_parts[1] if len(name_parts) > 1 else ""

                            db.collection("users").document(user.uid).set({
                                "first_name": first_name,
                                "last_name": last_name,
                                "phone": phone.strip(),
                                "email": email.strip(),
                                "role": "user"
                            })

                            st.success("Account created successfully! Switching to login.")
                            st.session_state.auth_mode = "login"
                            st.rerun()
                        except Exception as e:
                            st.error(map_firebase_error(str(e)))
            else:
                email = st.text_input("Email address", placeholder="Email address", key="li_email")
                password = st.text_input("Password", type="password", placeholder="Password", key="li_pass")
                submitted = st.form_submit_button("Sign In")

                if submitted:
                    if not email.strip() or not password.strip():
                        st.error("Both Email and Password are required.")
                    else:
                        try:
                            url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
                            r = requests.post(url, json={"email": email.strip(), "password": password.strip(), "returnSecureToken": True})

                            if r.status_code == 200:
                                st.session_state.user = r.json()['localId']
                                st.rerun()
                            else:
                                st.error(map_firebase_error(r.json().get("error", {}).get("message", "")))
                        except Exception:
                            st.error("Authentication request failed. Please check your connection.")

            st.markdown('<div class="terms-text">By joining, you agree to our Terms of Service and Privacy Policy.</div>', unsafe_allow_html=True)

        toggle_label = "Already have an account? Log in" if st.session_state.auth_mode == "signup" else "Don't have an account? Sign up"
        st.button(toggle_label, on_click=toggle_auth, key="auth_toggle_btn")

def dashboard_page():
    st.markdown(
        """
        <style>
        [data-testid="stAppViewContainer"] { background: #ffffff !important; }
        .block-container { padding-top: 2rem !important; padding-bottom: 120px !important; max-width: 900px !important; }
        section[data-testid="stSidebar"] { background: rgba(255, 255, 255, 0.55) !important; backdrop-filter: blur(25px) saturate(180%) !important; border-right: 1px solid rgba(11, 21, 40, 0.08) !important; }
        section[data-testid="stSidebar"] .stButton > button { width: 100% !important; background-color: #ffffff !important; border: 1px solid rgba(11, 21, 40, 0.1) !important; color: #0B1528 !important; font-family: 'Montserrat', sans-serif !important; font-weight: 700 !important; border-radius: 12px !important; padding: 10px !important; transition: all 0.2s ease !important; box-shadow: 0 2px 4px rgba(0,0,0,0.02) !important; }
        section[data-testid="stSidebar"] .stButton > button:hover { background-color: #f4f6f9 !important; border-color: #0B1528 !important; transform: translateY(-1px) !important; }
        header[data-testid="stHeader"] { background: transparent !important; box-shadow: none !important; }
        header[data-testid="stHeader"] svg { stroke: #0B1528 !important; }
        [data-testid="stChatMessage"] { background-color: transparent !important; padding: 1rem 0 !important; }
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) { background-color: #f8f9fc !important; border-radius: 24px !important; padding: 1.2rem 1.5rem !important; margin: 0.8rem 0 !important; }
        [data-testid="stBottom"] { background: #ffffff !important; border: 1px solid rgba(11, 21, 40, 0.1) !important; border-radius: 40px !important; padding: 12px 12px !important; box-shadow: 0 8px 25px rgba(0, 0, 0, 0.05) !important; max-width: 850px !important; margin: 0 auto 25px auto !important; width: calc(100% - 2rem) !important; display: flex !important; align-items: center !important; }
        [data-testid="stBottomBlockContainer"] { background: transparent !important; padding: 0 !important; }
        [data-testid="stBottom"] > div > div > div { gap: 0 !important; }
        [data-testid="stBottom"] .element-container { margin-bottom: 0 !important; }
        [data-testid="stBottom"] [data-testid="stHorizontalBlock"] { gap: 12px !important; align-items: center !important; margin: 0 !important; padding: 0 !important; }
        [data-testid="stBottom"] [data-testid="column"] { padding: 0 !important; }
        [data-testid="stBottom"] .stSelectbox { margin-bottom: 0 !important; }
        [data-testid="stBottom"] [data-baseweb="select"] > div { background: #f4f6f9 !important; border: none !important; box-shadow: none !important; border-radius: 20px !important; min-height: 42px !important; padding: 0 12px !important; cursor: pointer !important; }
        [data-testid="stBottom"] [data-baseweb="select"] * { font-size: 0.85rem !important; font-weight: 700 !important; color: #0B1528 !important; }
        [data-testid="stBottom"] [data-testid="stChatInput"] { background: transparent !important; border: none !important; box-shadow: none !important; border-radius: 0 !important; padding: 0 !important; }
        [data-testid="stBottom"] [data-testid="stChatInput"] > div { background: transparent !important; border: none !important; padding: 0 !important; }
        [data-testid="stBottom"] [data-testid="stChatInput"] textarea { background: transparent !important; min-height: 42px !important; padding: 10px 12px !important; font-size: 0.95rem !important; color: #0B1528 !important; border: none !important; }
        [data-testid="stBottom"] [data-testid="stChatInput"] textarea:focus { box-shadow: none !important; }
        [data-testid="stBottom"] [data-testid="stChatInput"] button { background: #0B1528 !important; border-radius: 50% !important; width: 38px !important; height: 38px !important; padding: 0 !important; margin: 2px 4px 0 0 !important; }
        [data-testid="stBottom"] [data-testid="stChatInput"] button svg { fill: #ffffff !important; }
        div[data-testid="stVerticalBlock"] > div[style*="flex-direction: column"] > div[data-testid="stVerticalBlock"] { gap: 0 !important; }
        </style>
        """, 
        unsafe_allow_html=True
    )
    
    with st.sidebar:
        st.markdown(
            """
            <div style="display: flex; align-items: center; gap: 10px; padding: 0.5rem 0.25rem 1.5rem 0.25rem; border-bottom: 1px solid rgba(0,0,0,0.06); margin-bottom: 1rem;">
                <span style="font-size: 1.2rem; font-weight: 800; color: #0B1528; font-family: 'Poppins', sans-serif;">WanderSync</span>
            </div>
            """, 
            unsafe_allow_html=True
        )
        st.button("＋ New Journey", on_click=clear_chat, use_container_width=True)
        st.markdown('<div style="font-size: 0.7rem; font-weight: 800; color: #64748b; text-transform: uppercase; letter-spacing: 1px; margin: 1.5rem 0 0.5rem 0;">History</div>', unsafe_allow_html=True)
        
        try:
            raw_sessions = db.collection("chat_sessions").where(filter=FieldFilter("uid", "==", st.session_state.user)).stream()
            sessions_list = []
            for session in raw_sessions:
                data = session.to_dict()
                data['id'] = session.id
                data['updated_at'] = data.get('updated_at', datetime.now(timezone.utc)) 
                sessions_list.append(data)
                
            sessions_list.sort(key=lambda x: x['updated_at'], reverse=True)
            
            if len(sessions_list) == 0:
                st.markdown('<div style="color: #64748b; font-size: 0.85rem; padding: 0 12px;">No trips yet. Send a message to start!</div>', unsafe_allow_html=True)
            else:
                for s_data in sessions_list:
                    s_id = s_data['id']
                    if st.button(s_data.get("title", "Untitled Trip"), key=f"btn_{s_id}", use_container_width=True):
                        switch_session(s_id)
        except Exception as e:
            logging.error("Sidebar Error", exc_info=True)
            
        st.markdown('<div style="margin-top: auto; padding-top: 2rem;"></div>', unsafe_allow_html=True)
        st.button("Log Out", on_click=logout, use_container_width=True)

    if len(st.session_state.messages) == 0:
        st.markdown(
            """
            <div style="text-align: center; margin-top: 15vh; padding-bottom: 50px;">
                <h1 style="font-family: 'Poppins', sans-serif; font-weight: 800; color: #0B1528; font-size: 3.2rem; letter-spacing: -1px; margin-bottom: 0.5rem;">Hello, Explorer.</h1>
                <p style="color: #64748b; font-size: 1.1rem; font-weight: 500;">Anticipation refined. Where shall we engineer your next journey?</p>
            </div>
            """, 
            unsafe_allow_html=True
        )
        if not st.session_state.suggestions:
            st.session_state.suggestions = ["Plan a 5-day trip from Seattle to Tokyo.", "Budget honeymoon in Amalfi Coast", "Family vacation in Orlando"]
    else:
        if st.session_state.has_more_messages:
            col1, col2, col3 = st.columns([1, 2, 1])
            with col2:
                if st.button("Load previous messages ⬆️", use_container_width=True):
                    load_paginated_messages(st.session_state.active_session_id)
                    st.rerun()
                    
        for msg in st.session_state.messages:
            if msg["role"] != "system":
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"], unsafe_allow_html=True)

    bottom_container = st.bottom if hasattr(st, "bottom") else st._bottom
        
    with bottom_container:
        if st.session_state.suggestions and not st.session_state.is_generating:
            st.markdown("""
                <style>
                .suggestion-container { display: flex; flex-wrap: wrap; gap: 8px; padding: 0 12px 12px 12px; margin-top: -10px; max-width: 850px; margin-left: auto; margin-right: auto; }
                </style>
                <div class="suggestion-container">
            """, unsafe_allow_html=True)
            
            cols = st.columns(len(st.session_state.suggestions))
            for i, suggestion in enumerate(st.session_state.suggestions):
                with cols[i]:
                    if st.button(f"✦ {suggestion}", key=f"sugg_btn_{i}"):
                        st.session_state.suggestion_clicked = suggestion
                        st.session_state.suggestions = []
                        st.rerun()

        col_model, col_input = st.columns([0.25, 0.75], vertical_alignment="center")
        
        with col_model:
            selected_model = st.selectbox(
                "Model Engine",
                list(MODEL_MAP.keys()),
                key="model_selector",
                label_visibility="collapsed"
            )
            
        with col_input:
            chat_input_val = st.chat_input("Ask WanderSync or select a starting path...")

    inferred_input = None
    if st.session_state.suggestion_clicked:
        inferred_input = st.session_state.suggestion_clicked
        st.session_state.suggestion_clicked = None
    elif chat_input_val:
        inferred_input = chat_input_val
        st.session_state.suggestions = []

    if inferred_input:
        st.session_state.is_generating = True
        
        if not st.session_state.active_session_id:
            st.session_state.active_session_id = create_chat_session(st.session_state.user, inferred_input)
            
        st.session_state.messages.append({"role": "user", "content": inferred_input})
        save_message_to_db(st.session_state.active_session_id, "user", inferred_input)
        
        with st.chat_message("user"):
            st.markdown(inferred_input)
        
        with st.chat_message("assistant"):
            try:
                spinner_placeholder = st.empty()
                spinner_placeholder.markdown(
                    """
                    <div style="display: flex; align-items: center; gap: 12px; color: #0B1528; font-weight: 700; font-family: 'Montserrat', sans-serif; padding: 15px 0;">
                        <div style="width: 20px; height: 20px; border: 3px solid #e2e8f0; border-top-color: #0B1528; border-radius: 50%; animation: spin 1s linear infinite;"></div>
                        <style>@keyframes spin { 100% { transform: rotate(360deg); } }</style>
                        WanderSync is analyzing your request...
                    </div>
                    """, 
                    unsafe_allow_html=True
                )

                system_msg_content = """You are WanderSync, a premium AI travel architect. 
                Your goal is to gather EXACTLY 4 pieces of information from the user:
                1. Origin (Starting location)
                2. Destination (Target location)
                3. Travel Dates (or duration)
                4. Budget
                
                If ANY of these are missing, politely ask for the missing information.
                Once ALL 4 are provided, you MUST call the `plan_trip` tool to generate the comprehensive itinerary. Do NOT provide an itinerary directly in plain text."""

                is_gemini = "gemini" in MODEL_MAP[selected_model].lower()
                
                response_placeholder = st.empty()
                full_response = ""
                tool_call_name = None
                tool_call_args = {}
                has_cleared_spinner = False

                if is_gemini:
                    plan_trip_tool = types.Tool(
                        function_declarations=[
                            types.FunctionDeclaration(
                                name="plan_trip",
                                description="Generates a complete, rich travel itinerary including hotels, packing lists, and day-by-day routing.",
                                parameters={
                                    "type": "OBJECT",
                                    "properties": {
                                        "origin": {"type": "STRING"},
                                        "destination": {"type": "STRING"},
                                        "dates": {"type": "STRING"},
                                        "budget": {"type": "STRING"},
                                        "hotel_stay": {"type": "STRING", "description": "Specific hotel recommendation and estimated nightly cost"},
                                        "packing_list": {
                                            "type": "ARRAY", 
                                            "items": {"type": "STRING"}, 
                                            "description": "List of 4 to 5 essential items detailing what to wear and pack"
                                        },
                                        "itinerary": {
                                            "type": "ARRAY",
                                            "items": {
                                                "type": "OBJECT",
                                                "properties": {
                                                    "day": {"type": "STRING", "description": "e.g., Day 1"},
                                                    "plan": {"type": "STRING", "description": "Detailed travel and activity routing for this day"}
                                                }
                                            }
                                        }
                                    },
                                    "required": ["origin", "destination", "dates", "budget", "hotel_stay", "packing_list", "itinerary"]
                                }
                            )
                        ]
                    )
                    
                    formatted_messages = []
                    for msg in st.session_state.messages[-8:]:
                        role = "user" if msg["role"] == "user" else "model"
                        formatted_messages.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))
                    
                    config = types.GenerateContentConfig(
                        system_instruction=system_msg_content,
                        tools=[plan_trip_tool],
                        thinking_level="medium" 
                    )
                    
                    stream = genai_client.models.generate_content_stream(
                        model=MODEL_MAP[selected_model],
                        contents=formatted_messages,
                        config=config
                    )
                    
                    for chunk in stream:
                        if not has_cleared_spinner:
                            spinner_placeholder.empty()
                            has_cleared_spinner = True
                        
                        if chunk.function_calls:
                            for fc in chunk.function_calls:
                                tool_call_name = fc.name
                                try:
                                    tool_call_args = dict(fc.args) if fc.args else {}
                                except:
                                    tool_call_args = fc.args
                                    
                                response_placeholder.markdown(
                                    """
                                    <div style="display: flex; align-items: center; gap: 12px; color: #0B1528; font-weight: 700; font-family: 'Montserrat', sans-serif; padding: 15px 0;">
                                        <div style="width: 20px; height: 20px; border: 3px solid #e2e8f0; border-top-color: #0B1528; border-radius: 50%; animation: spin 1s linear infinite;"></div>
                                        Orchestrating hotels, packing data, and routing vectors...
                                    </div>
                                    """, 
                                    unsafe_allow_html=True
                                )
                                
                        if chunk.text:
                            full_response += chunk.text
                            response_placeholder.markdown(full_response + "▌")
                            time.sleep(0.015)
                
                else:
                    groq_tools = [
                        {
                            "type": "function",
                            "function": {
                                "name": "plan_trip",
                                "description": "Generates a complete, rich travel itinerary including hotels, packing lists, and day-by-day routing.",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "origin": {"type": "string"},
                                        "destination": {"type": "string"},
                                        "dates": {"type": "string"},
                                        "budget": {"type": "string"},
                                        "hotel_stay": {"type": "string", "description": "Specific hotel recommendation and estimated nightly cost"},
                                        "packing_list": {
                                            "type": "array", 
                                            "items": {"type": "string"}, 
                                            "description": "List of 4 to 5 essential items detailing what to wear and pack"
                                        },
                                        "itinerary": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "day": {"type": "string", "description": "e.g., Day 1"},
                                                    "plan": {"type": "string", "description": "Detailed travel and activity routing for this day"}
                                                }
                                            }
                                        }
                                    },
                                    "required": ["origin", "destination", "dates", "budget", "hotel_stay", "packing_list", "itinerary"]
                                }
                            }
                        }
                    ]
                    
                    system_msg_dict = {"role": "system", "content": system_msg_content}
                    api_messages = [system_msg_dict] + [{"role": msg["role"], "content": msg["content"]} for msg in st.session_state.messages[-4:]]
                    
                    stream = groq_client.chat.completions.create(
                        model=MODEL_MAP[selected_model],
                        messages=api_messages,
                        tools=groq_tools,
                        tool_choice="auto",
                        stream=True,
                        temperature=0.2,
                        max_tokens=2000
                    )
                    
                    tool_call_args_str = ""
                    for chunk in stream:
                        if not has_cleared_spinner:
                            spinner_placeholder.empty()
                            has_cleared_spinner = True
                            
                        if chunk.choices and chunk.choices[0].delta:
                            delta = chunk.choices[0].delta
                            if getattr(delta, 'tool_calls', None):
                                tc = delta.tool_calls[0]
                                if getattr(tc.function, 'name', None):
                                    tool_call_name = tc.function.name
                                if getattr(tc.function, 'arguments', None):
                                    tool_call_args_str += tc.function.arguments
                                
                                response_placeholder.markdown(
                                    """
                                    <div style="display: flex; align-items: center; gap: 12px; color: #0B1528; font-weight: 700; font-family: 'Montserrat', sans-serif; padding: 15px 0;">
                                        <div style="width: 20px; height: 20px; border: 3px solid #e2e8f0; border-top-color: #0B1528; border-radius: 50%; animation: spin 1s linear infinite;"></div>
                                        Orchestrating hotels, packing data, and routing vectors...
                                    </div>
                                    """, 
                                    unsafe_allow_html=True
                                )
                            elif getattr(delta, 'content', None):
                                full_response += delta.content
                                response_placeholder.markdown(full_response + "▌")
                                time.sleep(0.015)
                                
                    if tool_call_name == "plan_trip" and tool_call_args_str:
                        tool_call_args = json.loads(tool_call_args_str)

                if tool_call_name == "plan_trip":
                    origin = tool_call_args.get("origin", "Unknown Origin")
                    destination = tool_call_args.get("destination", "Unknown Destination")
                    dates = tool_call_args.get("dates", "Unknown Dates")
                    budget = tool_call_args.get("budget", "Unknown Budget")
                    hotel_stay = tool_call_args.get("hotel_stay", "Data unavailable.")
                    packing_list = tool_call_args.get("packing_list", [])
                    itinerary = tool_call_args.get("itinerary", [])
                    
                    packing_html = "".join([f"<li style='margin-bottom: 6px;'>{item}</li>" for item in packing_list])
                    itinerary_html = "".join([f"<div style='margin-bottom: 15px;'><strong style='color: #0B1528; font-size: 0.95rem;'>{day.get('day', '')}</strong><br><span style='color: #64748b; font-size: 0.9rem; line-height: 1.4; display: inline-block; margin-top: 4px;'>{day.get('plan', '')}</span></div>" for day in itinerary])
                    
                    image_url = fetch_location_image(destination)
                    
                    card_html = f"""
<div style="background: rgba(255, 255, 255, 0.85); backdrop-filter: blur(20px); border-radius: 20px; box-shadow: 0 10px 30px rgba(0,0,0,0.08); overflow: hidden; margin: 10px 0; border: 1px solid rgba(11,21,40,0.1);">
    <div style="width: 100%; height: 200px; background-image: url('{image_url}'); background-size: cover; background-position: center; position: relative;">
        <div style="position: absolute; bottom: 0; left: 0; right: 0; background: linear-gradient(to top, rgba(11,21,40,0.8), transparent); padding: 25px 20px 15px 20px;">
            <h3 style="margin: 0; color: #ffffff; font-family: 'Poppins', sans-serif; font-size: 1.8rem; font-weight: 800; text-shadow: 0 2px 4px rgba(0,0,0,0.3);">
                {destination} Escape
            </h3>
        </div>
    </div>
    <div style="padding: 24px;">
        <div style="display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 25px;">
            <div style="background: #f4f6f9; padding: 8px 14px; border-radius: 12px; color: #0B1528; font-size: 0.85rem; font-weight: 700; border: 1px solid rgba(11,21,40,0.05);">📍 From: {origin}</div>
            <div style="background: #f4f6f9; padding: 8px 14px; border-radius: 12px; color: #0B1528; font-size: 0.85rem; font-weight: 700; border: 1px solid rgba(11,21,40,0.05);">📅 {dates}</div>
            <div style="background: #f4f6f9; padding: 8px 14px; border-radius: 12px; color: #0B1528; font-size: 0.85rem; font-weight: 700; border: 1px solid rgba(11,21,40,0.05);">💰 {budget}</div>
        </div>
        <div style="margin-bottom: 25px;">
            <h4 style="color: #0B1528; font-family: 'Poppins', sans-serif; margin: 0 0 10px 0; font-size: 1.1rem; border-bottom: 2px solid #f4f6f9; padding-bottom: 5px;">🏨 Accommodation & Pricing</h4>
            <p style="color: #64748b; margin: 0; font-size: 0.95rem; line-height: 1.6;">{hotel_stay}</p>
        </div>
        <div style="margin-bottom: 25px;">
            <h4 style="color: #0B1528; font-family: 'Poppins', sans-serif; margin: 0 0 10px 0; font-size: 1.1rem; border-bottom: 2px solid #f4f6f9; padding-bottom: 5px;">🎒 What to Pack & Wear</h4>
            <ul style="color: #64748b; margin: 0; padding-left: 20px; font-size: 0.95rem; line-height: 1.6;">
                {packing_html}
            </ul>
        </div>
        <div>
            <h4 style="color: #0B1528; font-family: 'Poppins', sans-serif; margin: 0 0 15px 0; font-size: 1.1rem; border-bottom: 2px solid #f4f6f9; padding-bottom: 5px;">🗓️ Complete Itinerary</h4>
            <div style="border-left: 2px solid #e2e8f0; padding-left: 18px; margin-left: 6px;">
                {itinerary_html}
            </div>
        </div>
    </div>
</div>
"""
                    response_placeholder.markdown(card_html, unsafe_allow_html=True)
                    st.session_state.messages.append({"role": "assistant", "content": card_html})
                    save_message_to_db(st.session_state.active_session_id, "assistant", card_html)
                    
                    st.session_state.suggestions = [
                        "Adjust dates.",
                        "Tighten budget.",
                        "Change accommodation.",
                        "Start new journey!"
                    ]
                else:
                    response_placeholder.markdown(full_response)
                    st.session_state.messages.append({"role": "assistant", "content": full_response})
                    save_message_to_db(st.session_state.active_session_id, "assistant", full_response)
                
            except Exception as e:
                logging.error("Generative API Error", exc_info=True)
                error_msg = "I encountered a hiccup processing this route. Please try again."
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
        
        st.session_state.is_generating = False
        st.rerun()

page_auth = st.Page(auth_page, title="Welcome", url_path="login", default=True)
page_dash = st.Page(dashboard_page, title="Dashboard", url_path="dashboard")

if st.session_state.user is None:
    pg = st.navigation([page_auth])
else:
    pg = st.navigation([page_dash])

pg.run()
