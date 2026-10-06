# WayJet support bot: approach and sample dataset

## Help assistant (guidance only, no AI model)

A support chat where users tap a topic chip or type a question and get a step-by-step guide.
Every reply is a fixed guide written in `bot/answers.py`: nothing is generated, no API is called,
and it can't see anyone's account, so it costs nothing to run. To understand differently worded
questions ("ok how much i have"), it uses a small multilingual model that runs on this machine
(`bot/semantic.py`, downloaded once into `.models/`, ~220 MB). If that model can't load, it falls
back to keyword matching.

The chat stays in the browser across reloads until the user clicks **Clear chat**. Clearing only
empties the screen: the server log keeps the record and notes `chat_cleared`.

### Quick start on a new machine

Needs Python 3.11 and the GitHub CLI (`gh`). On a Mac: `brew install python@3.11 gh`, then `gh auth login`.

| Step | macOS / Linux | Windows (PowerShell) |
|---|---|---|
| 1. Get the code | `gh repo clone Goheekin/wayjet-support && cd wayjet-support` | `gh repo clone Goheekin/wayjet-support; cd wayjet-support` |
| 2. Python environment | `python3.11 -m venv .venv && source .venv/bin/activate` | `py -3.11 -m venv .venv; .venv\Scripts\activate` |
| 3. Packages for the bot | `pip install fastapi uvicorn fastembed python-dotenv lingua-language-detector` | same |
| 4. Optional: trained classifier | `pip install torch setfit`, then `gh release download classifier-v1 -p intent-classifier.zip -D models && unzip models/intent-classifier.zip -d models` | `pip install torch setfit` (or the CUDA build, see the notebooks), then `gh release download classifier-v1 -p intent-classifier.zip -D models; Expand-Archive models\intent-classifier.zip -DestinationPath models` |
| 5. Settings | `cp .env.example .env` (set `ROUTING`) | `copy .env.example .env` |
| 6. Run | `python -m uvicorn bot.server:app --port 8765` | same |

Then open http://localhost:8765. The first start downloads the matcher's meaning model (~240 MB)
into `.models/`. Everything in `requirements.txt` (tests, linters, notebooks) is only needed for
development: `pip install -r requirements.txt`.

| File | What it holds |
|---|---|
| `bot/answers.py` | Every reply the assistant can give (en + zh). Edit here when a fact changes. |
| `dataset/intents.py` | Topic chips, example phrasings and keywords used to match typed questions |
| `bot/matcher.py` | Matches typed text to a topic: meaning similarity, keywords with typo tolerance, and error codes (402, 429…) |
| `bot/semantic.py` | Loads the local meaning model |
| `bot/language.py` | Which language a question is in (the bot answers English and Chinese only) |
| `bot/account.py` | The signed-in user's name and balance, read from wayjet-api with their token |
| `bot/sentiment.py` | Spots a question asked in frustration (comments themselves are matched like topics) |
| `tests/paraphrases.py` | New wordings of each topic, used to test understanding. Don't copy them into `intents.py`. |
| `bot/server.py` | FastAPI server: `/api/start`, `/api/chat`, `/api/feedback` |
| `bot/static/` | The chat page |
| `logs/conversations.jsonl` | Every message and 👍/👎, one JSON object per line. API keys, emails and card numbers are masked. |
| `tests/test_matcher.py` | Routing accuracy on held-out phrases. Run `python tests/test_matcher.py` for the full report. |

### Choosing how questions are routed (`ROUTING` in `.env`)

| Value | Typed questions are routed by | Needs |
|---|---|---|
| `matcher` (default) | `bot/matcher.py`: meaning model, keywords, error codes | Nothing extra |
| `classifier` | The trained classifier in `models/intent-classifier/` (`bot/classifier.py`) | PyTorch + SetFit and the trained model (see `notebooks/use_classifier.ipynb`) |
| `both` | The matcher, with the classifier's probabilities added to its scores (weight `CLASSIFIER_WEIGHT` in `bot/matcher.py`) | Same as `classifier` |

To compare them without restarting, set `ROUTING_SWITCH=on` in `.env`: a **Matcher / Classifier /
Both** switch appears under **Clear chat**, each typed question is routed the way it says, and each reply
shows which one answered and its score. The classifier loads the first time it's picked (a few
seconds). Keep `ROUTING_SWITCH=off` for real users.

Copy `.env.example` to `.env`, set `ROUTING`, and restart the server; it prints which routing it
uses. If the classifier can't load, it says why and falls back to `matcher`. Chip taps and error
codes (402, 429…) work the same in every mode. Each logged message records its `routing`, so modes
can be compared on real chats. Keep `matcher` for real users until the classifier tests better.

