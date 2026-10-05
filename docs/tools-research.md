# Support bot: tools and libraries for preset + free-text prompts

Research as of 2026-10-05. Backend in Python, UI inside wayjet-client (Next.js).

## 1. The two kinds of input

| Input | What you know | How to handle it |
|---|---|---|
| **Preset prompt** (a chip such as "Check my balance") | The exact intent | Send an **intent id** with the text, e.g. `{"intent": "check_balance", "text": "Check my balance"}`. Route straight to a fixed handler, with no guessing. This path is cheap, fast and testable. |
| **Typed prompt** | Nothing | Validate it, classify it, then send it to the same handlers if it matches an intent. Otherwise send it to the general LLM agent (RAG + tools), or refuse it or hand off. |
| **Preset, then edited** | The intent might be stale | If the text no longer equals the preset's text, drop the intent id and treat it as typed. |

After every answer, the bot also returns **2–3 follow-up chips**, generated as structured output (e.g. after "402 error" it offers "Add credits" or "Turn on auto top-up"). This keeps most turns on the reliable preset path.

## 2. Request pipeline

```
                      ┌─ preset intent id ────────────────────────────┐
user message ─► input checks ─►┤                                      ├─► handler ─► output checks ─► reply + follow-up chips
 (chip or text)  length cap    └─ typed ─► router ─┬─ known intent ───┘   (fixed flow | LLM agent | refuse | handoff)
                 injection                         ├─ no match ──► LLM agent (RAG + /v1/me/* tools)
                 PII redact                        └─ off-topic/abuse ──► polite refusal
                 language
```

- **Input checks** run on typed text only, since presets are trusted. They cap the length (e.g. 2,000 chars), detect the language, scan for prompt injection, and redact `sk-…` keys, card numbers and emails before logging.
- **The router** matches typed text to the same intents as the presets. The preset texts plus their paraphrases are its training examples. If confidence is below a threshold, it routes to "no match" rather than guessing.
- **Output checks** make sure the reply doesn't contain an API key pattern, another user's data, or a promise of a refund or credit.

## 3. Shortlist by layer

### Chat UI (in wayjet-client)

| Library | Fit | Notes |
|---|---|---|
| **Vercel AI SDK `useChat` + AI Elements** ⭐ | Best | AI Elements includes prebuilt suggestion chips, message, tool-call and input components. Its **Data Stream Protocol works with any backend**, and Vercel has a FastAPI template. |
| **assistant-ui** | Strong alternative | Headless shadcn/Tailwind primitives (thread, welcome suggestions, tool UIs), with adapters for AI SDK, LangGraph or a custom backend. Pick it if you want more control over the look. |
| CopilotKit | Overkill | Built for in-app copilots that drive your UI, not for a support chat. |
| **Chainlit** (Python) | Prototype or internal only | "Starters" are exactly preset prompts, with categories added in 2.10 (Mar 2026). It has been community-maintained since May 2025, so don't ship it to customers. It's good for demoing the bot to the team in a day. |

### Backend and orchestration (Python)

| Library | Fit | Notes |
|---|---|---|
| **FastAPI + SSE** ⭐ | Required | Streams tokens to `useChat`. It's async, which suits calls to `/v1/me/*` and the LLM. |
| **Pydantic AI** ⭐ | Start here | Typed tools and validated structured output, which suits intent classification and follow-up chips. It's light, and it talks to OpenAI-compatible endpoints, so it can call your own gateway. |
| **LangGraph** | When flows grow | An explicit state graph with checkpoints and human-in-the-loop. Use it once you have multi-step flows such as refund intake, "collect info → confirm → ticket", or resuming a conversation later. |
| OpenAI Agents SDK | Alternative | Its triage → specialist → handoff model maps well to support work, and it has built-in guardrail hooks. |
| Rasa (CALM) | Only if you want a dedicated dialogue platform | Strongest at deterministic business flows with LLM understanding. The free Developer Edition is capped at **1,000 conversations/month**, so production needs a paid tier. |

### Intent routing (typed text → intent)

| Library | Fit | Notes |
|---|---|---|
| **semantic-router** (Aurelio) ⭐ | Day 1 | Embedding similarity against example utterances per route. It decides in milliseconds, and **returns `None` when nothing matches**, which gives you the fallback for free. It can use your gateway's embedding models. |
| **SetFit** (Hugging Face) | Once you have labelled data | Trains a small, accurate intent classifier from about 8–20 examples per intent. It runs on CPU with no LLM cost. |
| LLM structured output | Fallback | Ask the model to pick one of N intents (or `none`) as JSON. It's the most flexible option, but also the slowest and most expensive. Use it only when the two above aren't confident. |

### Guardrails

