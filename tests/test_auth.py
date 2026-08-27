from streamlit.testing.v1 import AppTest
from unittest.mock import patch

# Patch the core module directly to prevent app.py from auto-executing
@patch("core.firebase.init_firebase")
def test_auth_toggle_behavior(mock_init_firebase):
    mock_init_firebase.return_value = ("mock_db", "mock_auth", "mock_api_key")
    
    # AppTest handles executing the script safely in an isolated context
    at = AppTest.from_file("../app.py").run()
    
    assert at.session_state["auth_mode"] == "signup"
    
    for btn in at.button:
        if btn.label == "Already have an account? Log in":
            btn.click().run()
            break
            
    assert at.session_state["auth_mode"] == "login"


@patch("core.firebase.init_firebase")
def test_empty_signup_validation(mock_init_firebase):
    mock_init_firebase.return_value = ("mock_db", "mock_auth", "mock_api_key")
    at = AppTest.from_file("../app.py").run()
    
    for btn in at.button:
        if btn.label == "Create Premium Account":
            btn.click().run()
            break
            
    assert len(at.error) > 0
    assert at.error[0].value == "All fields are required."
