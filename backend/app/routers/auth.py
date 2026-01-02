"""Gmail OAuth authentication routes"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
import json
import os

from ..config import get_settings
from ..models.schemas import GmailAuthStatus

router = APIRouter(prefix="/auth", tags=["auth"])

# In-memory session storage (use Redis/DB in production)
# Key: clerk_user_id, Value: { gmail_email, tokens }
user_sessions = {}


def get_oauth_flow(redirect_uri: str) -> Flow:
    """Create Google OAuth flow"""
    settings = get_settings()
    
    client_config = {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }
    
    flow = Flow.from_client_config(
        client_config,
        scopes=settings.gmail_scopes,
        redirect_uri=redirect_uri,
    )
    
    return flow


@router.get("/gmail/login")
async def gmail_login(clerk_user_id: str):
    """Initiate Gmail OAuth flow"""
    settings = get_settings()
    redirect_uri = f"{settings.backend_url}/auth/gmail/callback"
    
    flow = get_oauth_flow(redirect_uri)
    
    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=clerk_user_id,  # Pass clerk user ID through state
    )
    
    return {"authorization_url": authorization_url}


@router.get("/gmail/callback")
async def gmail_callback(code: str, state: str):
    """Handle Gmail OAuth callback"""
    import requests
    
    settings = get_settings()
    redirect_uri = f"{settings.backend_url}/auth/gmail/callback"
    
    try:
        # Manually exchange code for tokens to avoid scope mismatch issues
        token_response = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            }
        )
        
        token_data = token_response.json()
        
        if "error" in token_data:
            raise Exception(f"Token error: {token_data.get('error_description', token_data.get('error'))}")
        
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        
        # Create credentials manually
        credentials = Credentials(
            token=access_token,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.google_client_id,
            client_secret=settings.google_client_secret,
        )
        
        # Get user email from Google
        from googleapiclient.discovery import build
        service = build("oauth2", "v2", credentials=credentials)
        user_info = service.userinfo().get().execute()
        gmail_email = user_info.get("email", "")
        
        # Store tokens in session
        clerk_user_id = state
        user_sessions[clerk_user_id] = {
            "gmail_email": gmail_email,
            "tokens": {
                "token": access_token,
                "refresh_token": refresh_token,
                "token_uri": "https://oauth2.googleapis.com/token",
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "scopes": settings.gmail_scopes,
            }
        }
        
        # Redirect back to frontend
        return RedirectResponse(
            url=f"{settings.frontend_url}/dashboard?gmail_connected=true"
        )
        
    except Exception as e:
        print(f"OAuth callback error: {e}")
        import traceback
        traceback.print_exc()
        return RedirectResponse(
            url=f"{settings.frontend_url}/dashboard?gmail_error={str(e)}"
        )


@router.get("/gmail/status", response_model=GmailAuthStatus)
async def gmail_status(clerk_user_id: str):
    """Check if Gmail is connected for a user"""
    session = user_sessions.get(clerk_user_id)
    
    if session and session.get("gmail_email"):
        return GmailAuthStatus(
            connected=True,
            email=session["gmail_email"]
        )
    
    return GmailAuthStatus(connected=False)


@router.post("/gmail/disconnect")
async def gmail_disconnect(clerk_user_id: str):
    """Disconnect Gmail account"""
    if clerk_user_id in user_sessions:
        del user_sessions[clerk_user_id]
    
    return {"status": "disconnected"}


def get_user_credentials(clerk_user_id: str) -> Credentials:
    """Get Google credentials for a user (used by other services)"""
    session = user_sessions.get(clerk_user_id)
    
    if not session or not session.get("tokens"):
        raise HTTPException(
            status_code=401,
            detail="Gmail not connected. Please connect your Gmail account."
        )
    
    tokens = session["tokens"]
    
    return Credentials(
        token=tokens["token"],
        refresh_token=tokens.get("refresh_token"),
        token_uri=tokens["token_uri"],
        client_id=tokens["client_id"],
        client_secret=tokens["client_secret"],
        scopes=tokens["scopes"],
    )


def get_user_email(clerk_user_id: str) -> str:
    """Get Gmail email for a user"""
    session = user_sessions.get(clerk_user_id)
    if session:
        return session.get("gmail_email", "")
    return ""

