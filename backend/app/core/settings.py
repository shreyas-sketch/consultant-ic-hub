"""All settings in one place. Every value comes from an environment variable.

QA_MODE=true runs the whole app on sample data, in memory, with every outside
service faked. No keys, no database, no internet.

`validate()` runs at startup (web and worker) and refuses to boot a production
process with unsafe values, e.g. the default SECRET_KEY.
"""
import json
import os


def _b(name, default="false"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def _i(name, default):
    return int(os.getenv(name, str(default)).strip())


def _list(name):
    return [p.strip() for p in os.getenv(name, "").split(",") if p.strip()]


QA_MODE = _b("QA_MODE")
# QA mode normally uses an in-memory database. QA_DB=mongo uses MONGO_URL instead
# (fake vendors, real database) for the staging load test. Use a throwaway database.
QA_DB = os.getenv("QA_DB", "memory").strip().lower()
ENVIRONMENT = os.getenv("ENVIRONMENT", os.getenv("RAILWAY_ENVIRONMENT_NAME", "qa" if QA_MODE else "production")).strip().lower()

# The ONE place the product name lives on the server (frontend: src/brand.js).
BRAND_NAME = os.getenv("BRAND_NAME", "Consultant's Office")


def _default_app_url():
    # Railway gives every service a public domain; use it when APP_URL isn't set.
    dom = os.getenv("RAILWAY_PUBLIC_DOMAIN")
    return f"https://{dom}" if dom else "http://localhost:8765"


APP_URL = os.getenv("APP_URL", _default_app_url()).rstrip("/")
# Client pages live on <slug>.<CLIENT_DOMAIN>; empty = /c/<slug> on APP_URL.
CLIENT_DOMAIN = os.getenv("CLIENT_DOMAIN", "")

# ---- Database ----
# Railway's MongoDB service exposes MONGO_URL; DATABASE_URL is accepted too.
MONGO_URL = os.getenv("MONGO_URL") or os.getenv("DATABASE_URL") or "mongodb://localhost:27017"
DB_NAME = os.getenv("DB_NAME", "practice_os")
MONGO_MAX_POOL = _i("MONGO_MAX_POOL", 100)          # per process; size for (replicas × uvicorn workers)
MONGO_MIN_POOL = _i("MONGO_MIN_POOL", 2)
MONGO_TIMEOUT_MS = _i("MONGO_TIMEOUT_MS", 5000)    # server selection / connect
MONGO_SOCKET_TIMEOUT_MS = _i("MONGO_SOCKET_TIMEOUT_MS", 30000)
# Read-heavy screens (reports) may read from secondaries on a replica set.
MONGO_READ_PREFERENCE = os.getenv("MONGO_READ_PREFERENCE", "primary")
# Index builds and migrations run once per deploy (Railway pre-deploy command).
# Web/worker still check indexes at boot unless this is false.
ENSURE_INDEXES_ON_START = _b("ENSURE_INDEXES_ON_START", "true")

# ---- Retention (TTL indexes; days) ----
RETAIN_JOB_RUNS_DAYS = _i("RETAIN_JOB_RUNS_DAYS", 30)
RETAIN_VENDOR_LOG_DAYS = _i("RETAIN_VENDOR_LOG_DAYS", 30)
RETAIN_EVENTS_DAYS = _i("RETAIN_EVENTS_DAYS", 90)   # processed outbox events only

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
TOKEN_KEY = os.getenv("TOKEN_KEY", "")  # Fernet key for connected-account tokens

ADMIN_PHONES = _list("ADMIN_PHONES")
STAFF_EMAIL = os.getenv("STAFF_EMAIL", "")
STAFF_PASSWORD = os.getenv("STAFF_PASSWORD", "")

# Run the job scheduler inside this process. The worker sets this true;
# web processes in production set it false.
RUN_JOBS = _b("RUN_JOBS", "true")
# Per-workspace jobs (budgets, retainers, client tasks) run this many workspaces at once,
# and scheduled agents (daily brief, follow-up, collections) this many; agents call the AI.
JOB_WS_CONCURRENCY = _i("JOB_WS_CONCURRENCY", 8)
JOB_AGENT_CONCURRENCY = _i("JOB_AGENT_CONCURRENCY", 4)
NOTETAKER_CONCURRENCY = _i("NOTETAKER_CONCURRENCY", 16)     # call write-ups at once (many calls end together at an event)
# Events (and the employees they start) handled at once, each for a different practice; one practice's stay in order.
DISPATCH_CONCURRENCY = _i("DISPATCH_CONCURRENCY", 32)
# Research runs (target list, content week) a worker does at once; each waits mostly on treg.to and Claude, so this
# is sized for 50 to 100 practices researching together (the HVC event), within LLM_MAX_CONCURRENCY and TREG_MAX_CONCURRENCY.
# scripts/load_research.py, 100 practices, 15% of outside calls refused: 24/32/16 (research/Claude/events) gave target
# lists in 5.0 min (median) and an enquiry waiting 2.2 min; 40/64/32 gave 4.1 and 1.1. Claude's limits for our key
# (13,000 requests and 2M output tokens a minute) are far above 64 at once per process.
# The Gandhinagar event (Dec 2026): 60 participants press "Create" in the same minute. At 40, a third of them queued behind
# the rest (a Profile Pack's slowest wait went past four minutes in scripts' event burst); 72 starts every one at once.
RESEARCH_CONCURRENCY = _i("RESEARCH_CONCURRENCY", 72)
# Participants' Brain documents have their own queue beside that one: a hall uploads two each in the same few minutes, and they
# neither wait behind documents being written nor hold those up.
BRAIN_CONCURRENCY = _i("BRAIN_CONCURRENCY", 40)

# A finished event document's PDF is made right away by the worker, so 60 people pressing Download at the end of a
# session get the kept copy instead of queueing for PDF_WORKERS renders on the web process. Off in QA unless asked.
EVENT_PDF_PRERENDER = _b("EVENT_PDF_PRERENDER", "false" if QA_MODE else "true")

# ---- Logging ----
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_JSON = _b("LOG_JSON", "false" if QA_MODE else "true")

# ---- AI ----
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MODEL_SMALL = os.getenv("MODEL_SMALL", "claude-haiku-5-5")
MODEL_LARGE = os.getenv("MODEL_LARGE", "claude-sonnet-5-5")
# A Profile Pack writes three documents in parallel plus a picture: 60 of them need well over 64 calls at once.
LLM_MAX_CONCURRENCY = _i("LLM_MAX_CONCURRENCY", 128)
LLM_WAIT_SECONDS = float(os.getenv("LLM_WAIT_SECONDS", "15"))
# Background work (jobs, research runs) queues for a free slot this long instead: nobody is waiting on a screen.
LLM_BACKGROUND_WAIT_SECONDS = float(os.getenv("LLM_BACKGROUND_WAIT_SECONDS", "600"))
# A rate limit, overload or dropped connection is tried again: this many times in background work, once for a person
# waiting on a screen. The pause doubles from LLM_RETRY_BASE_SECONDS (or is what the API asks for), at most 30 s.
LLM_RETRIES = _i("LLM_RETRIES", 4)
LLM_RETRY_BASE_SECONDS = float(os.getenv("LLM_RETRY_BASE_SECONDS", "2"))
# Price per million tokens in paise (input, output). Editable in Admin > Settings.
# Haiku 5.5 $0.10 / $0.50 and Sonnet 5.5 $2 / $10 per million tokens (Anthropic price list, Nov 2026).
PRICE_SMALL = (_i("PRICE_SMALL_IN", 850), _i("PRICE_SMALL_OUT", 4250))
PRICE_LARGE = (_i("PRICE_LARGE_IN", 17000), _i("PRICE_LARGE_OUT", 85000))
USD_TO_INR_NOTE = "Prices above assume about ₹85 per US$. Check the current price list before launch."

# Vendor modes: live | fake | off. QA_MODE forces fake.
VENDORS = [
    "ai", "whatsapp", "sms", "email", "gmail", "outlook", "gcal", "outlook_cal",
    "meet", "zoom", "meetbot", "enrich", "storage", "dns", "linkedin", "treg", "instagram", "unipile",
]


def vendor_mode(name: str) -> str:
    if QA_MODE:
        return "fake"
    return os.getenv(f"VENDOR_{name.upper()}", "fake").strip().lower()


# Book-list emails through treg's verified-email tools (integrations/apollo.py): only a verified email is used, and each
# new target list tops the Book list up to BOOK_LEADS_PER_RUN people. false: the older routed email finder.
LEADS_VERIFIED_EMAILS = _b("LEADS_VERIFIED_EMAILS", "true")
BOOK_LEADS_PER_RUN = _i("BOOK_LEADS_PER_RUN", 8)

# treg.to: pay-per-call business data, social search and image models (see integrations/treg.py).
TREG_TOKEN = os.getenv("TREG_TOKEN", "")
TREG_ORG_ID = os.getenv("TREG_ORG_ID", "")          # only for reading treg's ledger and setting its caps
TREG_MARKUP_PCT = float(os.getenv("TREG_MARKUP_PCT", "0"))   # what we add on top of treg's cost when billing a practice
# Lookups one process makes at once (50 practices researching together stay a steady stream, not a flood), and how
# often a rate-limited or unreachable lookup is tried again (pause doubling from TREG_RETRY_BASE_SECONDS).
TREG_MAX_CONCURRENCY = _i("TREG_MAX_CONCURRENCY", 40)
TREG_RETRIES = _i("TREG_RETRIES", 3)
TREG_RETRY_BASE_SECONDS = float(os.getenv("TREG_RETRY_BASE_SECONDS", "2"))
USD_TO_INR = float(os.getenv("USD_TO_INR", "85"))

# Unipile: the consultant's own WhatsApp number (see integrations/unipile.py).
UNIPILE_DSN = os.getenv("UNIPILE_DSN", "").strip()          # e.g. api8.unipile.com:13851
UNIPILE_API_KEY = os.getenv("UNIPILE_API_KEY", "").strip()

# Accounts that can be connected through Composio instead of our own OAuth apps.
COMPOSIO_VENDORS = ("linkedin", "gmail", "outlook", "gcal", "outlook_cal", "instagram")

# Provider keys (only read in live mode)
AISENSY_API_KEY = os.getenv("AISENSY_API_KEY", "")


def aisensy_campaign(template: str) -> str:
    """AiSensy API campaign name for one of the app's WhatsApp messages.

    Defaults to the app's own name (otp_login, payment_reminder, ...). Override any
    of them with AISENSY_CAMPAIGN_<NAME>, e.g. AISENSY_CAMPAIGN_OTP_LOGIN=hub_login_code_.
    """
    return (os.getenv(f"AISENSY_CAMPAIGN_{template.upper()}") or "").strip() or template
MSG91_AUTH_KEY = os.getenv("MSG91_AUTH_KEY", "")
MSG91_TEMPLATE_ID = os.getenv("MSG91_TEMPLATE_ID", "")
EMAIL_API_URL = os.getenv("EMAIL_API_URL", "")       # transactional email provider HTTP endpoint
EMAIL_API_KEY = os.getenv("EMAIL_API_KEY", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "notifications@example.com")
INBOUND_DOMAIN = os.getenv("INBOUND_DOMAIN", "reply.example.com")
# EMAIL_PROVIDER=resend: RESEND_API_KEY sends and reads replies; RESEND_WEBHOOK_SECRET (whsec_...) proves a reply came from Resend.
# Anything else: a Postmark-style API at EMAIL_API_URL.
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "").strip().lower()
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET", "").strip()
# Resend allows 10 requests a second for the whole team (every key, every process). Each process paces itself to this many,
# so the web's two workers and the worker together stay under it: 3 x 3 = 9.
RESEND_RPS = float(os.getenv("RESEND_RPS", "3") or 3)
# Book notes normally go only from the consultant's own inbox. true: a practice with no inbox connected sends them through Resend,
# from EMAIL_FROM. It applies to every practice, and cold notes count against our own domain's reputation.
BOOK_NOTES_VIA_RESEND = _b("BOOK_NOTES_VIA_RESEND", "false")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
MS_CLIENT_ID = os.getenv("MS_CLIENT_ID", "")
MS_CLIENT_SECRET = os.getenv("MS_CLIENT_SECRET", "")
ZOOM_CLIENT_ID = os.getenv("ZOOM_CLIENT_ID", "")
ZOOM_CLIENT_SECRET = os.getenv("ZOOM_CLIENT_SECRET", "")
# The notetaker can join Zoom calls only with production Zoom SDK credentials on Recall and an on-behalf-of token
# (Zoom, since Feb 2026). Off until both are in place (docs/EVENT_READINESS.md, round 2).
ZOOM_BOT_READY = os.getenv("ZOOM_BOT_READY", "").lower() in ("1", "true", "yes")
LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
# Pin LinkedIn's API version (YYYYMM). Empty: a recent month, stepping back if LinkedIn says it isn't active.
LINKEDIN_VERSION = os.getenv("LINKEDIN_VERSION", "").strip()
# Composio (VENDOR_LINKEDIN=composio): Composio holds the LinkedIn sign-in. The auth config is optional
# (empty = Composio's managed LinkedIn app; set ac_... to use your own LinkedIn app inside Composio).
COMPOSIO_API_KEY = os.getenv("COMPOSIO_API_KEY", "").strip()
COMPOSIO_LINKEDIN_AUTH_CONFIG = os.getenv("COMPOSIO_LINKEDIN_AUTH_CONFIG", "").strip()
# Our own Composio auth configs per toolkit, as JSON ({"gmail": "ac_...", "instagram": "ac_..."}); empty uses Composio's apps.
try:
    COMPOSIO_AUTH_CONFIGS = json.loads(os.getenv("COMPOSIO_AUTH_CONFIGS", "") or "{}")