### Weekly improvement routine (review → label → retrain)

| Step | Command | What it does |
|---|---|---|
| 1. Review | `python -m tools.review_log` (`--since 30` for 30 days) | Lists typed questions worth labelling: 👎 from the user, bot unsure (suggestions), no guide found, or a low score. Skips questions already known and groups repeats |
| 2. Label | `python -m uvicorn tools.label_server:app --port 8766`, then open http://localhost:8766 | Pick the right topic for each question and Save. Questions with a 👎 start blank so the rejected guess isn't saved by accident |
| 3. Retrain | `python -m tools.retrain` (`--zip` to refresh the shareable zip) | Rebuilds the dataset, trains a new classifier (~2 min on the GPU), and replaces the current one **only if it scores better**. The old one is kept in `models/intent-classifier.prev/` |
| 4. Restart | Restart the bot's server | The matcher and classifier pick up the new labels |

Labels are saved to `dataset/labelled_phrases.jsonl` (merged into `dataset/intents.py` automatically,
so the matcher learns from them too) and questions needing a new guide to
`dataset/new_topic_requests.jsonl`. Commit both: they are training data. The review page runs only
on this computer and isn't part of the customer-facing bot.

### Training notebook

`notebooks/train_classifier.ipynb` trains a SetFit topic classifier on
`dataset/out/router_train.jsonl` using the GPU (about 2 minutes), compares it with the current
matcher, shows its mistakes and a confusion chart, and saves it to `models/intent-classifier/`.
Open it in VS Code and pick the **wayjet_support (.venv)** kernel.

The trained model is too big for Git (449 MB), so it's published as `intent-classifier.zip` (about
415 MB) on the GitHub repository's **Releases** page (release `classifier-v1`, and a new release for
each retrained model). To get it on a new machine, download the zip and unzip it into `models/`:
`Expand-Archive intent-classifier.zip -DestinationPath models` (or
`gh release download classifier-v1 -p intent-classifier.zip`).
`notebooks/use_classifier.ipynb` explains how to unzip it, then loads it and classifies questions
on the CPU, with no GPU or internet needed. `notebooks/MODELS.md` lists the other base models
worth trying.

First run (2026-10-06): with about 8 examples per topic the classifier is **not yet better** than
the matcher (held-out: 55% vs 87% straight to the right guide; reworded: 78% vs 95%). Blending the
two didn't help either, so the bot doesn't use it yet. Retrain once real questions from
`logs/conversations.jsonl` have been labelled and added to `dataset/intents.py`.

### Comments: praise and complaints

Not every message is a question. The bot answers comments as comments:

| Message | Reply |
|---|---|
| Praise: "thanks, that helped", "great bot!", "谢谢" | "Thanks, that's great to hear! Anything else?" + the topic chips |
| A complaint: "this is useless", "worst support ever", "太差了" | An apology, the closest topics, and Talk to a person |
| A question asked in frustration: "charged twice?? this is ridiculous" | The guide, with "Sorry about the trouble. Here's how to sort it out:" above it |

Praise and complaints are recognised like topics, from the examples in `COMMENTS` in
`dataset/intents.py`; a comment has to beat the best real topic by `COMMENT_LEAD` (0.3), so
"thanks, how do I add credits?" still gets the add-credits guide and a one-word question like
"残高" is never taken for praise. Frustrated questions are spotted by the words in `NEGATIVE_WORDS`
(`bot/sentiment.py`). The check runs before routing, so every `ROUTING` mode answers comments the
same way. Each typed message logs its `sentiment` (`positive`, `negative` or `null`), and
`python -m tools.review_log` counts them and lists the latest complaints, which are worth reading
even when the bot answered them. To teach it a new wording, add it to `COMMENTS` or `NEGATIVE_WORDS`.

### Signed-in replies: name and balance

With `WAYJET_API_URL` set in `.env`, a request that carries the user's own sign-in token
(`Authorization: Bearer <access token>`) gets:

- a greeting by name ("Hi Denis!"), from wayjet-api `GET /v1/me`;
- on balance questions, their real balance ("You have **$12.34** available.") above the guide, from
  `GET /v1/me/wallet`, the same number the dashboard shows.

Without a token, balance questions say "Sign in to see your balance here" with a **Sign in** button
(to `WAYJET_LOGIN_URL`); an expired token (they last about 15 minutes) says so; if wayjet-api can't be
reached the bot says it can't read the balance, and never shows a guessed number. The token is only
passed on to wayjet-api: it's never stored or logged, and neither are the name or balance (the log
records only `account: ok | signed_out | expired | error`).

