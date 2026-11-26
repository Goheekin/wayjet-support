"""Knowledge base for RAG. These chunks get embedded into the vector store; they are not training data.

Facts change (fees, limits, UI labels), so they live here, and the fine-tuned model learns to
*look them up* with search_docs instead of memorising them. Training conversations quote these
chunks as search_docs results, so when a fact changes you edit it here and rebuild. The
conversations and the live index then stay in sync.

Each chunk: id, title, content, source (where the fact was checked), updated.
"""

UPDATED = "2026-10-05"

KB = [
    {
        "id": "api-keys-create",
        "title": "Create an API key",
        "content": "API Keys → New key → enter a Key name → Create key. Optional Advanced options: Expires in "
                   "(days; blank = never), Requests / min, Tokens / min, Max concurrent, Allowed models, Allowed "
                   "IPs, Allowed endpoints, Metadata, Tags. Keys start with sk- and are sent as "
                   "'Authorization: Bearer sk-...'. The full secret is shown once, at creation. Members with the "
                   "Viewer role cannot create keys.",
        "source": "wayjet-client en.json apiKeys.*, docs.authentication",
    },
    {
        "id": "api-keys-rotate",
        "title": "Lost, leaked or rotating an API key",
        "content": "A secret cannot be shown again after creation. To replace it: API Keys → open the key → "
                   "Rotate secret, then choose how long the old secret keeps working: 1 hour, 24 hours, 7 days, "
                   "or No grace (immediate). Revoke key disables a key immediately and cannot be undone. Delete "
                   "permanently removes it. For a leaked key, rotate with No grace (or revoke), then check "
                   "Activity and Audit Log for requests you did not make.",
        "source": "wayjet-client en.json apiKeys.rotate*, apiKeys.revokeKey",
    },
    {
        "id": "api-keys-restrictions",
        "title": "Key restrictions and 403 errors",
        "content": "A key can be limited with Allowed IPs, Allowed models and Allowed endpoints (API Keys → key → "
                   "Edit). A request that breaks a restriction gets HTTP 403, for example a request from an IP "
                   "not on the Allowed IPs list. In shared workspaces, the Viewer role is read-only.",
        "source": "wayjet-client en.json apiKeys.allowedIps, docs.errors",
    },
    {
        "id": "errors",
        "title": "API error codes",
        "content": "Errors use the OpenAI format {\"error\": {\"message\", \"type\", \"code\"}}. 400 invalid "
                   "request. 401 missing, invalid or revoked key. 402 (or 400 with code insufficient_balance) "
                   "wallet balance is empty. 403 not allowed by key restrictions or role. 404 unknown model. 429 "
                   "rate limit or budget exceeded. 500 gateway error. The error message says which rule matched.",
        "source": "wayjet-client docs.errors, src/shared/lib/wallet-error.ts",
    },
    {
        "id": "billing-topup",
        "title": "Wallet and adding credits",
        "content": "WayJet uses a prepaid USD wallet, pay-as-you-go. At a $0 balance new requests are declined "
                   "(402 / insufficient_balance). Billing → Add credits: choose $20, $50, $100 or $250, or a "
                   "custom amount from $1 to $10,000, and pay by card (Stripe). A 5% processing fee is added at "
                   "checkout: for $50 of credit you pay $52.50. The balance updates as soon as payment succeeds. "
                   "Balances do not expire. Billing → Transaction ledger lists every row (filter: Top-ups, "
                   "Charges, Refunds, Adjustments) with the running balance, and Export ledger downloads it.",
        "source": "staging /billing/topup (Credit added $50.00, Processing fee $2.50, You pay $52.50), /billing",
    },
    {
        "id": "balance-display",
        "title": "Why the balance shows many decimals",
        "content": "Usage is charged in fractions of a cent, so balances and charges are exact (e.g. $986.09705685). "
                   "Settings → Appearance → Number format switches between Full ($1,234.56789) and Standard "
                   "($1,234.5679). It changes the display only, not what you are charged.",
        "source": "staging /settings Appearance → Number format",
    },
    {
        "id": "billing-auto-topup",
        "title": "Automatic top-up",
        "content": "Billing → Automatic top-up charges a saved card when the balance falls below a threshold you "
                   "set, by an amount you set, with an optional monthly cap (0 = no cap). It switches itself off "
                   "after a failed charge. To fix that, Remove card, Add a card that works, and switch it back on.",
        "source": "wayjet-client en.json billing.autoTopup*, autoTopupSuspended",
    },
    {
        "id": "budgets",
        "title": "Budgets",
        "content": "Budgets set spending limits per period: hourly, daily, weekly or monthly. Mode is either "
                   "'Blocks at limit' (requests are rejected with 429 once the limit is reached) or alerts only. "
                   "Alerts fire at thresholds such as 50%, 80% and 100%. A budget can be scoped to a model or a "
                   "key. Budgets → a budget → Edit to change the limit or mode, or Pause to suspend it. Each "
                   "budget card shows Spent, Remaining and the date it Resets.",
        "source": "wayjet-client en.json budgets.*, staging /budgets",
    },
    {
        "id": "rate-limits",
        "title": "Rate limits",
        "content": "Rate limits are set per key: Requests / min, Tokens / min and Max concurrent (API Keys → key → "
                   "Edit; empty or 0 = unlimited). Going over returns 429. A budget set to block also returns 429.",
        "source": "wayjet-client docs.ratelimits, wayjet-console api-key limits",
    },
    {
        "id": "pricing-units",
        "title": "How usage is priced",
        "content": "Each model has its own price, shown on the Models page. Text models are priced per 1M input "
                   "tokens, output tokens and cached input tokens. Other units: per 1M characters (text to "
                   "speech), per minute of audio (speech to text), per image, per 1M image tokens, and per second "
                   "of video. Video is usually the most expensive call. Video models come in separate resolution "
                   "variants (e.g. -480p, -720p, -1080p), each with its own price, so check the Models page or the "
                   "Estimated cost on the Video page before generating.",
        "source": "wayjet-client en.json models.pricing, staging /models",
    },
    {
        "id": "activity",
        "title": "Activity log and request details",
        "content": "Activity lists every API request through the gateway. Filter by status (Successful, Errors), "
                   "cache (Hits, Miss), key, provider, model and time range (24h, 7d, 30d), and Export the list. "
                   "Open a request to see the endpoint, tokens, input and output cost, Platform fee, Total charged, "
                   "latency and the Failover trail: if a provider fails, the gateway retries on another provider "
                   "and the trail shows each attempt. From there you can rate the answer or Replay in Playground. "
                   "Audit Log is a separate list of every call made on your account (time, method, path, model, "
                   "provider, status, latency).",
        "source": "staging /activity, /audit-logs",
    },
    {
        "id": "usage-pages",
        "title": "Overview, Usage, Stats and Profile",
        "content": "Overview shows wallet balance, 30-day spend, requests, tokens, error rate, budgets and top "
                   "models. Usage shows spend over time, latency (p50/p95), cache hit rate and error rate, with a "
                   "Breakdown by model, by user or by key, and Export CSV. Stats shows activity streaks, peak hour "
                   "and favourite model over 7, 30 or 90 days. Charts use days in UTC.",
        "source": "staging /overview, /usage, /stats, /profile",
    },
    {
        "id": "video-generation",
        "title": "Video generation",
        "content": "Playground → Video. Choose Model, Resolution, Duration and Ratio (16:9, 9:16 or 1:1), and "
                   "optionally Start from an image: a First frame, then a Last frame (PNG, JPEG or WebP). The page "
                   "shows the Estimated cost before you click Generate, and the full cost is held when the job "
                   "starts. Jobs finish in one to six minutes. A job that fails is charged $0.00. Finished clips "
                   "are listed under Your clips with an 'until' date (about 30 days), so download any clip you "
                   "want to keep.",
        "source": "staging /video page copy and clip list (Failed · $0.00; Done · until <date>)",
    },
    {
        "id": "image-generation",
        "title": "Image generation and editing",
        "content": "Playground → Image. Describe the picture, pick Size (1024x1024, 1024x1536, 1536x1024 or auto), "
                   "Count (1x to 4x; each image is billed) and a Model, then Generate. To edit a picture, click "
                   "the paperclip (Attach an image to edit). This only works with a model that supports editing: "
                   "with a generate-only model such as wan2.7-image the page says 'This squad only generates. Pick "
                   "an editing squad to work on a picture.' Switch to an editing model such as "
                   "gpt-image-2.5-flare. 'No image squad available' means no image model is set up for your "
                   "account yet, so ask your workspace admin. Get code shows the same request as code: POST "
                   "/v1/images/generations with model, prompt, n and size. Past sessions are under Show "
                   "conversations.",
        "source": "staging /image page copy, model picker, Get code",
    },
    {
        "id": "audio",
        "title": "Text to speech and speech to text",
        "content": "Playground → Audio has two tabs. Text to speech: choose a Model and Voice, an output Format "
                   "(MP3, OPUS, AAC, FLAC or WAV), type the text and click Generate speech. It is billed per "
                   "character. Speech to text turns an uploaded audio file into text and is billed per minute "
                   "of audio. API: POST /v1/audio/speech and POST /v1/audio/transcriptions (response_format json, "
                   "text, srt, vtt or verbose_json).",
        "source": "staging /audio, /docs#audio",
    },
    {
        "id": "playground-chat",
        "title": "Playground chat and Compare",
        "content": "Playground → Chat sends messages through /v1/me/chat/completions and bills your wallet. Pick a "
                   "model (Browse models), adjust parameters with Show parameters, and see the context used. Chats "
                   "are saved in the conversation list, where you can favourite or delete them. Get code shows the "
                   "request as code. Playground → Compare sends one prompt to several models side by side, with "
                   "tokens, cost, time to first token and latency for each. Pin one as the baseline.",
        "source": "staging /chat, /compare",
    },
    {
        "id": "api-endpoints",
        "title": "API base URL and endpoints",
        "content": "Base URL: the gateway's /v1 address shown in API & Docs. It speaks the OpenAI format, so "
                   "existing SDKs work by changing the base URL and key. Endpoints: POST /v1/chat/completions "
                   "(streaming, tools, structured outputs, vision), POST /v1/embeddings, POST /v1/audio/speech, "
                   "POST /v1/audio/transcriptions, POST /v1/images/generations, GET /v1/models. The gateway adds "
                   "provider and cache_status to chat responses, and an optional provider parameter pins a "
                   "request to one provider. Never put a key in client-side code.",
        "source": "staging /docs, /image Get code",
    },
    {
        "id": "notifications",
        "title": "Budget and low-balance alerts",
        "content": "Settings → Notifications. Budget alert emails: sent when a budget crosses an alert threshold. "
                   "Low-balance emails: sent when the wallet falls below the threshold. Webhook: POSTs the same "
                   "alerts to your own endpoint (Slack, PagerDuty or your own service).",
        "source": "staging /settings Notifications",
    },
    {
        "id": "refund-policy",
        "title": "Refund policy",
        "content": "Unspent paid credit from card top-ups made in the last 180 days can be refunded to the "
                   "card that paid. Request it on Billing → Request refund: more than $10, a service fee of 10% "
                   "(at least $10, at most $200) is kept, a used first top-up bonus is taken off the refund and "
                   "the bonus is removed, and the whole balance is frozen while the request is reviewed "
                   "(usually 10–15 working days; money reaches the card within about 30 working days). Refunded "
                   "in full with no fee: duplicate charges, top-ups never credited, unauthorised charges and "
                   "billing errors (email billing@wayjet.ai). Not refundable: bonus credit and card top-ups "
                   "older than 180 days; crypto top-ups go through billing@wayjet.ai. Closing an account does "
                   "not refund the balance: request any refund before deleting the account, because balance "
                   "left when it is closed is forfeited.",
        "source": "wayjet.ai/en/refund (Refund Policy v3, 26 Nov 2026)",
    },
    {
        "id": "byok",
        "title": "Bring your own keys (BYOK)",
        "content": "Providers → Bring your own keys → Add key lets you use your own upstream provider account. "
                   "Your key is tried first. If it is paused, missing or rate-limited, requests fall back to the "
                   "platform key. BYOK currently applies to chat requests only. Images, audio, embeddings and "
                   "rerank are always billed from your WayJet wallet.",
        "source": "staging /providers page copy",
    },
    {
        "id": "cli-tools",
        "title": "Claude Code, Codex, Cursor and SDK setup",
        "content": "CLI Tools gives copy-paste configs for Claude Code, Codex, aider, Goose, OpenCode, Cursor, "
                   "Cline, Continue, Zed, the OpenAI SDK, Anthropic SDK, Vercel AI SDK, LangChain and plain REST. "
                   "Pick models and an API key (or create one there), then Copy. For Claude Code it generates "
                   "~/.claude/settings.json with ANTHROPIC_BASE_URL (your WayJet endpoint), ANTHROPIC_AUTH_TOKEN "
                   "(your sk- key) and ANTHROPIC_DEFAULT_OPUS_MODEL / _SONNET_ / _HAIKU_.",
        "source": "staging /cli-tools",
    },
    {
        "id": "workspaces",
        "title": "Workspaces and team roles",
        "content": "Workspaces share API keys, budgets and usage. Owners invite by email (Workspace → Invite) and "
                   "can resend or revoke invites, remove members and transfer ownership (Make owner). Roles: "
                   "Owner, Admin (manages the workspace), Member (creates keys, makes requests), Viewer "
                   "(read-only; cannot create keys or use the Playground).",
        "source": "wayjet-client en.json workspace.role*Desc, invite*",
    },
    {
        "id": "data-privacy",
        "title": "Data retention and privacy",
        "content": "Settings → Data & privacy. Zero data retention: prompts and responses are never written to the "
                   "request log, and prior history is purged. Retention window: days to keep the request log. Log "
                   "request bodies: off by default, and stores full prompts/responses for debugging if turned on. "
                   "Usage totals (tokens and cost) are always kept for billing. Each upstream provider's "
                   "data-handling policy is shown on the Providers page.",
        "source": "staging /settings Data & privacy",
    },
    {
        "id": "security-2fa",
        "title": "Two-factor authentication",
        "content": "Settings → Security → Enable two-factor. Scan the QR code with an authenticator app (Google "
                   "Authenticator, 1Password, Authy; or enter the key manually), type the 6-digit code, then "
                   "Verify & turn on. Download codes to save recovery codes: each works once if you lose your "
                   "device, and they are not shown again. Regenerate recovery codes invalidates the old ones.",
        "source": "wayjet-client en.json/zh.json settings.twoFactor*",
    },
    {
        "id": "account-settings",
        "title": "Password, sessions and deleting an account",
        "content": "Settings → Security → Change password. Changing it signs you out of every device. Settings → "
                   "Sessions lists every signed-in device and browser: Revoke one, or Log out other devices. "
                   "Settings → Danger zone → Delete account closes the account at once: the user is signed out on "
                   "every device, API keys stop working, and files are removed after 30 days. The email address, "
                   "account ID and billing records are kept, as the Privacy Policy explains. The user cannot undo "
                   "it. Closing the account does not refund the balance: to get unused paid credit back, request a "
                   "refund first on Billing → Request refund (see Refund policy). Any balance left when the "
                   "account is closed is forfeited. Billing questions: billing@wayjet.ai.",
        "source": "staging /settings Security, Sessions, Danger zone",
    },
]
