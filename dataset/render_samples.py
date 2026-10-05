"""Render out/sft_all_with_metadata.jsonl and the router data as a readable HTML page (samples.html).

    python render_samples.py
"""

import html
import sys
import json
import re
from pathlib import Path

HERE = Path(__file__).parent


def md(text: str):
    """Tiny markdown subset: **bold**, `code`, bullet/numbered lines, paragraphs."""
    text = str(text)
    out = []
    for block in html.escape(text).split("\n\n"):
        block = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", block)
        block = re.sub(r"`(.+?)`", r"<code>\1</code>", block)
        lines = block.split("\n")
        if all(re.match(r"^(- |\d+\. )", line) for line in lines):
            tag = "ol" if lines[0][0].isdigit() else "ul"
            items = "".join("<li>" + re.sub(r"^(- |\d+\. )", "", line) + "</li>" for line in lines)
            out.append(f"<{tag}>{items}</{tag}>")
        else:
            out.append(f"<p>{'<br>'.join(lines)}</p>")
    return "".join(out)


def pretty(js):
    try:
        return html.escape(json.dumps(json.loads(js), indent=2, ensure_ascii=False))
    except (TypeError, ValueError):
        return html.escape(str(js))


def render_message(m):
    role = m["role"]
    if role == "user":
        return f'<div class="msg user"><div class="who">User</div>{md(m["content"])}</div>'
    if role == "assistant" and m.get("tool_calls"):
        parts = []
        for c in m["tool_calls"]:
            f = c["function"]
            args = json.loads(f["arguments"])
            arg_str = ", ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in args.items())
            parts.append(f'<div class="call">→ <code>{html.escape(f["name"])}({html.escape(arg_str)})</code></div>')
        return f'<div class="msg tool"><div class="who">Bot calls tool</div>{"".join(parts)}</div>'
    if role == "tool":
        return (f'<div class="msg tool"><div class="who">Tool result</div>'
                f'<pre>{pretty(m["content"])}</pre></div>')
    if role == "assistant":
        content = m["content"]
        todo = "<<TODO" in content
        body = md(content).replace("&lt;&lt;TODO", '<mark>&lt;&lt;TODO').replace("&gt;&gt;", "&gt;&gt;</mark>")
        return f'<div class="msg bot{" todo" if todo else ""}"><div class="who">Bot</div>{body}</div>'
    return ""


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def render_router(router):
    groups = {}
    for r in router:
        groups.setdefault(r["intent"] or f"no match: {r['no_match']}", []).append(r)
    out = []
    for name, items in groups.items():
        chips = "".join(
            f'<span class="chip{" preset" if r["entry"] == "preset" else ""}{" eval" if r.get("split") == "eval" else ""}">'
            f'{html.escape(r["text"])}</span>' for r in items)
        out.append(f'<div class="intent"><h3><code>{html.escape(name)}</code></h3><div class="chips">{chips}</div></div>')
    return "".join(out)


def render_dpo(pairs):
    out = []
    for p in pairs:
        q = p["prompt"][-1]["content"]
        out.append(
            f'<div class="intent"><h3>{html.escape(q)}</h3>'
            f'<div class="msg bot good"><div class="who">Chosen ✓</div>{md(p["chosen"][0]["content"])}</div>'
            f'<div class="msg bot bad"><div class="who">Rejected ✗</div>{md(p["rejected"][0]["content"])}</div></div>')
    return "".join(out)


def render_kb(chunks):
    return "".join(
        f'<details class="card"><summary><code>{html.escape(c["id"])}</code><span class="q">{html.escape(c["title"])}</span></summary>'
        f'<div class="body"><p>{html.escape(c["content"])}</p><div class="src">Source: {html.escape(c["source"])} · updated {c["updated"]}</div></div></details>'
        for c in chunks)


