import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore, auth
import requests
import urllib.parse

def init_firebase():
    """Initializes the Firebase Admin SDK and returns the required clients."""
    if not firebase_admin._apps:
        cred = credentials.Certificate(".streamlit/wandersync-cf60e-firebase-adminsdk-fbsvc-d6bbc64393.json")
        firebase_admin.initialize_app(cred)

    db = firestore.client()
    web_api_key = st.secrets["FIREBASE_WEB_API_KEY"]
    
    return db, auth, web_api_key

def map_firebase_error(error_string):
    """Maps raw Firebase REST errors to user-friendly messages."""
    error_map = {
        "EMAIL_EXISTS": "This email is already registered. Please log in.",
        "INVALID_LOGIN_CREDENTIALS": "The email or password you entered is incorrect.",
        "INVALID_EMAIL": "Please enter a valid email address.",
        "WEAK_PASSWORD": "Your password must be at least 6 characters long.",
        "MISSING_PASSWORD": "Please enter your password.",
        "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many failed attempts. Please try again later."
    }
    for key, user_message in error_map.items():
        if key in error_string:
            return user_message
    return "An unexpected error occurred. Please try again."

def get_google_auth_url():
    """Generates the Google OAuth2 consent screen URL."""
    client_id = st.secrets["GOOGLE_CLIENT_ID"]
    redirect_uri = st.secrets["GOOGLE_REDIRECT_URI"]
    scope = "openid email profile"
    base_url = "https://accounts.google.com/o/oauth2/v2/auth"
    
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scope,
        "access_type": "online",
        "prompt": "select_account"
    }
    return f"{base_url}?{urllib.parse.urlencode(params)}"

def exchange_google_code(code):
    """Exchanges the redirect code for Google User Info."""
    token_url = "https://oauth2.googleapis.com/token"
    data = {
        "code": code,
        "client_id": st.secrets["GOOGLE_CLIENT_ID"],
        "client_secret": st.secrets["GOOGLE_CLIENT_SECRET"],
        "redirect_uri": st.secrets["GOOGLE_REDIRECT_URI"],
        "grant_type": "authorization_code"
    }
    
    response = requests.post(token_url, data=data)
    if response.status_code == 200:
        access_token = response.json().get("access_token")
        user_info_url = "https://www.googleapis.com/oauth2/v1/userinfo"
        user_info = requests.get(user_info_url, headers={"Authorization": f"Bearer {access_token}"}).json()
        return user_info
    return None

def sync_google_user_to_firebase(user_info, db, auth_client):
    """Checks if the Google user exists in Firebase. If not, creates them."""
    email = user_info.get("email")
    try:
        # Check if user already exists in Firebase Auth
        user = auth_client.get_user_by_email(email)
        uid = user.uid
    except auth_client.UserNotFoundError:
        # Create a new Firebase user if they don't exist
        user = auth_client.create_user(
            email=email,
            display_name=user_info.get("name"),
            email_verified=True
        )
        uid = user.uid
        
        # Save structured profile data to Firestore
        db.collection("users").document(uid).set({
            "first_name": user_info.get("given_name", ""),
            "last_name": user_info.get("family_name", ""),
            "phone": "",
            "email": email,
            "role": "user"
        })
    return uid
