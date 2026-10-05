# Models for the topic classifier

Candidate base models for `train_classifier.ipynb` (and for the bot's matcher in `bot/semantic.py`).
The bot needs to understand short support questions in **English and Chinese**, run on an ordinary PC,
and be free for commercial use.

Sizes, licenses and access rules were checked on Hugging Face on 2026-10-06. The accuracy column
comes from **published benchmarks (MTEB)**, not from tests on WayJet's questions, so treat it as an
order to try, and confirm with step 4 of the notebook.

## Shortlist: fast, multilingual, more accurate than the current model

| Rank | Model (Hugging Face) | Size | Speed vs current (CPU, per question) | Languages | Accuracy vs current (published) | License | Drop-in for the bot? | Notes |
|---|---|---|---|---|---|---|---|---|
| — | [`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) (**current**) | 118M | Baseline (~10 ms) | 50+ incl. Chinese | Baseline | Apache 2.0 | — | What the bot uses now |
| ⭐ 1 | [`intfloat/multilingual-e5-small`](https://huggingface.co/intfloat/multilingual-e5-small) | 118M | **Same** | 100 incl. Chinese | Higher | MIT | Needs a small code change | Same size and speed as the current model. Questions need a `"query: "` prefix |
| 2 | [`intfloat/multilingual-e5-base`](https://huggingface.co/intfloat/multilingual-e5-base) | 278M | ~2–3× slower (still well under 50 ms) | 100 | Higher | MIT | Needs a small code change | Bigger and more accurate than e5-small; same `"query: "` prefix |
| 3 | [`Alibaba-NLP/gte-multilingual-base`](https://huggingface.co/Alibaba-NLP/gte-multilingual-base) | 305M | ~2–3× slower | 70+, **strong Chinese** | Higher | Apache 2.0 | Needs a small code change | Needs `trust_remote_code=True` when loading |
| 4 | [`sentence-transformers/paraphrase-multilingual-mpnet-base-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2) | 278M | ~2–3× slower | 50+ | Somewhat higher | Apache 2.0 | ✅ **Yes**, a one-line change (also in fastembed) | Bigger version of the current model; the easiest swap |

## Left out, and why

| Model | Why left out |
|---|---|
| `BAAI/bge-m3`, `Qwen/Qwen3-Embedding-0.6B`, `intfloat/multilingual-e5-large` | More accurate, but about 5× slower (560–600M parameters). Worth it only if accuracy matters more than speed |
| `minishlab/potion-multilingual-128M` | Fastest of all, but less accurate than the current model |
| `sentence-transformers/distiluse-base-multilingual-cased-v2`, `sentence-transformers/LaBSE` | Not more accurate for this kind of task |
| `jinaai/jina-embeddings-v3` | Non-commercial license (CC BY-NC 4.0) |
| `BAAI/bge-small-zh-v1.5` | Chinese only |
| `google/embeddinggemma-300m` | Good, but needs a Google license sign-off on Hugging Face and an access token |

## How to try one

1. In `train_classifier.ipynb`, step 1, set `BASE_MODEL` to the model name, for example
   `BASE_MODEL = "intfloat/multilingual-e5-small"`.
2. For the e5 models, add `"query: "` in front of every question, both when training and when
   predicting. For `gte-multilingual-base`, load it with `trust_remote_code=True`.
3. Run all cells. Step 4 shows whether it beats the current matcher on the same test questions.

Each model downloads once (about 0.5 GB for the 118M models, 1.1–1.2 GB for the others) into
`%USERPROFILE%\.cache\huggingface\hub`.