**Testing locally:** run wayjet-api (port 55221) and wayjet-client (`pnpm dev`, port 55033), sign in to
wayjet-client, then copy `auth_token` from the browser (DevTools → Application → Local Storage →
`http://localhost:55033`). With `ACCOUNT_TOKEN_BOX=on`, the chat page has a box to paste it into.
Keep `ACCOUNT_TOKEN_BOX=off` for real users: in wayjet-client the token is sent for you.

### Using the bot from wayjet-client (API)

wayjet-client's chat panel calls the bot's API, best through its own Next.js route so the bot's
address stays private and no CORS is needed. Send the signed-in user's token as
`Authorization: Bearer …` on each call (none for a signed-out visitor).

| Call | Body | Reply |
|---|---|---|
| `POST /api/start` | `{"session_id", "lang": "en" \| "zh", "cleared"?}` | `{"text", "chips", "account": {"state", "name"}}` |
| `POST /api/chat` | `{"session_id", "lang", "text"}`, or `"intent"` when a chip was tapped | `{"turn_id", "lang", "kind", "text", "chips", "intent"?, "feedback"?, "sign_in"?: {"url", "label"}, "account"?: {"state"}}` |
| `POST /api/feedback` | `{"session_id", "turn_id", "intent", "helpful", "lang"}` | `{"text", "chips"}` |

`kind` is `answer`, `suggest`, `clarify`, `fallback`, `topics` (with `groups`), `unsupported` or
`comment` (with `sentiment`: `positive` or `negative`; an answer to a frustrated question also
carries `sentiment: negative`). `text`
uses `**bold**`, `` `code` ``, "- " and "1. " lists, and blank lines between paragraphs (see
`bot/static/app.js` for a renderer). Each chip is `{"id", "label"}`: send its `id` back as `intent`.

### Languages: English and Chinese only

Guides are written in English and Chinese. `bot/language.py` checks each typed question first:

| Message | What the bot does |
|---|---|
| Only another alphabet, no English, Chinese, technical words or numbers (잔액이 얼마예요, ยอดเงิน…, 残高はいくら) | Replies "English and 中文 only" (in both languages) with the topic chips |
| Mixed, or mostly another language (`top up tak masuk`, `API keyが動かない`, `berapa baki saya`) | Routed as usual. A clear guide is shown, with "I can only reply in English or 中文" above it when most of the message was another language; otherwise the "English and 中文 only" reply |
| English, Chinese, or both (`我的API key不能用`, `how to 充值`) | As usual. The reply is in Chinese or English when only one is used, otherwise in the user's EN/中文 setting |

Technical words (API, key, SDK, model names…) and numbers count as no language. Latin-alphabet
languages (Malay, Spanish…) are told from English by `lingua-language-detector` together with the
English words in `dataset/intents.py`; without it installed, they count as English. Kanji-only
Japanese can't be told from Chinese and is treated as Chinese. Each logged message records its
`lang_mix` (e.g. `{"ms": 1.0}`), and `python -m tools.review_log` counts the messages in other
languages, to see whether another language is worth adding.

How a message is handled: a chip goes straight to its guide. Typed text is matched to the
closest topic. If the match is clear, the guide is shown. If it's unclear, the bot offers the
closest 2–3 topics. Vague messages ("it's not working") get a clarifying question, and
anything else gets a polite "no guide for that" with the topic chips.

