"use client";

import { useUser } from "@clerk/nextjs";
import { useEffect, useState, useCallback } from "react";
import { useSearchParams } from "next/navigation";
import {
  Mail,
  Link2,
  Link2Off,
  RefreshCw,
  Download,
  Calendar,
  MessageSquare,
  User,
  ChevronDown,
  ChevronUp,
  Loader2,
  AlertCircle,
  Sparkles,
} from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface EmailParticipant {
  email: string;
  name?: string;
}

interface EmailMessage {
  message_id: string;
  subject: string;
  sender: EmailParticipant;
  recipients: EmailParticipant[];
  date: string;
  snippet: string;
  body_text?: string;
}

interface NetworkingEmail {
  thread_id: string;
  subject: string;
  participants: EmailParticipant[];
  counterparty: EmailParticipant;
  messages: EmailMessage[];
  firm?: string;
  dates: {
    first_contact: string;
    last_response: string;
  };
  last_response_by?: string;
  meeting_happened?: boolean;
  status?: string;
  next_steps?: string;
  classification: {
    is_networking: boolean;
    confidence: number;
    reason: string;
    tier: string;
  };
}

interface ExtractionStatus {
  status: "idle" | "running" | "completed" | "error";
  progress: number;
  total: number;
  current_step: string;
  networking_count: number;
  error?: string;
}

interface GmailStatus {
  connected: boolean;
  email?: string;
}

