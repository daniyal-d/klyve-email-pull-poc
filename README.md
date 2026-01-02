# Klyve Email Pull POC

A proof-of-concept application for extracting and classifying networking emails from Gmail. Built for students to organize their professional networking conversations.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                              │
│                   (Next.js + Clerk)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │  Home Page  │  │  Dashboard  │  │  Sign In/Up │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        Backend                               │
│                   (Python FastAPI)                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ Gmail OAuth │  │ Gmail API   │  │ Classifier  │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
│  ┌─────────────┐  ┌─────────────┐                           │
│  │  Ollama LLM │  │   Storage   │                           │
│  └─────────────┘  └─────────────┘                           │
└─────────────────────────────────────────────────────────────┘
```

## Features

- **Clerk Authentication**: User sign-in/sign-up with social OAuth
- **Gmail OAuth**: Secure Gmail connection with read-only access
- **3-Phase Email Pull**:
  1. Coarse query filtering with `threads.list`
  2. Metadata-only classification with `threads.get(format=metadata)`
  3. Full thread download only for confirmed networking emails
- **3-Tier Classification**:
  1. **Rules**: Hard filters based on headers (bulk, automated, calendar)
  2. **Scoring**: Pattern matching on subject/snippet
  3. **LLM**: Ollama for uncertain cases (optional)
- **Data Extraction**: Firm, dates, meeting status, next steps
- **JSONL.gz Storage**: Compressed file output for easy export

## Prerequisites

- Node.js 18+
- Python 3.11+
- Google Cloud Project with Gmail API enabled
- Clerk account for authentication
- (Optional) Ollama for local LLM classification

## Setup

### 1. Google Cloud Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the Gmail API:
   - Navigate to "APIs & Services" → "Library"
   - Search for "Gmail API" and enable it
4. Create OAuth 2.0 credentials:
   - Navigate to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "OAuth client ID"
   - Select "Web application"
   - Add authorized redirect URI: `http://localhost:8000/auth/gmail/callback`
   - Save your Client ID and Client Secret

### 2. Clerk Setup

1. Go to [Clerk Dashboard](https://dashboard.clerk.com/)
2. Create a new application
3. Enable Google OAuth as a social connection
4. Copy your Publishable Key and Secret Key

### 3. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create .env file
cat > .env << EOF
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
FRONTEND_URL=http://localhost:3000
BACKEND_URL=http://localhost:8000
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2
EOF

# Run the server
uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Create .env.local file
cat > .env.local << EOF
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=your_clerk_publishable_key
CLERK_SECRET_KEY=your_clerk_secret_key
NEXT_PUBLIC_API_URL=http://localhost:8000
EOF

# Run the development server
npm run dev
```

### 5. (Optional) Ollama Setup

For local LLM classification:

```bash
# Install Ollama (macOS)
brew install ollama

# Start Ollama
ollama serve

# Pull a model
ollama pull llama3.2
```

## Usage

1. Open http://localhost:3000 in your browser
2. Sign in with Clerk (use Google OAuth recommended)
3. Click "Connect Gmail" to authorize Gmail access
4. Click "Extract Emails" to start the classification process
5. View your networking emails in the dashboard
6. Download the JSONL.gz file for offline access

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/auth/gmail/login` | Start Gmail OAuth flow |
| GET | `/auth/gmail/callback` | OAuth callback handler |
| GET | `/auth/gmail/status` | Check Gmail connection |
| POST | `/auth/gmail/disconnect` | Disconnect Gmail |
| POST | `/emails/extract` | Start email extraction |
| GET | `/emails/status` | Get extraction progress |
| GET | `/emails/results` | Get classified emails |
| GET | `/emails/download` | Download JSONL.gz file |

## File Structure

```
klyve-email-pull-poc/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app
│   │   ├── config.py            # Settings
│   │   ├── routers/
│   │   │   ├── auth.py          # Gmail OAuth
│   │   │   └── emails.py        # Email extraction
│   │   ├── services/
│   │   │   ├── gmail.py         # Gmail API client
│   │   │   ├── classifier.py    # Classification pipeline
│   │   │   └── llm.py           # Ollama integration
│   │   ├── models/
│   │   │   └── schemas.py       # Pydantic models
│   │   └── utils/
│   │       └── storage.py       # JSONL writer
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── layout.tsx           # Root layout with Clerk
│   │   ├── page.tsx             # Home page
│   │   ├── dashboard/
│   │   │   └── page.tsx         # Main dashboard
│   │   ├── sign-in/
│   │   └── sign-up/
│   ├── middleware.ts            # Clerk middleware
│   └── package.json
└── README.md
```

## Classification Logic

### Tier 1: Hard Filters (Free)
Emails are immediately rejected if:
- `Precedence: bulk` header
- `Auto-Submitted` header present
- `List-Unsubscribe` header present
- Sender matches patterns: `noreply`, `newsletter`, etc.

### Tier 2: Pattern Scoring (Free)
Positive patterns (+score):
- "coffee chat", "quick call", "informational interview"
- "connect", "intro", "following up"
- "alumni", "mentor", "referral"
- 1:1 email, .edu domain

Negative patterns (-score):
- "unsubscribe", "order confirmation"
- "password reset", "payment"
- Multiple recipients

### Tier 3: LLM (Optional)
For uncertain scores (typically -2 to +4), the full thread is sent to Ollama for context-aware classification.

## Output Format

Emails are stored in `data/{email}_networking.jsonl.gz`:

```json
{
  "thread_id": "abc123",
  "subject": "Coffee chat request",
  "counterparty": {"email": "recruiter@company.com", "name": "Jane Doe"},
  "firm": "Company Inc",
  "dates": {"first_contact": "2026-01-01T10:00:00", "last_response": "2026-01-02T15:00:00"},
  "meeting_happened": true,
  "status": "meeting_completed",
  "next_steps": "Follow up in 2 weeks",
  "messages": [...],
  "classification": {"is_networking": true, "confidence": 0.92, "tier": "scoring"}
}
```

## Security Notes

- Gmail OAuth uses read-only scope (`gmail.readonly`)
- Credentials are stored in memory only (not persisted)
- Email data is stored locally in compressed files
- For production, use Redis/database for session storage

## License

MIT

