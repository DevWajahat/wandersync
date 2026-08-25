import streamlit as st

st.set_page_config(
    page_title="WanderSync",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "auth_mode" not in st.session_state:
    st.session_state.auth_mode = "signup"

def toggle_auth():
    st.session_state.auth_mode = (
        "login" if st.session_state.auth_mode == "signup" else "signup"
    )

custom_css = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@600;700;800&family=Montserrat:wght@400;500;600;700;800&display=swap');

    * {
        font-family: 'Montserrat', sans-serif !important;
    }

    /* Force Light Background with Overlay */
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(to right, rgba(255, 255, 255, 0.95) 0%, rgba(255, 255, 255, 0.15) 50%, rgba(255, 255, 255, 0.9) 100%),
                    url("https://i.ibb.co/qHDn6xT/screen.png");
        background-size: cover;
        background-position: center top;
        background-attachment: fixed;
    }

    header, [data-testid="stHeader"], [data-testid="stToolbar"], footer, #MainMenu {
        display: none !important;
        visibility: hidden !important;
    }

    .block-container {
        padding: 0rem 4rem 2rem 4rem !important;
        max-width: 1400px !important;
        margin: 0 auto !important;
    }

    label[data-testid="stWidgetLabel"] {
        display: none !important;
    }

    /* Light Glassmorphism Header */
    .nav-bar {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 70px;
        background: rgba(255, 255, 255, 0.75) !important;
        backdrop-filter: blur(25px) saturate(200%) !important;
        -webkit-backdrop-filter: blur(25px) saturate(200%) !important;
        border-bottom: 1px solid rgba(0, 0, 0, 0.05) !important;
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0 5rem;
        z-index: 999;
        box-shadow: 0 4px 30px rgba(0, 0, 0, 0.03) !important;
    }

    .nav-logo {
        font-size: 1.45rem;
        font-weight: 900;
        color: #0B1528;
        display: flex;
        align-items: center;
        gap: 8px;
        letter-spacing: -0.5px;
    }

    .nav-links {
        display: flex;
        gap: 3rem;
        font-weight: 700;
        color: #333333;
        font-size: 0.95rem;
    }

    .nav-user {
        width: 38px;
        height: 38px;
        border-radius: 9999px;
        background-color: #0B1528;
        color: white;
        display: flex;
        align-items: center;
        justify-content: center;
    }

    .hero-wrapper {
        margin-top: 130px;
    }

    .pill-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: #ffffff;
        border: 1px solid rgba(11, 21, 40, 0.15);
        padding: 8px 18px;
        border-radius: 50px;
        font-size: 0.75rem;
        font-weight: 800;
        letter-spacing: 2px;
        color: #0B1528;
        margin-bottom: 1.5rem;
        text-transform: uppercase;
        box-shadow: 0 4px 10px rgba(0,0,0,0.02);
    }

    /* Light Mode Typography */
    .hero-heading {
        font-family: 'Poppins', sans-serif !important;
        font-size: 4rem;
        font-weight: 800;
        line-height: 1.1;
        color: #111111 !important;
        letter-spacing: -1px;
        margin-bottom: 1.5rem;
    }

    .hero-heading .highlight {
        color: #0B1528 !important;
    }

    .hero-desc {
        font-size: 1.1rem;
        color: #333333 !important;
        line-height: 1.6;
        max-width: 500px;
        margin-bottom: 2.5rem;
        font-weight: 600;
    }

    /* Apple-style iOS Light Glassmorphism Form */
    div[data-testid="stForm"] {
        background: rgba(255, 255, 255, 0.65) !important;
        backdrop-filter: blur(30px) saturate(200%) !important;
        -webkit-backdrop-filter: blur(30px) saturate(200%) !important;
        border: 1px solid rgba(11, 21, 40, 0.1) !important;
        border-radius: 30px !important;
        padding: 2.5rem 2.2rem !important;
        box-shadow: 0 20px 40px rgba(0, 0, 0, 0.08) !important;
    }

    .card-title {
        font-size: 1.7rem;
        font-weight: 900;
        color: #0B1528;
        text-align: center;
        margin-bottom: 8px;
        letter-spacing: -0.5px;
    }

    .card-subtitle {
        font-size: 0.95rem;
        color: #555555;
        text-align: center;
        margin-bottom: 1.8rem;
        font-weight: 600;
    }

    .social-btn {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        width: 100%;
        padding: 12px;
        border-radius: 50px;
        font-size: 0.9rem;
        font-weight: 700;
        margin-bottom: 12px;
        cursor: pointer;
        transition: all 0.2s ease;
        letter-spacing: 0.5px;
    }

    .social-google {
        background: #ffffff;
        color: #111111;
        border: 1px solid rgba(0, 0, 0, 0.1);
        box-shadow: 0 4px 10px rgba(0,0,0,0.03);
    }

    .social-apple {
        background: #0B1528;
        color: #ffffff;
        border: 1px solid #0B1528;
    }

    .auth-divider {
        display: flex;
        align-items: center;
        text-align: center;
        color: #888888;
        font-size: 0.8rem;
        font-weight: 800;
        margin: 1.5rem 0;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .auth-divider::before, .auth-divider::after {
        content: '';
        flex: 1;
        border-bottom: 1px solid rgba(0, 0, 0, 0.1);
    }
    .auth-divider:not(:empty)::before { margin-right: 1em; }
    .auth-divider:not(:empty)::after { margin-left: 1em; }

    /* Streamlit Default Input Reset */
    div[data-testid="stTextInput"] input {
        background: rgba(255, 255, 255, 0.9) !important;       
        padding: 14px 20px !important;
        font-size: 0.95rem !important;
        color: #111111 !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 5px rgba(0,0,0,0.02) inset !important;
    }

    div[data-testid="stTextInput"] input:focus {
        background: #ffffff !important;
        border-color: #0B1528 !important;
        box-shadow: 0 0 0 2px rgba(11, 21, 40, 0.2) !important;
    }

    /* Fix the broken "visibility" text on password inputs by hiding the default Streamlit toggle button */
    [data-testid="stTextInput"] button {
        display: none !important;
    }

    .terms-text {
        font-size: 0.75rem;
        color: #666666;
        text-align: center;
        margin-top: 1.5rem;
        line-height: 1.5;
        font-weight: 600;
    }

    /* ======================================================== */
    /* TARGETING BUTTONS DIRECTLY (OVERRIDING DEFAULT STREAMLIT) */
    /* ======================================================== */

    /* Reset ALL Streamlit Buttons to remove default gray borders */
    .stButton > button, div[data-testid="stFormSubmitButton"] > button {
        border-radius: 9999px !important;
        transition: all 0.3s ease !important;
        padding: 12px 24px !important;
        line-height: 1.5 !important;
    }

    /* 1. "Start Your Journey" Button */
    [data-testid="column"]:nth-of-type(1) [data-testid="column"]:nth-of-type(1) button {
        background: #0B1528 !important;
        color: #ffffff !important;
        font-weight: 800 !important;
        border: 1px solid #0B1528 !important;
        box-shadow: 0 8px 20px rgba(11, 21, 40, 0.15) !important;
        width: 100% !important;
    }

    /* 2. "See How It Works" Button */
    [data-testid="column"]:nth-of-type(1) [data-testid="column"]:nth-of-type(2) button {
        background: transparent !important;
        color: #0B1528 !important;
        font-weight: 800 !important;
        border: 2px solid #0B1528 !important;
        box-shadow: none !important;
        width: 100% !important;
    }

    /* 3. Submit Form Button */
    div[data-testid="stFormSubmitButton"] button {
        background: #0B1528 !important;
        color: #ffffff !important;
        font-weight: 800 !important;
        font-size: 0.95rem !important;
        text-transform: uppercase !important;
        letter-spacing: 1.5px !important;
        border: 1px solid #0B1528 !important;
        width: 100% !important;
        box-shadow: 0 8px 20px rgba(11, 21, 40, 0.15) !important;
        margin-top: 0.8rem !important;
    }

    /* 4. Toggle Auth Button */
    [data-testid="column"]:nth-of-type(3) > [data-testid="stButton"] button {
        background: #ffffff !important;
        color: #0B1528 !important;
        font-weight: 700 !important;
        font-size: 0.9rem !important;
        border: 1px solid rgba(11, 21, 40, 0.15) !important;
        box-shadow: 0 4px 15px rgba(0,0,0,0.05) !important;
        display: block !important;
        margin: 1.5rem auto 0 auto !important;
    }
    
    /* Hover Effects for all buttons */
    .stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {
        opacity: 0.85 !important;
        transform: translateY(-2px) !important;
    }
</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)

