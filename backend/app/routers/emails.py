"""Email extraction and classification routes"""
import asyncio
from typing import Dict, List
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

from ..config import get_settings
from ..models.schemas import (
    ExtractionStatus,
    NetworkingEmail,
    ClassificationResult,
    EmailParticipant,
)
from ..services.gmail import GmailService
from ..services.classifier import EmailClassifier
from ..services.llm import LLMService
from ..utils.storage import StorageService
from .auth import get_user_credentials, get_user_email, user_sessions

router = APIRouter(prefix="/emails", tags=["emails"])

# In-memory extraction status (use Redis in production)
extraction_jobs: Dict[str, ExtractionStatus] = {}

# Storage service
storage = StorageService()


def update_status(
    clerk_user_id: str,
    status: str,
    progress: int = 0,
    total: int = 0,
    current_step: str = "",
    networking_count: int = 0,
    error: str = None,
):
    """Update extraction status for a user"""
    extraction_jobs[clerk_user_id] = ExtractionStatus(
        status=status,
        progress=progress,
        total=total,
        current_step=current_step,
        networking_count=networking_count,
        error=error,
    )


async def run_extraction(
    clerk_user_id: str,
    max_threads: int = 200,
):
    """Email extraction POC"""
    try:
        credentials = get_user_credentials(clerk_user_id)
        user_email = get_user_email(clerk_user_id)
        
        # Initialize services
        gmail = GmailService(credentials)
        
        # Try to use LLM if available
        try:
            llm = LLMService()
            if not llm.is_available():
                print("Ollama not available, proceeding without LLM")
                llm = None
        except Exception as e:
            print(f"LLM initialization failed: {e}")
            llm = None
        
        classifier = EmailClassifier(user_email, llm)
        
        # Phase 1: List threads with coarse query
        update_status(
            clerk_user_id,
            status="running",
            current_step="Fetching email threads...",
        )
        
        # Query for networking/recruitment outreach emails
        # Emails sent by user with networking intent keywords
        query = (
            'from:me '
            '("chat" OR "connect" OR "call" OR "alumni" OR "outreach" OR '
            '"coffee" OR "intro" OR "informational" OR "networking" OR '
            '"reaching out" OR "career" OR "opportunity") '
            '-filename:ics '  # Exclude calendar invites
            '-subject:"calendar" -subject:"invite" -subject:"accepted" '
            '-subject:"declined" -subject:"tentative" '
        )
        
        threads = gmail.list_threads(query=query, max_results=max_threads)
        total_threads = len(threads)
        
        update_status(
            clerk_user_id,
            status="running",
            progress=0,
            total=total_threads,
            current_step=f"Found {total_threads} candidate threads",
        )
        
        # Phase 2 & 3: Classify and fetch full threads
        networking_emails: List[NetworkingEmail] = []
        
        for i, thread_info in enumerate(threads):
            thread_id = thread_info["id"]
            snippet = thread_info.get("snippet", "")
            
            update_status(
                clerk_user_id,
                status="running",
                progress=i + 1,
                total=total_threads,
                current_step=f"Classifying thread {i + 1}/{total_threads}",
                networking_count=len(networking_emails),
            )
            
            # Get thread metadata for classification
            metadata_thread = gmail.get_thread_metadata(thread_id)
            if not metadata_thread:
                continue
            
            # Run Tier 1 and Tier 2 classification
            result, needs_llm = await classifier.classify_thread(
                metadata_thread=metadata_thread,
                snippet=snippet,
            )
            
            # If needs LLM and uncertain, fetch full thread
            if needs_llm or (result.confidence < 0.7 and result.is_networking):
                full_thread = gmail.get_thread_full(thread_id)
                if full_thread and llm:
                    result, _ = await classifier.classify_thread(
                        metadata_thread=metadata_thread,
                        snippet=snippet,
                        full_thread=full_thread,
                    )
            
            # If classified as networking, fetch full thread and extract data
            if result.is_networking:
                full_thread = gmail.get_thread_full(thread_id)
                if full_thread:
                    # Determine counterparty (the non-user participant)
                    counterparty = None
                    for participant in full_thread.participants:
                        if participant.email.lower() != user_email.lower():
                            counterparty = participant
                            break
                    
                    if not counterparty:
                        counterparty = EmailParticipant(email="unknown")
                    
                    # Extract metadata using LLM if available
                    extracted_data = {}
                    if llm:
                        messages_text = []
                        for msg in full_thread.messages[:5]:
                            messages_text.append(
                                f"From: {msg.sender.email}\n"
                                f"Subject: {msg.subject}\n"
                                f"Date: {msg.date}\n"
                                f"Body: {(msg.body_text or msg.snippet)[:500]}\n"
                            )
                        context = "\n---\n".join(messages_text)
                        extracted_data = await llm.extract_metadata(user_email, context)
                    
                    # Collect all attachments
                    all_attachments = []
                    for msg in full_thread.messages:
                        all_attachments.extend(msg.attachments)
                    
                    networking_email = NetworkingEmail(
                        thread_id=full_thread.thread_id,
                        subject=full_thread.subject,
                        participants=full_thread.participants,
                        counterparty=counterparty,
                        messages=full_thread.messages,
                        firm=extracted_data.get("firm"),
                        dates={
                            "first_contact": full_thread.first_date.isoformat(),
                            "last_response": full_thread.last_date.isoformat(),
                        },
                        last_response_by=full_thread.messages[-1].sender.email if full_thread.messages else None,
                        meeting_happened=extracted_data.get("meeting_happened"),
                        status=extracted_data.get("status"),
                        next_steps=extracted_data.get("next_steps"),
                        classification=result,
                        attachments=all_attachments,
                    )
                    
                    networking_emails.append(networking_email)
            
            # Small delay to avoid rate limiting
            await asyncio.sleep(0.1)
        
        # Save to file
        update_status(
            clerk_user_id,
            status="running",
            progress=total_threads,
            total=total_threads,
            current_step="Saving to file...",
            networking_count=len(networking_emails),
        )
        
        output_path = storage.save_emails(user_email, networking_emails)
        
        # Store in session for quick access
        user_sessions[clerk_user_id]["networking_emails"] = [
            e.model_dump() for e in networking_emails
        ]
        
        update_status(
            clerk_user_id,
            status="completed",
            progress=total_threads,
            total=total_threads,
            current_step=f"Completed! Found {len(networking_emails)} networking emails",
            networking_count=len(networking_emails),
        )
        
    except Exception as e:
        print(f"Extraction error: {e}")
        import traceback
        traceback.print_exc()
        update_status(
            clerk_user_id,
            status="error",
            error=str(e),
        )