def main():
    rows = read_jsonl(HERE / "out" / "sft_all_with_metadata.jsonl")
    router = read_jsonl(HERE / "out" / "router_train.jsonl") + [
        dict(r, split="eval") for r in read_jsonl(HERE / "out" / "router_eval.jsonl")]
    sys.path.insert(0, str(HERE))
    from build_dataset import DPO_PAIRS
    kb = read_jsonl(HERE / "out" / "kb.jsonl")
    cats = sorted({r["metadata"]["category"] for r in rows})
    system = rows[0]["messages"][0]["content"]
    tools = rows[0]["tools"]

    cards = []
    for i, r in enumerate(rows, 1):
        meta = r["metadata"]
        first_q = next(m["content"] for m in r["messages"] if m["role"] == "user")
        verify = (f'<div class="verify">⚠ Needs verification: {html.escape(meta["needs_verification"])}</div>'
                  if "needs_verification" in meta else "")
        convo = "".join(render_message(m) for m in r["messages"][1:])
        cards.append(f"""
<details class="card" data-cat="{meta['category']}" {"open" if i <= 3 else ""}>
  <summary>
    <span class="num">#{i}</span>
    <span class="tag {meta['category']}">{meta['category']}</span>
    <span class="tag lang">{meta['lang']}</span>
    <span class="tag entry-{meta['entry']}">{meta['entry'].replace('_', ' ')}</span>
    {f'<span class="tag">{meta["intent"]}</span>' if meta.get("intent") else ''}
    {'<span class="tag warn">verify</span>' if verify else ''}
    <span class="q">{html.escape(first_q)}</span>
  </summary>
  <div class="body">{verify}{convo}
    <div class="src">Source: {html.escape(meta['source'])}</div>
  </div>
</details>""")

    tool_rows = "".join(
        f"<tr><td><code>{t['function']['name']}</code></td><td>{html.escape(t['function']['description'])}</td></tr>"
        for t in tools)
    filters = "".join(f'<button data-f="{c}">{c}</button>' for c in cats)

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Support Bot Samples</title>
<style>
:root {{ --bg:#f7f7f5; --card:#fff; --ink:#1d1d1b; --muted:#6b6b66; --line:#e4e4df;
  --user:#e8f0fe; --bot:#fff; --tool:#f3f3ef; --accent:#2f6feb; --warn:#b45309; --warnbg:#fef3c7; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg:#141413; --card:#1c1c1a; --ink:#ecece8; --muted:#9a9a93; --line:#2e2e2b;
  --user:#1e2a44; --bot:#1c1c1a; --tool:#232321; --accent:#6ea0ff; --warn:#fbbf24; --warnbg:#3a2e10; }} }}
* {{ box-sizing:border-box }}
body {{ overflow-x:hidden; margin:0; background:var(--bg); color:var(--ink); font:15px/1.55 -apple-system,system-ui,sans-serif }}
main {{ max-width:860px; margin:0 auto; padding:32px 16px 64px }}
h1 {{ font-size:24px; margin:0 0 4px }} .sub {{ color:var(--muted); margin:0 0 24px }}
h2 {{ font-size:15px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:28px 0 10px }}
.sys, .tools {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; font-size:13.5px }}
.sys {{ white-space:pre-wrap }}
table {{ width:100%; border-collapse:collapse; table-layout:fixed }} td:first-child {{ width:40% }}
td code, .call code {{ word-break:break-all }} .msg {{ overflow-wrap:anywhere }} td {{ padding:6px 8px; border-top:1px solid var(--line); vertical-align:top }}
tr:first-child td {{ border-top:0 }}
.filters {{ display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px }}
.filters button {{ border:1px solid var(--line); background:var(--card); color:var(--ink); border-radius:999px; padding:4px 12px; cursor:pointer; font:inherit; font-size:13px }}
.filters button.on {{ background:var(--accent); border-color:var(--accent); color:#fff }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:10px; margin-bottom:10px }}
summary {{ cursor:pointer; padding:12px 14px; display:flex; gap:8px; align-items:center; flex-wrap:wrap; list-style:none }}
summary::-webkit-details-marker {{ display:none }}
.num {{ color:var(--muted); font-variant-numeric:tabular-nums; min-width:28px }}
.q {{ flex:1; min-width:200px; font-weight:500 }}
.tag {{ font-size:11.5px; padding:2px 8px; border-radius:999px; border:1px solid var(--line); color:var(--muted) }}
.tag.warn {{ color:var(--warn); border-color:var(--warn) }}
.body {{ padding:4px 14px 14px; border-top:1px solid var(--line) }}
.msg {{ border-radius:10px; padding:10px 12px; margin-top:10px; border:1px solid var(--line) }}
.msg p {{ margin:0 0 8px }} .msg p:last-child {{ margin:0 }} .msg ul, .msg ol {{ margin:4px 0 8px; padding-left:20px }}
.user {{ background:var(--user); margin-left:15%; border-color:transparent }}
.bot {{ background:var(--bot); margin-right:8% }}
.tool {{ background:var(--tool); font-size:13px; margin-right:8% }}
.who {{ font-size:11px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin-bottom:4px }}
pre {{ margin:0; overflow-x:auto; font-size:12px }}
code {{ font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--tool); padding:1px 4px; border-radius:4px }}
.tool code {{ background:transparent; padding:0 }}
.verify {{ margin-top:10px; padding:8px 12px; border-radius:8px; background:var(--warnbg); color:var(--warn); font-size:13.5px }}
mark {{ background:var(--warnbg); color:var(--warn); padding:0 2px }}
.todo {{ border-color:var(--warn) }}
.src {{ margin-top:10px; font-size:12px; color:var(--muted) }}
.tag.entry-preset {{ color:var(--accent); border-color:var(--accent) }}
.tag.entry-edited_preset {{ color:var(--accent); border-style:dashed }}
.intent {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 14px; margin-bottom:8px }}
.intent h3 {{ margin:0 0 6px; font-size:14px }} .intent h3 code {{ font-size:13px }}
.chips {{ display:flex; flex-wrap:wrap; gap:6px }}
.chip {{ font-size:13px; padding:3px 10px; border-radius:999px; background:var(--tool) }}
.chip.preset {{ font-weight:600; background:var(--user) }}
.good {{ border-color:#2f9e5a }} .good .who {{ color:#2f9e5a }}
.bad {{ border-color:#d0453b; opacity:.85 }} .bad .who {{ color:#d0453b }}
.evaltag, .chip.eval {{ outline:1px dashed var(--warn) }}
@media (max-width:600px) {{ .user {{ margin-left:0 }} .bot, .tool {{ margin-right:0 }} }}
</style></head><body><main>
<h1>WayJet support bot: dataset samples</h1>
<p class="sub">{len(rows)} conversations · {len(router)} router phrases · {len(DPO_PAIRS)} DPO pairs · {len(kb)} KB chunks · rebuilt by <code>build_dataset.py</code></p>

<h2>System prompt (same in every sample)</h2>
<div class="sys">{html.escape(system)}</div>

<h2>Tools available to the bot</h2>
<div class="tools"><table>{tool_rows}</table></div>

<h2>Conversations</h2>
<p class="sub">Tags: category · language · how the chat started (preset chip, typed, or edited preset) · intent</p>
<div class="filters"><button data-f="all" class="on">all ({len(rows)})</button>{filters}</div>
{''.join(cards)}

<h2>Router phrases (typed text → intent)</h2>
<p class="sub">{len(router)} phrases · <b>bold</b> = preset chip label · <span class="evaltag">eval</span> = held out for testing</p>
{render_router(router)}

<h2>DPO preference pairs</h2>
<p class="sub">{len(DPO_PAIRS)} pairs · <code>out/dpo_train.jsonl</code> · teaches tone and judgement, not facts</p>
{render_dpo(DPO_PAIRS)}

<h2>Knowledge base (RAG, not training data)</h2>
<p class="sub">{len(kb)} chunks · <code>out/kb.jsonl</code> · what the search_docs tool returns</p>
{render_kb(kb)}
</main>
<script>
document.querySelectorAll('.filters button').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.filters button').forEach(x => x.classList.toggle('on', x === b));
  document.querySelectorAll('.card').forEach(c => c.style.display =
    b.dataset.f === 'all' || c.dataset.cat === b.dataset.f ? '' : 'none');
}});
</script></body></html>"""
    (HERE / "samples.html").write_text(page, encoding="utf-8")
    print(f"wrote {HERE / 'samples.html'}")


if __name__ == "__main__":
    main()
