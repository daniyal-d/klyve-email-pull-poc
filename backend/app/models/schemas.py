from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class EmailParticipant(BaseModel):
    """Represents an email participant"""
    email: str
    name: Optional[str] = None


class EmailMessage(BaseModel):
    """Represents a single email message"""
    message_id: str
    thread_id: str
    subject: str
    sender: EmailParticipant
    recipients: List[EmailParticipant]
    date: datetime
    snippet: str
    body_text: Optional[str] = None
    body_html: Optional[str] = None
    labels: List[str] = []
    attachments: List[dict] = []


class EmailThread(BaseModel):
    """Represents an email thread"""
    thread_id: str
    subject: str
    participants: List[EmailParticipant]
    messages: List[EmailMessage]
    first_date: datetime
    last_date: datetime
    message_count: int
    snippet: str


class ClassificationResult(BaseModel):
    """Result of email classification"""
    is_networking: bool
    confidence: float
    reason: str
    tier: str  # "rules", "scoring", "llm"


class NetworkingEmail(BaseModel):
    """A classified networking email with extracted data"""
    thread_id: str
    subject: str
    participants: List[EmailParticipant]
    counterparty: EmailParticipant
    messages: List[EmailMessage]
    
    # Extracted metadata
    firm: Optional[str] = None
    dates: dict = {}  # first_contact, last_response
    last_response_by: Optional[str] = None
    meeting_happened: Optional[bool] = None
    status: Optional[str] = None
    next_steps: Optional[str] = None
    
    # Classification info
    classification: ClassificationResult
    
    # Attachments
    attachments: List[dict] = []


class ExtractionStatus(BaseModel):
    """Status of email extraction job"""
    status: str  # "idle", "running", "completed", "error"
    progress: int = 0
    total: int = 0
    current_step: str = ""
    networking_count: int = 0
    error: Optional[str] = None


class GmailAuthStatus(BaseModel):
    """Gmail OAuth status"""
    connected: bool
    email: Optional[str] = None


class UserSession(BaseModel):
    """User session data"""
    clerk_user_id: str
    gmail_email: Optional[str] = None
    gmail_tokens: Optional[dict] = None
    extraction_status: ExtractionStatus = ExtractionStatus(status="idle")