except ValueError:
    COMPOSIO_AUTH_CONFIGS = {}
MEETBOT_API_URL = os.getenv("MEETBOT_API_URL", "")
MEETBOT_API_KEY = os.getenv("MEETBOT_API_KEY", "")
# The notetaker joins without being admitted when it is signed in to Google (Recall's "Google Login Group", accounts in a
# dedicated Google Workspace) and that account's Google Group email is a guest on the call's calendar event.
# Both empty: the notetaker joins as a guest and the host clicks Admit.
MEETBOT_GOOGLE_LOGIN_GROUP_ID = os.getenv("MEETBOT_GOOGLE_LOGIN_GROUP_ID", "")
NOTETAKER_GUEST_EMAIL = os.getenv("NOTETAKER_GUEST_EMAIL", "")

# ---- File storage ----
# S3-compatible bucket: Railway Storage Buckets, Cloudflare R2, AWS S3, MinIO.
# Railway buckets expose BUCKET / ENDPOINT / ACCESS_KEY_ID / SECRET_ACCESS_KEY / REGION;
# reference them from these names in the service variables.
S3_BUCKET = os.getenv("S3_BUCKET", "")
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")
S3_REGION = os.getenv("S3_REGION", os.getenv("AWS_REGION", ""))
S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", os.getenv("AWS_ACCESS_KEY_ID", ""))
S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", os.getenv("AWS_SECRET_ACCESS_KEY", ""))
S3_ADDRESSING_STYLE = os.getenv("S3_ADDRESSING_STYLE", "virtual")   # "path" for MinIO
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/tmp/practice-os-uploads")
SENTRY_DSN = os.getenv("SENTRY_DSN", "")