st.markdown(
    """
<div class="nav-bar">
    <div class="nav-logo">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B1528" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>
        </svg>
        WanderSync
    </div>
    <div class="nav-links">
        <span>Features</span>
        <span>About</span>
        <span>Support</span>
    </div>
    <div class="nav-user">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
            <circle cx="12" cy="7" r="4"></circle>
        </svg>
    </div>
</div>
""",
    unsafe_allow_html=True,
)

st.markdown('<div class="hero-wrapper"></div>', unsafe_allow_html=True)
col_left, col_spacer, col_right = st.columns([1.1, 0.15, 0.85])

with col_left:
    st.markdown(
        """
        <div class="pill-badge">✦ Premium AI Travel Companion</div>
        <div class="hero-heading">
            Synchronize Your<br>Wanderlust with<br><span class="highlight">Precision.</span>
        </div>
        <div class="hero-desc">
            Experience travel planning elevated by artificial intelligence. Curated itineraries, intelligent forecasting, and seamless logistics—designed for the modern explorer.
        </div>
    """,
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, _ = st.columns([0.45, 0.45, 0.10])
    with cta_col1:
        st.button("Start Your Journey", key="cta_start")
    with cta_col2:
        st.button("See How It Works", key="cta_video")

with col_right:
    with st.form(key="auth_form", clear_on_submit=False):
        if st.session_state.auth_mode == "signup":
            st.markdown(
                '<div class="card-title">Join WanderSync Premium</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="card-subtitle">Unlock personalized, AI-driven itineraries.</div>',
                unsafe_allow_html=True,
            )

            # st.markdown(
            #     """
            #     <div class="social-btn social-google">
            #         <svg width="18" height="18" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/></svg>
            #         Continue with Google
            #     </div>
            #     <div class="social-btn social-apple">
            #         <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.81-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M15.97 6.37c.61-.75 1.04-1.8 0.92-2.85-.9.04-2 .6-2.65 1.35-.58.66-1.09 1.73-.96 2.76 1.01.08 2.08-.51 2.69-1.26z"/></svg>
            #         Continue with Apple
            #     </div>
            #     <div class="auth-divider">OR</div>
            # """,
            #     unsafe_allow_html=True,
            # )

            full_name = st.text_input(
                "Full Name",
                placeholder="Full Name",
                key="su_name",
            )
            phone = st.text_input(
                "Phone Number",
                placeholder="Phone Number",
                key="su_phone",
            )
            email = st.text_input(
                "Email address",
                placeholder="Email address",
                key="su_email",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Password",
                key="su_pass",
            )
            submitted = st.form_submit_button("Create Premium Account")

        else:
            st.markdown(
                '<div class="card-title">Welcome Back</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="card-subtitle">Log in to your account.</div>',
                unsafe_allow_html=True,
            )

            # st.markdown(
            #     """
            #     <div class="social-btn social-google">
            #         <svg width="18" height="18" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/></svg>
            #         Continue with Google
            #     </div>
            #     <div class="social-btn social-apple">
            #         <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.81-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M15.97 6.37c.61-.75 1.04-1.8 0.92-2.85-.9.04-2 .6-2.65 1.35-.58.66-1.09 1.73-.96 2.76 1.01.08 2.08-.51 2.69-1.26z"/></svg>
            #         Continue with Apple
            #     </div>
            #     <div class="auth-divider">OR</div>
            # """,
            #     unsafe_allow_html=True,
            # )

            email = st.text_input(
                "Email address",
                placeholder="Email address",
                key="li_email",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Password",
                key="li_pass",
            )
            submitted = st.form_submit_button("Sign In")

        st.markdown(
            '<div class="terms-text">By joining, you agree to our Terms of Service and Privacy Policy.</div>',
            unsafe_allow_html=True,
        )

    toggle_label = (
        "Already have an account? Log in"
        if st.session_state.auth_mode == "signup"
        else "Don't have an account? Sign up"
    )
    st.button(toggle_label, on_click=toggle_auth, key="auth_toggle_btn")