@router.post("/extract")
async def start_extraction(
    clerk_user_id: str,
    max_threads: int = 200,
    background_tasks: BackgroundTasks = None,
):
    """Start email extraction job"""
    # Check if Gmail is connected
    credentials = get_user_credentials(clerk_user_id)
    
    # Check if extraction is already running
    current_status = extraction_jobs.get(clerk_user_id)
    if current_status and current_status.status == "running":
        raise HTTPException(
            status_code=400,
            detail="Extraction already in progress"
        )
    
    # Clear previous data
    user_email = get_user_email(clerk_user_id)
    storage.clear_user_data(user_email)
    
    # Start background extraction
    update_status(clerk_user_id, status="running", current_step="Starting...")
    background_tasks.add_task(run_extraction, clerk_user_id, max_threads)
    
    return {"status": "started"}


@router.get("/status", response_model=ExtractionStatus)
async def get_extraction_status(clerk_user_id: str):
    """Get current extraction status"""
    status = extraction_jobs.get(clerk_user_id)
    if not status:
        return ExtractionStatus(status="idle")
    return status


@router.get("/results")
async def get_extraction_results(clerk_user_id: str):
    """Get extracted networking emails"""
    session = user_sessions.get(clerk_user_id)
    if not session:
        raise HTTPException(status_code=404, detail="No session found")
    
    emails = session.get("networking_emails", [])
    
    # Also try to load from file if not in session
    if not emails:
        user_email = get_user_email(clerk_user_id)
        if user_email:
            emails = storage.load_emails(user_email)
    
    return {"emails": emails, "count": len(emails)}


@router.get("/download")
async def download_results(clerk_user_id: str):
    """Download networking emails as JSONL.gz file"""
    user_email = get_user_email(clerk_user_id)
    if not user_email:
        raise HTTPException(status_code=404, detail="Gmail not connected")
    
    output_path = storage.get_output_path(user_email)
    
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="No extraction results found")
    
    return FileResponse(
        path=str(output_path),
        filename=f"networking_emails_{user_email}.jsonl.gz",
        media_type="application/gzip",
    )