# Shared secret for inbound webhooks (/api/hooks/*). Give providers the URL with
# ?secret=<HOOK_SECRET>, or send it in an X-Hook-Secret header. Required in production
# whenever WhatsApp, email or the notetaker is live.
HOOK_SECRET = os.getenv("HOOK_SECRET", "")

# Header our edge proxy puts the client IP in (Railway: X-Real-IP). Empty = no proxy: use the connection address.
PROXY_IP_HEADER = os.getenv("PROXY_IP_HEADER", "x-real-ip").strip().lower()
# Lead form backstop that doesn't depend on the IP (which a proxy may let callers forge): submits per form per hour.
FORM_SUBMITS_PER_FORM_PER_HOUR = _i("FORM_SUBMITS_PER_FORM_PER_HOUR", 200)
# A client gets at most one manual payment reminder per invoice in this many hours (Remind / Remind all).
MANUAL_REMIND_COOLDOWN_HOURS = _i("MANUAL_REMIND_COOLDOWN_HOURS", 12)
# During the event: every new self sign-up is an event participant (Event work + My office, office locked until a host opens it)
EVENT_OPEN_SIGNUP = _b("EVENT_OPEN_SIGNUP", "false")
# A hall of participants shares one Wi-Fi, so one IP: while the event is on, a network and the sign-up page may ask for far more
# codes. The cap on each number (below) stays as it is.
OTP_PER_IP_PER_HOUR = _i("OTP_PER_IP_PER_HOUR", 1000 if QA_MODE else 400 if EVENT_OPEN_SIGNUP else 30)
# Codes to one number (or email) in an hour, from any network, and lead-form codes one practice can send in an hour.
OTP_PER_PHONE_PER_HOUR = _i("OTP_PER_PHONE_PER_HOUR", 10 if not QA_MODE else 1000)
FORM_CODES_PER_HOUR = _i("FORM_CODES_PER_HOUR", 100 if not QA_MODE else 10000)
# Self sign-up at /signup: anyone with a mobile number can create a practice (same WhatsApp code as login).
# SIGNUP_OPEN=false goes back to invitation only. SIGNUP_CODES_PER_HOUR caps codes sent to new numbers across
# the whole product in an hour, so a script can't run up the WhatsApp bill.
SIGNUP_OPEN = _b("SIGNUP_OPEN", "true")
SIGNUP_CODES_PER_HOUR = _i("SIGNUP_CODES_PER_HOUR", 10000 if QA_MODE else 400 if EVENT_OPEN_SIGNUP else 100)
# Akshat AI on the sales page (no login): questions per visitor IP per hour, and across the site per day,
# so the open chat can't run up the AI bill.
AKSHAT_PER_IP_PER_HOUR = _i("AKSHAT_PER_IP_PER_HOUR", 15 if not QA_MODE else 1000)
AKSHAT_PER_DAY = _i("AKSHAT_PER_DAY", 2000 if not QA_MODE else 100000)

