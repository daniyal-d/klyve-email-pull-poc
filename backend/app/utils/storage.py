"""Storage utilities for saving networking emails"""
import gzip
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List
from ..models.schemas import NetworkingEmail


class StorageService:
    """Service for storing networking emails as JSONL.gz files"""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.attachments_dir = self.data_dir / "attachments"
        self.attachments_dir.mkdir(parents=True, exist_ok=True)
    
    def _serialize_email(self, email: NetworkingEmail) -> dict:
        """Convert NetworkingEmail to JSON-serializable dict"""
        data = email.model_dump()
        
        # Convert datetime objects to ISO strings
        def convert_dates(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            elif isinstance(obj, dict):
                return {k: convert_dates(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_dates(item) for item in obj]
            return obj
        
        return convert_dates(data)
    
    def get_output_path(self, user_email: str) -> Path:
        """Get the output file path for a user"""
        # Sanitize email for filename
        safe_email = user_email.replace("@", "_at_").replace(".", "_")
        return self.data_dir / f"{safe_email}_networking.jsonl.gz"
    
    def save_emails(
        self,
        user_email: str,
        emails: List[NetworkingEmail],
    ) -> str:
        """
        Save networking emails to a compressed JSONL file.
        Returns the path to the saved file.
        """
        output_path = self.get_output_path(user_email)
        
        with gzip.open(output_path, "wt", encoding="utf-8") as f:
            for email in emails:
                json_line = json.dumps(self._serialize_email(email))
                f.write(json_line + "\n")
        
        return str(output_path)
    
    def append_email(
        self,
        user_email: str,
        email: NetworkingEmail,
    ) -> None:
        """Append a single email to the JSONL file"""
        output_path = self.get_output_path(user_email)
        
        # Read existing content if file exists
        existing_lines = []
        if output_path.exists():
            with gzip.open(output_path, "rt", encoding="utf-8") as f:
                existing_lines = f.readlines()
        
        # Append new email and write back
        with gzip.open(output_path, "wt", encoding="utf-8") as f:
            for line in existing_lines:
                f.write(line)
            json_line = json.dumps(self._serialize_email(email))
            f.write(json_line + "\n")
    
    def load_emails(self, user_email: str) -> List[dict]:
        """Load networking emails from storage"""
        output_path = self.get_output_path(user_email)
        
        if not output_path.exists():
            return []
        
        emails = []
        with gzip.open(output_path, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    emails.append(json.loads(line))
        
        return emails
    
    def save_attachment(
        self,
        thread_id: str,
        filename: str,
        data: bytes,
    ) -> str:
        """Save attachment binary data"""
        thread_dir = self.attachments_dir / thread_id
        thread_dir.mkdir(parents=True, exist_ok=True)
        
        # Sanitize filename
        safe_filename = "".join(
            c for c in filename if c.isalnum() or c in "._-"
        )
        
        file_path = thread_dir / safe_filename
        with open(file_path, "wb") as f:
            f.write(data)
        
        return str(file_path)
    
    def get_attachment_path(self, thread_id: str, filename: str) -> Path:
        """Get path to an attachment"""
        safe_filename = "".join(
            c for c in filename if c.isalnum() or c in "._-"
        )
        return self.attachments_dir / thread_id / safe_filename
    
    def clear_user_data(self, user_email: str) -> None:
        """Clear all stored data for a user"""
        output_path = self.get_output_path(user_email)
        if output_path.exists():
            output_path.unlink()

