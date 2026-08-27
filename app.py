import streamlit as st
import requests
from core.firebase import (
    init_firebase, 
    map_firebase_error, 
    get_google_auth_url, 
    exchange_google_code, 
    sync_google_user_to_firebase
)

st.set_page_config(
    page_title="WanderSync", 
    page_icon="✈️", 
    layout="wide", 
    initial_sidebar_state="expanded" if st.session_state.get("user") else "collapsed"
)

with open("assets/css/style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

db, auth, FIREBASE_WEB_API_KEY = init_firebase()

# --- 1. SESSION STATE MANAGEMENT ---
if "auth_mode" not in st.session_state:
    st.session_state.auth_mode = "signup"
if "user" not in st.session_state:
    st.session_state.user = None
if "messages" not in st.session_state:
    st.session_state.messages = []

def toggle_auth():
    st.session_state.auth_mode = "login" if st.session_state.auth_mode == "signup" else "signup"

def logout():
    st.session_state.user = None
    st.session_state.messages = []
    st.rerun()

def clear_chat():
    st.session_state.messages = []
    st.rerun()

# --- 2. GOOGLE OAUTH INTERCEPTOR ---
if "code" in st.query_params and st.session_state.user is None:
    # 1. Grab the code FIRST
    code = st.query_params.get("code")
    
    # DO NOT clear query params here! It will abort the script.
    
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
    
    # 2. Safely exchange the code with Google
    user_info = exchange_google_code(code)
    
    if user_info:
        # 3. Save to Firebase and update local state
        uid = sync_google_user_to_firebase(user_info, db, auth)
        st.session_state.user = uid
        st.session_state.auth_mode = "login"
        
        # 4. Now that auth is finished, clear the URL and push to Dashboard
        st.query_params.clear() 
        st.rerun() 
    else:
        st.query_params.clear()
        st.error("Google authentication failed. Please try again.")
        st.stop()


# --- 3. PAGE: AUTHENTICATION (ROOT) ---
def auth_page():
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
        with cta_col1: st.button("Start Your Journey", key="cta_start")
        with cta_col2: st.button("See How It Works", key="cta_video")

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


# --- 4. PAGE: DASHBOARD CHAT UI ---
def dashboard_page():
    st.markdown(
        """
        <style>
            [data-testid="stAppViewContainer"] { 
                background: #ffffff !important; 
                background-image: none !important; 
            }
            .block-container { 
                padding-top: 2rem !important; 
                padding-bottom: 120px !important; 
                max-width: 850px !important; 
            }
            section[data-testid="stSidebar"] {
                background: #f8f9fa !important;
                border-right: 1px solid rgba(0, 0, 0, 0.06) !important;
                padding-top: 1rem !important;
            }
            header[data-testid="stHeader"] {
                background: transparent !important;
                box-shadow: none !important;
            }
            header[data-testid="stHeader"] svg {
                stroke: #1f1f1f !important; 
            }
            [data-testid="stChatMessage"] {
                background-color: transparent !important;
                padding: 1rem 0 !important;
            }
            [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
                background-color: #f0f4f9 !important;
                border-radius: 24px !important;
                padding: 1.2rem 1.5rem !important;
                margin: 0.8rem 0 !important;
            }
            div[data-testid="stBottomBlockContainer"] { 
                background: rgba(255, 255, 255, 0.95) !important;
                backdrop-filter: blur(20px) !important;
                border-top: 1px solid rgba(0, 0, 0, 0.04);
            }
            div[data-testid="stChatInput"] textarea {
                background: #f0f4f9 !important;
                border-radius: 24px !important;
                border: 1px solid transparent !important;
                padding: 14px 20px !important;
                color: #1f1f1f !important;
                font-size: 0.95rem !important;
                box-shadow: none !important;
            }
        </style>
        """, 
        unsafe_allow_html=True
    )
    
    # --- Sidebar Layout ---
    with st.sidebar:
        st.markdown(
            """
            <div style="display: flex; align-items: center; gap: 10px; padding: 0.5rem 0.25rem 1.5rem 0.25rem; border-bottom: 1px solid rgba(0,0,0,0.06); margin-bottom: 1rem;">
                <span style="font-size: 1.2rem; font-weight: 800; color: #1f1f1f; font-family: 'Poppins', sans-serif;">WanderSync</span>
            </div>
            """, 
            unsafe_allow_html=True
        )
        
        st.button("＋ New Journey", on_click=clear_chat, use_container_width=True)
        
        st.markdown('<div class="history-section-title" style="font-size: 0.7rem; font-weight: 700; color: #5e5e5e; text-transform: uppercase; letter-spacing: 1px; margin: 1.5rem 0 0.5rem 0;">Recent</div>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="history-item active" style="padding: 8px 12px; border-radius: 12px; background: #e3e3e3; font-size: 0.85rem; font-weight: 600; color: #1f1f1f; margin-bottom: 4px; cursor: pointer;">
                Current Planning Session
            </div>
            """, 
            unsafe_allow_html=True
        )
        
        st.markdown('<div style="margin-top: auto; padding-top: 2rem;"></div>', unsafe_allow_html=True)
        st.button("Log Out", on_click=logout, use_container_width=True)

    # --- Top Bar with Clean Model Selector ---
    top_col1, top_col2 = st.columns([0.7, 0.3])
    with top_col1:
        st.markdown(
            """
            <div>
                <h3 style="font-family: 'Poppins', sans-serif; font-weight: 800; color: #1f1f1f; margin: 0; font-size: 1.5rem;">Trip Planner</h3>
            </div>
            """,
            unsafe_allow_html=True
        )
    with top_col2:
        selected_model = st.selectbox(
            "Model Engine",
            [
                "Gemini 1.5 Pro", 
                "Gemini 1.5 Flash", 
                "Groq: GPT OSS 120B", 
                "Groq: GPT OSS 20B",
                "Groq: Qwen 3.8 27B",
                "Groq: Qwen 3.6 27B"
            ],
            key="model_selector",
            label_visibility="collapsed"
        )

    # --- Main Chat Area ---
    if len(st.session_state.messages) == 0:
        st.markdown(
            """
            <div style="text-align: center; margin-top: 15vh;">
                <h1 style="font-family: 'Poppins', sans-serif; font-weight: 800; color: #1f1f1f; font-size: 2.8rem; letter-spacing: -1px; margin-bottom: 0.5rem;">Hello, Explorer.</h1>
                <p style="color: #5e5e5e; font-size: 1.05rem; font-weight: 500;">How can WanderSync help you plan today?</p>
            </div>
            """, 
            unsafe_allow_html=True
        )
    else:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    # --- Standard Chat Input ---
    user_input = st.chat_input("Ask WanderSync...")
    
    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)
        
        with st.chat_message("assistant"):
            response_text = f"Planning initiated for: **{user_input}** using **{selected_model}**. Response streaming is ready."
            st.markdown(response_text)
            st.session_state.messages.append({"role": "assistant", "content": response_text})



# --- 5. CONDITIONAL ROUTING EXECUTION ---
page_auth = st.Page(auth_page, title="Welcome", url_path="login", default=True)
page_dash = st.Page(dashboard_page, title="Dashboard", url_path="dashboard", default=True)

if st.session_state.user is None:
    pg = st.navigation([page_auth])
else:
    pg = st.navigation([page_dash])

pg.run()
