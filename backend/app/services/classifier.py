"""Email classification pipeline for identifying networking emails"""
import re
from typing import Dict, List, Optional, Tuple
from ..models.schemas import ClassificationResult, EmailThread


class EmailClassifier:
    """
    Three-tier classification pipeline:
    - Tier 1: Hard filters (header-based rules) - FREE
    - Tier 2: Cheap scoring (pattern matching) - FREE  
    - Tier 3: LLM classification (for uncertain cases) - uses Ollama
    """
    
    # Patterns that indicate bulk/automated emails (should be rejected)
    BULK_SENDER_PATTERNS = [
        r"noreply",
        r"no-reply",
        r"do-not-reply",
        r"donotreply",
        r"notification",
        r"notifications",
        r"calendar-notification",
        r"mailer-daemon",
        r"postmaster",
        r"automated",
        r"auto-",
        r"newsletter",
        r"marketing",
        r"promo",
        r"deals@",
        r"offers@",
        r"support@",
        r"help@",
        r"info@",
        r"team@",
    ]
    
    # Patterns that indicate networking intent (positive signals)
    NETWORKING_PATTERNS = [
        r"coffee\s*chat",
        r"quick\s*call",
        r"informational\s*interview",
        r"connect\s*(with\s*you|on|about)",
        r"network(ing)?",
        r"intro(duction)?",
        r"following\s*up",
        r"follow\s*up",
        r"thank\s*you\s*for\s*(your\s*time|meeting|speaking|chatting)",
        r"great\s*(meeting|speaking|chatting|talking)",
        r"touch\s*base",
        r"catch\s*up",
        r"pick\s*your\s*brain",
        r"learn\s*(more\s*)?about\s*(your|the)",
        r"career\s*(advice|guidance|path)",
        r"alumni",
        r"mentor(ship)?",
        r"referral",
        r"opportunity",
        r"position",
        r"role\s*(at|with)",
        r"job\s*(opening|opportunity)",
        r"hiring",
        r"resume",
        r"application",
        r"interview",
        r"recruiter",
        r"reaching\s*out",
        r"would\s*love\s*to\s*(connect|chat|speak|talk)",
        r"interested\s*in\s*(learning|hearing|speaking)",
        r"(your|the)\s*company",
        r"(your|the)\s*firm",
        r"investment\s*bank",
        r"consulting",
        r"internship",
    ]
    
    # Patterns that indicate non-networking (negative signals)
    NON_NETWORKING_PATTERNS = [
        r"unsubscribe",
        r"opt.?out",
        r"privacy\s*policy",
        r"terms\s*(of\s*service|and\s*conditions)",
        r"password\s*reset",
        r"verification\s*code",
        r"order\s*(confirmation|shipped|delivered)",
        r"receipt\s*(for|from)",
        r"invoice",
        r"billing",
        r"payment",
        r"subscription",
        r"upgrade\s*(your|to)",
        r"sale|discount|%\s*off",
        r"limited\s*time",
        r"act\s*now",
        r"calendar\s*invite",
        r"event\s*reminder",
        r"meeting\s*(reminder|updated|cancelled)",
        # Additional non-networking patterns
        r"weekly\s*(digest|update|summary)",
        r"newsletter",
        r"announcement",
        r"automated\s*message",
        r"do\s*not\s*reply",
        r"account\s*(update|activity|security)",
        r"new\s*feature",
        r"product\s*update",
        r"release\s*notes",
        r"survey",
        r"feedback\s*request",
        r"confirm\s*your\s*(email|account)",
        r"welcome\s*to",
        r"getting\s*started",
        r"invitation\s*to\s*join",
        r"shared\s*(a\s*)?(document|file|folder)",
        r"commented\s*on",
        r"mentioned\s*you",
        r"assigned\s*to\s*you",
        r"due\s*(date|tomorrow|today)",
        r"reminder:",
        r"fyi",
        r"group\s*(email|message)",
        r"mailing\s*list",
        r"class\s*(announcement|update)",
        r"assignment\s*(due|posted)",
        r"grade\s*(posted|updated)",
    ]
    
    def __init__(self, user_email: str, llm_service=None):
        self.user_email = user_email.lower()
        self.llm_service = llm_service
    
    def _check_bulk_headers(self, headers: Dict[str, str]) -> bool:
        """Check if headers indicate bulk/automated email"""
        # Check Precedence header
        precedence = headers.get("precedence", "").lower()
        if precedence in ["bulk", "list", "junk"]:
            return True
        
        # Check Auto-Submitted header
        auto_submitted = headers.get("auto-submitted", "").lower()
        if auto_submitted and auto_submitted != "no":
            return True
        
        # Check for List-Unsubscribe header
        if headers.get("list-unsubscribe"):
            return True
        
        # Check Content-Type for calendar
        content_type = headers.get("content-type", "").lower()
        if "text/calendar" in content_type:
            return True
        
        return False
    
    def _check_sender_pattern(self, sender_email: str) -> bool:
        """Check if sender matches bulk/automated patterns"""
        sender_lower = sender_email.lower()
        for pattern in self.BULK_SENDER_PATTERNS:
            if re.search(pattern, sender_lower):
                return True
        return False
    
    def _extract_headers_dict(self, metadata_thread: Dict) -> Dict[str, str]:
        """Extract headers as a dictionary from thread metadata"""
        headers = {}
        for msg in metadata_thread.get("messages", []):
            for header in msg.get("payload", {}).get("headers", []):
                name = header.get("name", "").lower()
                value = header.get("value", "")
                if name not in headers:  # Take first occurrence
                    headers[name] = value
        return headers
    
    def _calculate_score(
        self,
        subject: str,
        snippet: str,
        sender_email: str,
        recipient_count: int,
        is_reply: bool,
        is_forward: bool,
    ) -> Tuple[int, List[str]]:
        """
        Calculate networking likelihood score based on patterns.
        Returns (score, list of matched patterns)
        """
        score = 0
        matched_patterns = []
        text = f"{subject} {snippet}".lower()
        
        # Check positive networking patterns
        for pattern in self.NETWORKING_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                score += 2
                matched_patterns.append(f"+pattern: {pattern}")
        
        # Check negative patterns
        for pattern in self.NON_NETWORKING_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                score -= 3
                matched_patterns.append(f"-pattern: {pattern}")
        
        # 1:1 emails are more likely networking
        if recipient_count == 1:
            score += 2
            matched_patterns.append("+one-to-one")
        elif recipient_count > 5:
            score -= 2
            matched_patterns.append("-many recipients")
        
        # Replies suggest ongoing conversation
        if is_reply:
            score += 1
            matched_patterns.append("+is reply")
        
        # Check sender domain
        sender_domain = sender_email.split("@")[-1].lower() if "@" in sender_email else ""
        
        # Educational domains are often networking
        if sender_domain.endswith(".edu"):
            score += 1
            matched_patterns.append("+edu domain")
        
        # Check if sender is not from common bulk domains
        bulk_domains = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com"]
        if sender_domain and sender_domain not in bulk_domains:
            # Corporate domain - could be recruiter/professional
            score += 1
            matched_patterns.append("+corporate domain")
        
        return score, matched_patterns
    
    def classify_tier1(self, metadata_thread: Dict) -> Optional[ClassificationResult]:
        """
        Tier 1: Hard filters based on headers.
        Returns ClassificationResult with is_networking=False if definitely not networking.
        Returns None if should proceed to Tier 2.
        """
        headers = self._extract_headers_dict(metadata_thread)
        
        # Check bulk headers
        if self._check_bulk_headers(headers):
            return ClassificationResult(
                is_networking=False,
                confidence=0.95,
                reason="Bulk/automated email headers detected",
                tier="rules"
            )
        
        # Check sender patterns
        sender = headers.get("from", "")
        # Extract email from "Name <email>" format
        if "<" in sender:
            sender_email = sender.split("<")[1].split(">")[0]
        else:
            sender_email = sender
        
        if self._check_sender_pattern(sender_email):
            return ClassificationResult(
                is_networking=False,
                confidence=0.90,
                reason=f"Sender pattern indicates automated email: {sender_email}",
                tier="rules"
            )
        
        # Check subject for obvious non-networking
        subject = headers.get("subject", "").lower()
        obvious_non_networking = [
            "your order", "order confirmation", "shipping",
            "password reset", "verification code", "verify your",
            "receipt for", "payment received", "invoice",
            "weekly digest", "weekly update", "newsletter",
            "account activity", "security alert", "sign-in",
            "shared a document", "shared a file", "commented on",
            "mentioned you", "assigned to you", "due date",
            "reminder:", "fyi:", "announcement",
            "class update", "assignment due", "grade posted",
            "welcome to", "getting started", "confirm your",
            "invitation to join", "new message from",
            "unsubscribe", "opt out", "mailing list",
        ]
        for phrase in obvious_non_networking:
            if phrase in subject:
                return ClassificationResult(
                    is_networking=False,
                    confidence=0.90,
                    reason=f"Subject indicates non-networking email: {phrase}",
                    tier="rules"
                )
        
        # Passed Tier 1 - proceed to Tier 2
        return None
    
    def classify_tier2(
        self,
        metadata_thread: Dict,
        snippet: str = "",
    ) -> ClassificationResult:
        """
        Tier 2: Pattern-based scoring.
        Returns classification with confidence based on score.
        """
        headers = self._extract_headers_dict(metadata_thread)
        
        subject = headers.get("subject", "")
        sender = headers.get("from", "")
        to = headers.get("to", "")
        cc = headers.get("cc", "")
        
        # Extract sender email
        if "<" in sender:
            sender_email = sender.split("<")[1].split(">")[0]
        else:
            sender_email = sender
        
        # Count recipients
        all_recipients = f"{to},{cc}"
        recipient_count = len([r for r in all_recipients.split(",") if r.strip()])
        
        # Check if reply/forward
        subject_lower = subject.lower()
        is_reply = subject_lower.startswith("re:")
        is_forward = subject_lower.startswith("fwd:") or subject_lower.startswith("fw:")
        
        # Calculate score
        score, matched_patterns = self._calculate_score(
            subject=subject,
            snippet=snippet,
            sender_email=sender_email,
            recipient_count=recipient_count,
            is_reply=is_reply,
            is_forward=is_forward,
        )
        
        # Convert score to classification
        # Since query already filters for networking keywords, be less strict
        if score >= 3:
            # Positive score with networking patterns = networking
            return ClassificationResult(
                is_networking=True,
                confidence=min(0.95, 0.7 + score * 0.03),
                reason=f"Networking score ({score}): {', '.join(matched_patterns[:3])}",
                tier="scoring"
            )
        elif score <= -2:
            # Strong negative signals = NOT networking
            return ClassificationResult(
                is_networking=False,
                confidence=min(0.90, 0.6 + abs(score) * 0.05),
                reason=f"Non-networking score ({score}): {', '.join(matched_patterns[:3])}",
                tier="scoring"
            )
        else:
            # Score -1 to 2: Uncertain - use LLM if available
            return ClassificationResult(
                is_networking=False,  # Default to NOT networking
                confidence=0.5,
                reason=f"Uncertain score ({score}): {', '.join(matched_patterns[:3])}",
                tier="scoring"
            )
    
    async def classify_tier3(
        self,
        thread: EmailThread,
    ) -> ClassificationResult:
        """
        Tier 3: LLM classification for uncertain cases.
        Uses full thread content for context.
        """
        if not self.llm_service:
            # No LLM available - return uncertain result
            return ClassificationResult(
                is_networking=False,
                confidence=0.5,
                reason="No LLM available for uncertain classification",
                tier="llm"
            )
        
        # Build context for LLM
        messages_text = []
        for msg in thread.messages[:5]:  # Limit to first 5 messages
            messages_text.append(
                f"From: {msg.sender.email}\n"
                f"To: {', '.join(r.email for r in msg.recipients[:3])}\n"
                f"Subject: {msg.subject}\n"
                f"Date: {msg.date}\n"
                f"Body: {(msg.body_text or msg.snippet)[:500]}\n"
            )
        
        full_context = "\n---\n".join(messages_text)
        
        result = await self.llm_service.classify_thread(
            user_email=self.user_email,
            thread_context=full_context,
        )
        
        return ClassificationResult(
            is_networking=result.get("is_networking", False),
            confidence=result.get("confidence", 0.7),
            reason=result.get("reason", "LLM classification"),
            tier="llm"
        )
    
    async def classify_thread(
        self,
        metadata_thread: Dict,
        snippet: str = "",
        full_thread: Optional[EmailThread] = None,
    ) -> Tuple[ClassificationResult, bool]:
        """
        Full classification pipeline.
        Returns (result, needs_full_fetch) - needs_full_fetch indicates if LLM was needed.
        """
        # Tier 1: Hard filters
        tier1_result = self.classify_tier1(metadata_thread)
        if tier1_result:
            return tier1_result, False
        
        # Tier 2: Pattern scoring
        tier2_result = self.classify_tier2(metadata_thread, snippet)
        
        # If confident, return result
        if tier2_result.confidence >= 0.7:
            return tier2_result, False
        
        # Tier 3: LLM (if available and we have full thread)
        if full_thread and self.llm_service:
            tier3_result = await self.classify_tier3(full_thread)
            return tier3_result, True
        
        # If LLM not available or no full thread, use Tier 2 result
        # Be CONSERVATIVE - don't classify as networking unless confident
        # Borderline cases stay as NOT networking
        return tier2_result, False