| Library | Fit | Notes |
|---|---|---|
| **LLM Guard** (Protect AI) ⭐ | Input/output scanners | Python scanners for prompt injection (DeBERTa model), secrets, PII, token limit, banned topics and more. Known weakness: it false-flags harmless phrases like "ignore the warning about…", so tune thresholds on your own data. |
| **gpt-oss-safeguard** ⭐ | Policy classifier | You write the policy in plain English (e.g. "no other users' data, no refund promises, no off-topic coding help") and it classifies against it. **It's already in your gateway catalog** (`openai.gpt-oss-safeguard-120b`), so there's no new vendor. |
| NeMo Guardrails (NVIDIA) | Heavier option | Input, dialog, retrieval, execution and output rails, plus the Colang DSL for multi-turn flows. It's powerful but has a learning curve. Consider it if LLM Guard plus the policy model aren't enough. |
| Microsoft Presidio | PII only | Use it if you need stronger PII redaction in logs than LLM Guard's anonymiser provides. |

### Knowledge (RAG)

| Library | Fit | Notes |
|---|---|---|
| **pgvector** ⭐ | Vector store | Lives in Postgres, which you already run. Use Chroma only for a local prototype. |
| LlamaIndex or Haystack | Optional | Document loaders and chunking. For a few hundred FAQ and docs chunks, plain SQL plus a reranker (your gateway has rerank models) is enough. |

### Evaluation and observability

| Library | Fit | Notes |
|---|---|---|
| **Langfuse** (self-hosted, MIT) ⭐ | Traces + datasets | Lets you see every conversation, tool call and cost. Turn real traces into datasets and run experiments when you change the prompt or model. There are no feature gates when self-hosted. |
| **promptfoo** | CI tests | YAML test cases (e.g. "typed '402 help' → routes to `out_of_balance`") that fail the build on regressions. |
| Ragas / DeepEval | Retrieval quality | Faithfulness and answer relevance for the RAG answers. |

## 4. Recommended starting stack

```
Next.js (wayjet-client)  AI SDK useChat + AI Elements (suggestion chips)
        │  Data Stream Protocol (SSE)
FastAPI ─► LLM Guard (typed input) ─► semantic-router ─► intent handlers
                                           │ None
                                           └► Pydantic AI agent ─► gateway LLM
                                                 tools: /v1/me/*, search_docs (pgvector), create_support_ticket
        ─► gpt-oss-safeguard / output scan ─► reply + follow-up chips
Langfuse (traces, datasets) · promptfoo (CI)
```

This needs only two new pieces of infrastructure: pgvector (an extension on Postgres you already run) and Langfuse (one Docker deployment). Every model call (chat, embeddings, rerank, safeguard) goes through your own gateway.

## 5. What this changes in the dataset

- Add an `intent` field to samples that start from a preset chip.
- For each preset intent, write **5–15 typed paraphrases**, including typos, slang, Chinese, and mixed English and Chinese (e.g. "my balance 没了?"). These become both the router's utterances and its test cases.
- Add **ambiguous** cases ("it's not working") where the right move is a clarifying question with chips, and **edited-preset** cases.
- Keep a set of **no-match** prompts (off-topic, injection, gibberish) to tune the router threshold.

## Sources

- semantic-router: [docs](https://docs.aurelio.ai/semantic-router/get-started/quickstart), [GitHub](https://github.com/aurelio-labs/semantic-router)
- Rasa licensing: [Developer Edition](https://rasa.com/rasa-pro-developer-edition-license-key-request), [licensing docs](https://rasa.com/docs/pro/installation/licensing/)
- NeMo Guardrails: [docs](https://docs.nvidia.com/nemo/guardrails/latest/index.html), [GitHub](https://github.com/NVIDIA-NeMo/Guardrails)
- Chainlit: [PyPI](https://pypi.org/project/chainlit/), [changelog](https://github.com/Chainlit/chainlit/blob/main/CHANGELOG.md)
- assistant-ui: [GitHub](https://github.com/assistant-ui), [2026 chat UI comparison](https://dev.to/alexander_lukashov/i-evaluated-every-ai-chat-ui-library-in-2026-heres-what-i-found-and-what-i-built-4p10)
- Vercel: [AI Elements](https://vercel.com/changelog/introducing-ai-elements), [Data Stream Protocol (AI SDK 3.4)](https://vercel.com/blog/ai-sdk-3-4), [Python streaming template](https://vercel.com/templates/next.js/ai-sdk-python-streaming)
- Agent frameworks: [2026 comparison](https://www.morphllm.com/ai-agent-framework), [softmax guide](https://softmaxdata.com/blog/definitive-guide-to-agentic-frameworks-in-2026-langgraph-crewai-ag2-openai-and-more/)
- Guardrails: [gpt-oss-safeguard guide](https://cookbook.openai.com/articles/gpt-oss-safeguard-guide), [LLM Guard overview](https://appsecsanta.com/llm-guard)
- Langfuse: [site](https://langfuse.com/), [experiments via SDK](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)