## Setup (Windows)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then put your WayJet sk- key in .env
python dataset/build_dataset.py
python dataset/render_samples.py   # open dataset/samples.html to review
```

## Recommended approach (Python)

Build it in this order. Most teams never need step 4.

1. **RAG for product knowledge.** Turn the FAQ, `/docs`, the legal/refund pages and the
   UI copy in `wayjet-client/src/i18n/messages/*.json` into a knowledge base. Fees,
   models and UI labels change often. When they live in the index, a doc edit updates
   the bot straight away, with no retraining.
2. **Tool calling for account questions** ("why 402?", "what's this charge?"). The bot
   calls the existing user-plane endpoints with the signed-in user's token:
   `/v1/me/wallet`, `/v1/me/wallet/ledger`, `/v1/me/budgets`, `/v1/me/api-keys`,
   `/v1/me/requests/{id}/routing`. It never gets admin rights. Anything that moves money
   becomes a handoff (`POST /v1/contact`) that a human handles in wayjet-console.
3. **An eval set before any training.** Use the samples here as test cases. Score them
   with promptfoo, or with pytest plus an LLM judge, and add Ragas for retrieval quality.
4. **Fine-tune only if the eval shows gaps in tone, format or tool choice.** Use LoRA
   SFT with Hugging Face TRL (Unsloth if you're on one GPU) on an open instruct model,
   or a hosted fine-tuning API. The same JSONL works for both.

| Piece | Suggested tool |
|---|---|
| LLM calls | `openai` Python SDK pointed at **your own gateway** (`base_url=https://api.wayjet.ai/v1`), so you can swap models freely |
| Embeddings and vector store | an embedding model via the gateway, plus **pgvector** (in your Postgres) or Chroma for prototyping |
| Orchestration | plain Python + FastAPI. Add LangGraph only if the flows get multi-step |
| Eval | promptfoo / DeepEval, Ragas |
| Fine-tuning (later) | TRL `SFTTrainer` + PEFT/LoRA, or SageMaker / hosted fine-tuning |

## Dataset

Source files live in `dataset/`:
- `build_dataset.py` holds the conversations and DPO pairs.
- `intents.py` holds the preset chips and typed phrasings.
- `kb.py` holds the RAG knowledge base.

Run `python dataset/build_dataset.py && python dataset/render_samples.py` to regenerate
`dataset/out/` and the `dataset/samples.html` viewer.

| File (`dataset/out/`) | Use | Format |
|---|---|---|
| `sft_train.jsonl`, `sft_eval.jsonl` | Fine-tuning open models (Unsloth, TRL, Axolotl, LLaMA-Factory) | `{"messages", "tools"}`. Tool-call `arguments` are JSON objects and tool results carry `name`, as Hugging Face chat templates expect |
| `openai/sft_train.jsonl`, `openai/sft_eval.jsonl` | OpenAI fine-tuning | Same conversations. `arguments` are JSON strings, per the OpenAI spec |
| `dpo_train.jsonl` | Preference tuning (DPO), after SFT | `{"prompt", "chosen", "rejected"}`, TRL conversational format |
| `kb.jsonl` | RAG vector store (**not** training data) | `{"id", "title", "content", "source", "updated"}` |
| `sft_all_with_metadata.jsonl` | Review (the viewer reads it) | SFT plus `metadata`: category, lang, entry, intent, kb ids, source |
| `router_train.jsonl`, `router_eval.jsonl` | Intent router (semantic-router or SetFit) | `{"text", "intent", "lang", "entry"}`. `intent: null` means it must not match |
| `chips.json` | UI chip labels (en/zh) and follow-ups | JSON |

Rules the data follows:
- **Fine-tuning teaches behaviour, RAG supplies facts.** Every fact-based answer is preceded by a
  `search_docs` call that returns `kb.py` chunks, so the model learns to look facts up. When a fact
  changes, edit `kb.py` and rebuild.
- **The same system prompt is used everywhere**, and it's the one used in production.
- **About 90/10 train/eval.** The split is deterministic (by content hash) and spread across
  categories. Preset labels always stay in router train.
- **Unconfirmed samples stay out.** Anything flagged `needs_verification` is kept out of the
  upload files.
- **Target size:** 500–2,000 conversations for a LoRA fine-tune. Real chat logs (with names,
  emails and phone/IC numbers removed) beat synthetic ones, so hold some real ones out for eval.

## Resolve before training

- **Top-up fee.** Staging (2026-10-05) charges a 5% processing fee at checkout ($50 credit →
  $52.50) and shows Platform fee $0 on each request, which matches the sign-up copy.
  `src/lib/billing.ts` still says the fee is per request. Confirm `billing.ts` is outdated, then
  remove the `verify` flag on the fee sample.
- **No support contact.** The client has no support@ address or help centre, only
  billing@, privacy@ and legal@. Decide where handoffs go.
- **"Squad".** The Image page says "This squad only generates" and "No image squad available",
  but nothing explains what a squad is. Write a one-line definition for the KB.
- **Staging prices to check.** `kling-3.0-turbo-720p` ($0.112/s) costs more than `-1080p`
  ($0.060/s), and `kling-2.5-turbo-720p` is $0.004/s. One `qwen-image-3.0-pro` request was
  charged $0.15 although the Models page lists $0.060 per image.
- **Request IDs.** Activity and the ledger use UUIDs, but the samples use `req_…` IDs. Switch
  the samples to UUIDs once the real `/v1/me/requests/{id}` format is confirmed.
- Each sample flagged `needs_verification` in its metadata.
