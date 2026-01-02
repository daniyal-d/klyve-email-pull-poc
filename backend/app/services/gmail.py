"""Gmail API service for fetching and processing emails"""
import base64
from typing import Optional, List, Dict, Any
from datetime import datetime
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from ..models.schemas import (
    EmailMessage,
    EmailThread,
    EmailParticipant,
)


class GmailService:
    """Service for interacting with Gmail API"""
    
    def __init__(self, credentials: Credentials):
        self.service = build("gmail", "v1", credentials=credentials)
        self.user_email = self._get_user_email()
    
    def _get_user_email(self) -> str:
        """Get the authenticated user's email address"""
        profile = self.service.users().getProfile(userId="me").execute()
        return profile.get("emailAddress", "")
    
    def _parse_email_address(self, raw: str) -> EmailParticipant:
        """Parse email address from 'Name <email@example.com>' format"""
        if "<" in raw and ">" in raw:
            name = raw.split("<")[0].strip().strip('"')
            email = raw.split("<")[1].split(">")[0].strip()
        else:
            name = None
            email = raw.strip()
        return EmailParticipant(email=email, name=name if name else None)
    
    def _get_header(self, headers: List[Dict], name: str) -> Optional[str]:
        """Get a specific header value from headers list"""
        for header in headers:
            if header.get("name", "").lower() == name.lower():
                return header.get("value", "")
        return None
    
    def _decode_body(self, data: str) -> str:
        """Decode base64url encoded body"""
        try:
            decoded = base64.urlsafe_b64decode(data.encode("utf-8"))
            return decoded.decode("utf-8", errors="replace")
        except Exception:
            return ""
    
    def _extract_body(self, payload: Dict) -> tuple[Optional[str], Optional[str]]:
        """Extract text and HTML body from message payload"""
        text_body = None
        html_body = None
        
        def process_parts(parts: List[Dict]):
            nonlocal text_body, html_body
            for part in parts:
                mime_type = part.get("mimeType", "")
                if mime_type == "text/plain" and not text_body:
                    body_data = part.get("body", {}).get("data", "")
                    if body_data:
                        text_body = self._decode_body(body_data)
                elif mime_type == "text/html" and not html_body:
                    body_data = part.get("body", {}).get("data", "")
                    if body_data:
                        html_body = self._decode_body(body_data)
                elif "parts" in part:
                    process_parts(part["parts"])
        
        mime_type = payload.get("mimeType", "")
        if mime_type == "text/plain":
            body_data = payload.get("body", {}).get("data", "")
            if body_data:
                text_body = self._decode_body(body_data)
        elif mime_type == "text/html":
            body_data = payload.get("body", {}).get("data", "")
            if body_data:
                html_body = self._decode_body(body_data)
        elif "parts" in payload:
            process_parts(payload["parts"])
        
        return text_body, html_body
    
    def _extract_attachments(self, message_id: str, payload: Dict) -> List[Dict]:
        """Extract attachment metadata from message payload"""
        attachments = []
        
        def process_parts(parts: List[Dict]):
            for part in parts:
                if part.get("filename") and part.get("body", {}).get("attachmentId"):
                    attachments.append({
                        "message_id": message_id,
                        "attachment_id": part["body"]["attachmentId"],
                        "filename": part["filename"],
                        "mime_type": part.get("mimeType", ""),
                        "size": part.get("body", {}).get("size", 0),
                    })
                if "parts" in part:
                    process_parts(part["parts"])
        
        if "parts" in payload:
            process_parts(payload["parts"])
        
        return attachments
    
    def list_threads(
        self,
        query: str = "",
        max_results: int = 100,
    ) -> List[Dict]:
        """
        Phase 1: List threads with coarse query filter.
        Returns thread IDs and snippets only.
        """
        threads = []
        page_token = None
        
        while len(threads) < max_results:
            try:
                results = self.service.users().threads().list(
                    userId="me",
                    q=query,
                    maxResults=min(100, max_results - len(threads)),
                    pageToken=page_token,
                ).execute()
                
                batch = results.get("threads", [])
                threads.extend(batch)
                
                page_token = results.get("nextPageToken")
                if not page_token:
                    break
                    
            except HttpError as e:
                print(f"Error listing threads: {e}")
                break
        
        return threads[:max_results]
    
    def get_thread_metadata(self, thread_id: str) -> Optional[Dict]:
        """
        Phase 2: Get thread with metadata format only.
        Returns headers for classification without full body.
        """
        try:
            thread = self.service.users().threads().get(
                userId="me",
                id=thread_id,
                format="metadata",
                metadataHeaders=[
                    "From", "To", "Cc", "Subject", "Date",
                    "Precedence", "List-Unsubscribe", "Auto-Submitted",
                    "Content-Type", "X-Mailer"
                ],
            ).execute()
            return thread
        except HttpError as e:
            print(f"Error getting thread metadata {thread_id}: {e}")
            return None
    
    def get_thread_full(self, thread_id: str) -> Optional[EmailThread]:
        """
        Phase 3: Get full thread with all message bodies.
        Only call this for threads that pass classification.
        """
        try:
            thread = self.service.users().threads().get(
                userId="me",
                id=thread_id,
                format="full",
            ).execute()
            
            messages = []
            all_participants = set()
            
            for msg in thread.get("messages", []):
                headers = msg.get("payload", {}).get("headers", [])
                
                # Parse sender
                from_raw = self._get_header(headers, "From") or ""
                sender = self._parse_email_address(from_raw)
                all_participants.add(sender.email)
                
                # Parse recipients
                to_raw = self._get_header(headers, "To") or ""
                cc_raw = self._get_header(headers, "Cc") or ""
                recipients = []
                for addr in (to_raw + "," + cc_raw).split(","):
                    addr = addr.strip()
                    if addr:
                        participant = self._parse_email_address(addr)
                        recipients.append(participant)
                        all_participants.add(participant.email)
                
                # Parse date
                date_str = self._get_header(headers, "Date") or ""
                try:
                    # Handle various date formats
                    from email.utils import parsedate_to_datetime
                    date = parsedate_to_datetime(date_str)
                except Exception:
                    date = datetime.fromtimestamp(int(msg.get("internalDate", 0)) / 1000)
                
                # Extract body
                text_body, html_body = self._extract_body(msg.get("payload", {}))
                
                # Extract attachments
                attachments = self._extract_attachments(
                    msg["id"],
                    msg.get("payload", {})
                )
                
                message = EmailMessage(
                    message_id=msg["id"],
                    thread_id=thread_id,
                    subject=self._get_header(headers, "Subject") or "(No Subject)",
                    sender=sender,
                    recipients=recipients,
                    date=date,
                    snippet=msg.get("snippet", ""),
                    body_text=text_body,
                    body_html=html_body,
                    labels=msg.get("labelIds", []),
                    attachments=attachments,
                )
                messages.append(message)
            
            if not messages:
                return None
            
            # Sort messages by date
            messages.sort(key=lambda m: m.date)
            
            # Build participants list
            participants = [
                EmailParticipant(email=email)
                for email in all_participants
            ]
            
            return EmailThread(
                thread_id=thread_id,
                subject=messages[0].subject,
                participants=participants,
                messages=messages,
                first_date=messages[0].date,
                last_date=messages[-1].date,
                message_count=len(messages),
                snippet=thread.get("snippet", ""),
            )
            
        except HttpError as e:
            print(f"Error getting full thread {thread_id}: {e}")
            return None
    
    def get_attachment(self, message_id: str, attachment_id: str) -> Optional[bytes]:
        """Download attachment binary data"""
        try:
            attachment = self.service.users().messages().attachments().get(
                userId="me",
                messageId=message_id,
                id=attachment_id,
            ).execute()
            
            data = attachment.get("data", "")
            return base64.urlsafe_b64decode(data.encode("utf-8"))
        except HttpError as e:
            print(f"Error getting attachment: {e}")
            return None