# Tests only: Client ID Metadata Documents served without the network (QA mode, *.test hosts).
QA_CIMD = {}

_DEFAULT_SECRET = "dev-secret-change-me"


class ConfigError(RuntimeError):
    pass


def problems() -> list:
    """Unsafe or inconsistent values for a non-QA process. Empty list = fine."""
    if QA_MODE:
        return []
    out = []
    if SECRET_KEY == _DEFAULT_SECRET or len(SECRET_KEY) < 32:
        out.append("SECRET_KEY must be set to a random string of at least 32 characters.")
    if not TOKEN_KEY:
        out.append("TOKEN_KEY must be set (Fernet key for connected-account tokens).")
    if not APP_URL.startswith("https://"):
        out.append("APP_URL must be the public https:// URL of the app.")
    if MONGO_URL.startswith("mongodb://localhost"):
        out.append("MONGO_URL points at localhost; set it to your MongoDB service (e.g. ${{MongoDB.MONGO_URL}} on Railway).")
    if vendor_mode("storage") == "live" and not S3_BUCKET:
        out.append("VENDOR_STORAGE=live needs S3_BUCKET (and S3_ENDPOINT_URL for non-AWS buckets).")
    if vendor_mode("ai") == "live" and not ANTHROPIC_API_KEY:
        out.append("VENDOR_AI=live needs ANTHROPIC_API_KEY.")
    if vendor_mode("email") == "live" and EMAIL_PROVIDER == "resend" and (not RESEND_API_KEY or EMAIL_FROM.endswith("@example.com")):
        out.append("EMAIL_PROVIDER=resend needs RESEND_API_KEY, and EMAIL_FROM on a domain verified in Resend.")
    if not HOOK_SECRET and any(vendor_mode(v) == "live" for v in ("whatsapp", "email", "gmail", "outlook", "meetbot")):
        out.append("HOOK_SECRET must be set when WhatsApp, email or the notetaker is live (it protects /api/hooks/*).")
    for v in VENDORS:
        allowed = ("live", "fake", "off", "composio") if v in COMPOSIO_VENDORS else ("live", "fake", "off")
        if vendor_mode(v) not in allowed:
            out.append(f"VENDOR_{v.upper()} must be {', '.join(allowed[:-1])} or {allowed[-1]}.")
    for v in COMPOSIO_VENDORS:
        if vendor_mode(v) == "composio" and not COMPOSIO_API_KEY:
            out.append(f"VENDOR_{v.upper()}=composio needs COMPOSIO_API_KEY (Composio dashboard → Settings → API keys).")
    return out