function EmailThreadCard({
  email,
  isExpanded,
  onToggle,
}: {
  email: NetworkingEmail;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="card email-thread fade-in" style={{ animationDelay: "0.1s" }}>
      <div
        className="flex items-start justify-between cursor-pointer"
        onClick={onToggle}
      >
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-full bg-[var(--color-accent-dim)] flex items-center justify-center shrink-0">
              <User className="w-5 h-5 text-[var(--color-accent)]" />
            </div>
            <div className="min-w-0">
              <h3 className="font-medium truncate">{email.subject}</h3>
              <p className="text-sm text-[var(--color-text-secondary)] truncate">
                {email.counterparty.name || email.counterparty.email}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-sm text-[var(--color-text-muted)]">
            <span className="flex items-center gap-1">
              <Calendar className="w-4 h-4" />
              {formatDate(email.dates.first_contact)}
            </span>
            <span className="flex items-center gap-1">
              <MessageSquare className="w-4 h-4" />
              {email.messages.length} messages
            </span>
          </div>
        </div>

        <button className="btn btn-ghost p-2 ml-4">
          {isExpanded ? (
            <ChevronUp className="w-5 h-5" />
          ) : (
            <ChevronDown className="w-5 h-5" />
          )}
        </button>
      </div>

      {isExpanded && (
        <div className="mt-6 pt-6 border-t border-[var(--color-border)]">
          {/* Messages */}
          <div className="space-y-4">
            {email.messages.map((msg, idx) => (
              <div
                key={msg.message_id}
                className="pl-4 border-l-2 border-[var(--color-border)]"
              >
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm">
                      {msg.sender.name || msg.sender.email}
                    </span>
                    <span className="text-xs text-[var(--color-text-muted)]">
                      {formatDate(msg.date)}
                    </span>
                  </div>
                  <span className="text-xs text-[var(--color-text-muted)]">
                    #{idx + 1}
                  </span>
                </div>
                <p className="text-sm text-[var(--color-text-secondary)] whitespace-pre-wrap">
                  {msg.body_text || msg.snippet}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Dashboard() {
  const { user, isLoaded } = useUser();
  const searchParams = useSearchParams();

  const [gmailStatus, setGmailStatus] = useState<GmailStatus>({ connected: false });
  const [extractionStatus, setExtractionStatus] = useState<ExtractionStatus>({
    status: "idle",
    progress: 0,
    total: 0,
    current_step: "",
    networking_count: 0,
  });
  const [emails, setEmails] = useState<NetworkingEmail[]>([]);
  const [expandedThreads, setExpandedThreads] = useState<Set<string>>(new Set());
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const clerkUserId = user?.id || "";

  // Check Gmail connection status
  const checkGmailStatus = useCallback(async () => {
    if (!clerkUserId) return;

    try {
      const res = await fetch(
        `${API_URL}/auth/gmail/status?clerk_user_id=${clerkUserId}`
      );
      const data = await res.json();
      setGmailStatus(data);
    } catch (err) {
      console.error("Failed to check Gmail status:", err);
    }
  }, [clerkUserId]);

  // Check extraction status
  const checkExtractionStatus = useCallback(async () => {
    if (!clerkUserId) return;

    try {
      const res = await fetch(
        `${API_URL}/emails/status?clerk_user_id=${clerkUserId}`
      );
      const data = await res.json();
      setExtractionStatus(data);
    } catch (err) {
      console.error("Failed to check extraction status:", err);
    }
  }, [clerkUserId]);

  // Fetch extracted emails
  const fetchEmails = useCallback(async () => {
    if (!clerkUserId) return;

    try {
      const res = await fetch(
        `${API_URL}/emails/results?clerk_user_id=${clerkUserId}`
      );
      const data = await res.json();
      setEmails(data.emails || []);
    } catch (err) {
      console.error("Failed to fetch emails:", err);
    }
  }, [clerkUserId]);

  // Initialize
  useEffect(() => {
    if (!isLoaded || !user) return;

    const init = async () => {
      setIsLoading(true);
      await checkGmailStatus();
      await checkExtractionStatus();
      await fetchEmails();
      setIsLoading(false);
    };

    init();

    // Check for OAuth callback params
    const gmailConnected = searchParams.get("gmail_connected");
    const gmailError = searchParams.get("gmail_error");

    if (gmailConnected === "true") {
      checkGmailStatus();
    }
    if (gmailError) {
      setError(`Gmail connection failed: ${gmailError}`);
    }
  }, [isLoaded, user, searchParams, checkGmailStatus, checkExtractionStatus, fetchEmails]);

  // Poll for extraction status while running
  useEffect(() => {
    if (extractionStatus.status !== "running") return;

    const pollStatus = async () => {
      try {
        const res = await fetch(
          `${API_URL}/emails/status?clerk_user_id=${clerkUserId}`
        );
        const data = await res.json();
        setExtractionStatus(data);
        
        // Fetch emails when completed
        if (data.status === "completed") {
          const emailsRes = await fetch(
            `${API_URL}/emails/results?clerk_user_id=${clerkUserId}`
          );
          const emailsData = await emailsRes.json();
          setEmails(emailsData.emails || []);
        }
      } catch (err) {
        console.error("Polling error:", err);
      }
    };

    // Poll immediately, then every 500ms
    pollStatus();
    const interval = setInterval(pollStatus, 500);

    return () => clearInterval(interval);
  }, [extractionStatus.status, clerkUserId]);

  // Connect Gmail
  const connectGmail = async () => {
    try {
      const res = await fetch(
        `${API_URL}/auth/gmail/login?clerk_user_id=${clerkUserId}`
      );
      const data = await res.json();
      if (data.authorization_url) {
        window.location.href = data.authorization_url;
      }
    } catch (err) {
      setError("Failed to start Gmail connection");
    }
  };

  // Disconnect Gmail
  const disconnectGmail = async () => {
    try {
      await fetch(
        `${API_URL}/auth/gmail/disconnect?clerk_user_id=${clerkUserId}`,
        { method: "POST" }
      );
      setGmailStatus({ connected: false });
      setEmails([]);
    } catch (err) {
      setError("Failed to disconnect Gmail");
    }
  };

  // Start extraction
  const startExtraction = async () => {
    setError(null);
    // Set status immediately for instant UI feedback
    setExtractionStatus({
      status: "running",
      progress: 0,
      total: 0,
      current_step: "Starting...",
      networking_count: 0,
    });
    
    try {
      await fetch(
        `${API_URL}/emails/extract?clerk_user_id=${clerkUserId}&max_threads=200`,
        { method: "POST" }
      );
    } catch (err) {
      setError("Failed to start extraction");
      setExtractionStatus({
        status: "error",
        progress: 0,
        total: 0,
        current_step: "",
        networking_count: 0,
        error: "Failed to start extraction",
      });
    }
  };

  // Download results
  const downloadResults = () => {
    window.open(
      `${API_URL}/emails/download?clerk_user_id=${clerkUserId}`,
      "_blank"
    );
  };

  // Toggle thread expansion
  const toggleThread = (threadId: string) => {
    setExpandedThreads((prev) => {
      const next = new Set(prev);
      if (next.has(threadId)) {
        next.delete(threadId);
      } else {
        next.add(threadId);
      }
      return next;
    });
  };

  if (!isLoaded) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-[var(--color-accent)]" />
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="card max-w-md text-center">
          <h2 className="text-xl font-semibold mb-4">Sign In Required</h2>
          <p className="text-[var(--color-text-secondary)] mb-6">
            Please sign in to access the dashboard.
          </p>
          <a href="/" className="btn btn-primary">
            Go to Home
          </a>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen pt-20 p-6 md:p-8">
      <div className="max-w-5xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold mb-2">Dashboard</h1>
          <p className="text-[var(--color-text-secondary)]">
            Connect your Gmail and extract networking emails
          </p>
        </div>

        {/* Error message */}
        {error && (
          <div className="mb-6 p-4 rounded-lg bg-[var(--color-error)]/10 border border-[var(--color-error)]/30 flex items-center gap-3">
            <AlertCircle className="w-5 h-5 text-[var(--color-error)]" />
            <span className="text-[var(--color-error)]">{error}</span>
            <button
              onClick={() => setError(null)}
              className="ml-auto text-[var(--color-error)] hover:underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Gmail Connection Card */}
        <div className="card mb-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div
                className={`w-12 h-12 rounded-xl flex items-center justify-center ${
                  gmailStatus.connected
                    ? "bg-[var(--color-success)]/10"
                    : "bg-[var(--color-bg-tertiary)]"
                }`}
              >
                <Mail
                  className={`w-6 h-6 ${
                    gmailStatus.connected
                      ? "text-[var(--color-success)]"
                      : "text-[var(--color-text-muted)]"
                  }`}
                />
              </div>
              <div>
                <h3 className="font-medium">Gmail Connection</h3>
                {gmailStatus.connected ? (
                  <p className="text-sm text-[var(--color-success)]">
                    Connected as {gmailStatus.email}
                  </p>
                ) : (
                  <p className="text-sm text-[var(--color-text-muted)]">
                    Not connected
                  </p>
                )}
              </div>
            </div>

            {gmailStatus.connected ? (
              <div className="flex gap-3">
                <button
                  onClick={disconnectGmail}
                  className="btn btn-secondary"
                >
                  <Link2Off className="w-4 h-4" />
                  Disconnect
                </button>
              </div>
            ) : (
              <button onClick={connectGmail} className="btn btn-primary">
                <Link2 className="w-4 h-4" />
                Connect Gmail
              </button>
            )}
          </div>
        </div>

        {/* Extraction Controls */}
        {gmailStatus.connected && (
          <div className="card mb-6">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-xl bg-[var(--color-accent-dim)] flex items-center justify-center">
                  <Sparkles className="w-6 h-6 text-[var(--color-accent)]" />
                </div>
                <div>
                  <h3 className="font-medium">Email Extraction</h3>
                  {extractionStatus.status === "idle" && (
                    <p className="text-sm text-[var(--color-text-muted)]">
                      Ready to analyze your emails
                    </p>
                  )}
                  {extractionStatus.status === "running" && (
                    <p className="text-sm text-[var(--color-accent)]">
                      {extractionStatus.current_step}
                    </p>
                  )}
                  {extractionStatus.status === "completed" && (
                    <p className="text-sm text-[var(--color-success)]">
                      Found {extractionStatus.networking_count} networking emails
                    </p>
                  )}
                  {extractionStatus.status === "error" && (
                    <p className="text-sm text-[var(--color-error)]">
                      Error: {extractionStatus.error}
                    </p>
                  )}
                </div>
              </div>

              <div className="flex gap-3">
                {extractionStatus.status === "running" ? (
                  <button className="btn btn-secondary" disabled>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Extracting...
                  </button>
                ) : (
                  <button onClick={startExtraction} className="btn btn-primary">
                    <RefreshCw className="w-4 h-4" />
                    {emails.length > 0 ? "Re-extract" : "Extract Emails"}
                  </button>
                )}
                {emails.length > 0 && (
                  <button onClick={downloadResults} className="btn btn-secondary">
                    <Download className="w-4 h-4" />
                    Download
                  </button>
                )}
              </div>
            </div>

            {/* Progress bar */}
            {extractionStatus.status === "running" && extractionStatus.total > 0 && (
              <div className="mt-4">
                <div className="flex justify-between text-sm text-[var(--color-text-muted)] mb-2">
                  <span>
                    Progress: {extractionStatus.progress}/{extractionStatus.total}
                  </span>
                  <span>
                    Found: {extractionStatus.networking_count} networking emails
                  </span>
                </div>
                <div className="progress-bar">
                  <div
                    className="progress-bar-fill"
                    style={{
                      width: `${(extractionStatus.progress / extractionStatus.total) * 100}%`,
                    }}
                  />
                </div>
              </div>
            )}
          </div>
        )}

        {/* Email List */}
        {emails.length > 0 && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-semibold">
                Networking Emails ({emails.length})
              </h2>
            </div>

            <div className="space-y-4">
              {emails.map((email) => (
                <EmailThreadCard
                  key={email.thread_id}
                  email={email}
                  isExpanded={expandedThreads.has(email.thread_id)}
                  onToggle={() => toggleThread(email.thread_id)}
                />
              ))}
            </div>
          </div>
        )}

        {/* Empty state */}
        {gmailStatus.connected &&
          extractionStatus.status !== "running" &&
          emails.length === 0 && (
            <div className="card text-center py-12">
              <Mail className="w-12 h-12 mx-auto mb-4 text-[var(--color-text-muted)]" />
              <h3 className="text-lg font-medium mb-2">No Emails Yet</h3>
              <p className="text-[var(--color-text-secondary)] mb-6">
                Click &quot;Extract Emails&quot; to analyze your Gmail and find networking
                conversations.
              </p>
              <button onClick={startExtraction} className="btn btn-primary">
                <RefreshCw className="w-4 h-4" />
                Extract Emails
              </button>
            </div>
          )}

        {/* Loading state */}
        {isLoading && (
          <div className="card text-center py-12">
            <Loader2 className="w-8 h-8 mx-auto mb-4 animate-spin text-[var(--color-accent)]" />
            <p className="text-[var(--color-text-secondary)]">Loading...</p>
          </div>
        )}
      </div>
    </div>
  );
}