def warnings() -> list:
    """Settings that boot but quietly lose data or messages in production. Logged loudly at every start
    (not refused: a running deployment must not stop booting because of them)."""
    if QA_MODE:
        return []
    out = []
    if vendor_mode("storage") != "live":
        out.append("VENDOR_STORAGE isn't live: uploads and signed contracts go to this container's own disk. The worker can't "
                   "read them and a redeploy may erase them. Set VENDOR_STORAGE=live and the S3_* bucket values.")
    if vendor_mode("email") == "live" and EMAIL_PROVIDER == "resend" and not RESEND_WEBHOOK_SECRET:
        out.append("RESEND_WEBHOOK_SECRET isn't set: emails go out, but clients' email replies won't reach the app.")
    for v, what in (("whatsapp", "WhatsApp messages and login codes"), ("email", "emails"), ("ai", "AI answers")):
        if vendor_mode(v) == "fake":
            out.append(f"VENDOR_{v.upper()} is fake: {what} are pretended, nothing real happens. Set it to live (or off).")
    return out


def validate():
    errs = problems()
    if errs and not _b("ALLOW_UNSAFE_CONFIG"):
        raise ConfigError("Refusing to start with unsafe settings:\n  - " + "\n  - ".join(errs)
                          + "\n(Set ALLOW_UNSAFE_CONFIG=true only for a throwaway staging box.)")
    return errs
