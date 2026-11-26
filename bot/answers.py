"""Guide answers for the WayJet help assistant (no AI model: every reply is written here).

Facts come from dataset/kb.py and the staging dashboard (2026-10-05). When a fact changes,
edit it here (and in kb.py), then restart the server.

Formatting the chat page understands: **bold**, `code`, "- " bullets, "1. " numbered lines,
and a blank line between paragraphs.
"""

# Where "Contact Customer Service" sends general questions. The team hasn't picked one yet.
SUPPORT_CONTACT = {
    "en": "the support contact is still to be confirmed by the WayJet team",
    "zh": "通用客服联系方式待 WayJet 团队确认",
}

TEXT = {
    "greeting": {
        "en": "Hi! I'm the WayJet help assistant. Pick a topic below or type your question, and I'll show you "
              "how to do it step by step.",
        "zh": "你好！我是 WayJet 帮助助手。选择下面的主题或直接输入问题，我会一步步告诉你怎么做。",
    },
    # Signed-in replies (bot/account.py). {name} and {amount} are filled in by the server.
    "greeting_named": {
        "en": "Hi {name}! I'm the WayJet help assistant. Pick a topic below or type your question, and I'll show "
              "you how to do it step by step.",
        "zh": "{name}，你好！我是 WayJet 帮助助手。选择下面的主题或直接输入问题，我会一步步告诉你怎么做。",
    },
    "balance_ok": {
        "en": "You have **{amount}** available.",
        "zh": "你目前的可用余额是 **{amount}**。",
    },
    "balance_signed_out": {
        "en": "Sign in to see your balance here. Meanwhile, here's where to find it:",
        "zh": "登录后即可在这里查看你的余额。你也可以按下面的方法查看：",
    },
    "balance_expired": {
        "en": "Your session has expired. Sign in again to see your balance here. Meanwhile, here's where to find it:",
        "zh": "你的登录已过期，重新登录后即可在这里查看余额。你也可以按下面的方法查看：",
    },
    "balance_error": {
        "en": "I can't read your balance right now. Here's where to find it:",
        "zh": "暂时无法读取你的余额。你可以按下面的方法查看：",
    },
    "sign_in": {
        "en": "Sign in",
        "zh": "登录",
    },
    "suggest": {
        "en": "I'm not sure I understood. Did you mean one of these?",
        "zh": "我不太确定你的意思。你是想问下面哪一个？",
    },
    "clarify": {
        "en": "Sorry about that. Let's find the right guide. Which of these is closest?\n\n"
              "If you have an error code (like 401, 402 or 429), type it in.",
        "zh": "抱歉遇到问题。我们先找到对应的指南，哪一个最接近你的情况？\n\n如果有错误码（例如 401、402、429），直接输入就行。",
    },
    "fallback": {
        "en": "Sorry, I couldn't find a guide for that. I can help with your WayJet account, billing, API keys "
              "and the Playground. Try different words, or pick a topic:",
        "zh": "抱歉，没有找到相关指南。我可以帮你解答 WayJet 账户、账单、API 密钥和 Playground 的问题。换个说法试试，或者选择一个主题：",
    },
    # A message mostly in another language that got no guide, or written only in an unsupported
    # alphabet (Korean, Thai…). Both languages are shown, since the user may read either.
    "unsupported_language": {
        "en": "Sorry, I can only help in **English** or **中文** for now. Please type your question in English or "
              "Chinese, or pick a topic:\n\n抱歉，目前我只支持**英文**和**中文**。请用英文或中文输入问题，或选择一个主题：",
        "zh": "抱歉，目前我只支持**中文**和**英文**。请用中文或英文输入问题，或选择一个主题：\n\n"
              "Sorry, I can only help in **中文** or **English** for now. Please type your question in Chinese or "
              "English, or pick a topic:",
    },
    # Replies to comments rather than questions (bot/sentiment.py): praise, a complaint, and the line
    # above a guide when the question was asked in frustration.
    "comment_positive": {
        "en": "Thanks, that's great to hear! Is there anything else I can help with?",
        "zh": "谢谢你的反馈，很高兴能帮上忙！还有其他可以帮你的吗？",
    },
    "comment_negative": {
        "en": "I'm sorry this has been frustrating. Let's get it sorted: pick what's closest below, or talk to "
              "a person on the WayJet team.",
        "zh": "很抱歉给你带来了不好的体验。我们一起来解决：选择下面最接近的问题，或者联系 WayJet 团队的工作人员。",
    },
    "frustrated_note": {
        "en": "Sorry about the trouble. Here's how to sort it out:",
        "zh": "很抱歉给你带来麻烦，下面是解决方法：",
    },
    # Shown above a guide when the question was mostly in another language.
    "other_language_note": {
        "en": "I can only reply in English or 中文, so here's the closest guide in English:",
        "zh": "我目前只能用中文或英文回复，以下是最相关的指南：",
    },
    "all_topics": {
        "en": "Here's everything I can help with:",
        "zh": "我可以帮你解答以下所有主题：",
    },
    "feedback_yes": {
        "en": "Thanks! Anything else?",
        "zh": "谢谢！还有其他问题吗？",
    },
    "feedback_no": {
        "en": "Sorry that didn't help. Try asking in different words, browse all topics, or reach the team.",
        "zh": "抱歉没能帮到你。可以换个说法再问，浏览所有主题，或者联系团队。",
    },
}

# Groups for the "All topics" reply.
TOPIC_GROUPS = [
    ({"en": "Billing", "zh": "账单"},
     ["check_balance", "add_credits", "explain_charge", "refund_request", "budgets_alerts"]),
    ({"en": "API & keys", "zh": "API 与密钥"},
     ["create_api_key", "lost_api_key", "out_of_balance_error", "rate_limit_error", "api_errors", "setup_tools",
      "byok", "models_pricing"]),
    ({"en": "Playground", "zh": "Playground"},
     ["image_help", "video_help", "audio_help"]),
    ({"en": "Account", "zh": "账户"},
     ["account_security", "account_settings", "team_workspace", "data_privacy"]),
    ({"en": "Help", "zh": "帮助"},
     ["talk_to_human"]),
]

ANSWERS = {
    "check_balance": {
        "en": """Your balance is shown at the top right of every page. For details, open **Billing**:

- **Available balance**: what you can spend now
- **Transaction ledger**: every top-up and charge, with the balance after each one
- **Overview**: your 30-day spend and how long your balance will last at that rate

Seeing lots of decimals? Usage is charged in fractions of a cent. To show fewer, go to **Settings → Appearance → Number format** and choose **Standard**.""",
        "zh": """余额显示在每个页面的右上角。详细信息请打开 **账单**：

- **可用余额**：现在可以使用的金额
- **交易记录**：每笔充值和扣费，以及之后的余额
- **概览**：近 30 天的花费，以及按当前速度余额还能用多久

小数位太多？用量按不足一分的金额计费。想少显示几位，可以到 **设置 → 外观 → 数字格式** 选择 **标准**。""",
    },
    "add_credits": {
        "en": """1. Go to **Billing → Add credits**.
2. Choose **$20, $50, $100 or $250**, or enter any amount from **$1 to $10,000**.
3. Pay by card. A **5% processing fee** is added, so $50 of credit costs $52.50. The page shows the total before you pay.

Credits appear as soon as payment succeeds and **never expire**.

**Tip:** turn on **Billing → Automatic top-up**. It charges your saved card when your balance drops below an amount you choose, so requests never stop.""",
        "zh": """1. 进入 **账单 → 充值**。
2. 选择 **$20、$50、$100 或 $250**，或输入 **$1 到 $10,000** 之间的任意金额。
3. 用银行卡支付。会加收 **5% 手续费**，例如充值 $50 需支付 $52.50。付款前页面会显示总金额。

支付成功后余额立即到账，并且 **永不过期**。

**小提示**：开启 **账单 → 自动充值**。余额低于你设定的金额时会自动从已保存的银行卡充值，请求不会中断。""",
    },
    "out_of_balance_error": {
        "en": """A **402** (or `insufficient_balance`) error means your wallet balance is **$0**, so new requests are declined.

**To fix it:**
1. Go to **Billing → Add credits** and top up.
2. Requests work again as soon as payment succeeds. No restart needed.

**To stop it happening again:**
- Turn on **Billing → Automatic top-up**.
- Turn on **Settings → Notifications → Low-balance emails** to get a warning first.

Still getting 402 a few minutes after topping up? Choose **Contact Customer Service**.""",
        "zh": """**402**（或 `insufficient_balance`）表示你的余额为 **$0**，新请求会被拒绝。

**解决方法：**
1. 进入 **账单 → 充值** 充值。
2. 支付成功后请求立即恢复，无需重启。

**避免再次发生：**
- 开启 **账单 → 自动充值**。
- 开启 **设置 → 通知 → 低余额邮件**，提前收到提醒。

充值几分钟后仍然报 402？请选择 **联系客服**。""",
    },
    "rate_limit_error": {
        "en": """A **429** error has two possible causes.

**1. A budget that blocks at its limit**
Go to **Budgets**. A budget set to **Blocks at limit** rejects requests once it's used up, until it resets. You can raise the limit (**Edit**), switch it to alerts only, or **Pause** it.

**2. A per-key rate limit**
Go to **API Keys → your key → Edit** and check **Requests / min**, **Tokens / min** and **Max concurrent**. Empty or 0 means unlimited.

The error message says which rule was hit. In your code, wait and retry with a growing delay.""",
        "zh": """**429** 报错有两种可能的原因。

**1. 预算达到上限并设置为拦截**
进入 **预算**。设置为 **达到上限时拦截** 的预算用完后会拒绝请求，直到下一个周期重置。你可以提高额度（**编辑**）、改为仅提醒，或 **暂停** 该预算。

**2. 单个密钥的频率限制**
进入 **API 密钥 → 你的密钥 → 编辑**，检查 **每分钟请求数**、**每分钟 Token 数** 和 **最大并发数**。留空或 0 表示不限制。

报错信息会说明触发了哪条规则。代码中请等待后重试，并逐步增加重试间隔。""",
    },
    "api_errors": {
        "en": """Find your error code:

- **400**: the request is malformed. Check your parameters against **API & Docs**.
- **401**: the API key is missing, wrong or revoked. Send it as `Authorization: Bearer sk-...` and check its status under **API Keys**.
- **402**: your balance is empty. Top up under **Billing → Add credits**.
- **403**: the key isn't allowed to do this. Check **Allowed IPs**, **Allowed models** and **Allowed endpoints** under **API Keys → your key → Edit**. Viewer-role members are read-only.
- **404**: unknown model. Copy the exact model ID from the **Models** page.
- **429**: a rate limit or budget was hit. Choose **Why am I getting 429 errors?**
- **500**: a gateway error. The gateway retries on another provider automatically. Open the request in **Activity** to see its **Failover trail**.

The `message` field in the error response says exactly which rule matched.""",
        "zh": """根据错误码查看：

- **400**：请求格式有误。请对照 **API 与文档** 检查参数。
- **401**：API 密钥缺失、错误或已被撤销。请以 `Authorization: Bearer sk-...` 发送，并在 **API 密钥** 页面检查状态。
- **402**：余额已用完。请到 **账单 → 充值** 充值。
- **403**：该密钥没有权限。请在 **API 密钥 → 你的密钥 → 编辑** 中检查 **允许的 IP**、**允许的模型** 和 **允许的接口**。查看者（Viewer）角色只有只读权限。
- **404**：模型不存在。请从 **模型** 页面复制准确的模型 ID。
- **429**：触发了频率限制或预算上限。请选择 **为什么报 429?**
- **500**：网关错误。网关会自动切换到其他服务商重试，可以在 **活动** 中打开该请求查看 **故障转移记录**。

错误响应里的 `message` 字段会说明具体触发了哪条规则。""",
    },
    "create_api_key": {
        "en": """1. Go to **API Keys → New key**.
2. Enter a **Key name** and click **Create key**.
3. **Copy the secret straight away.** It starts with `sk-` and is shown only once.

Send it with each request as `Authorization: Bearer sk-...`.

Under **Advanced options** you can set an expiry, per-key limits (Requests / min, Tokens / min, Max concurrent) and which models, IPs or endpoints the key may use.

Viewer-role members can't create keys. **Never put a key in website or app code.** Call WayJet from your server instead.""",
        "zh": """1. 进入 **API 密钥 → 新建密钥**。
2. 填写 **密钥名称**，点击 **创建密钥**。
3. **立即复制密钥。** 它以 `sk-` 开头，只显示一次。

每次请求时以 `Authorization: Bearer sk-...` 发送。

在 **高级选项** 中可以设置过期时间、单个密钥的限额（每分钟请求数、每分钟 Token 数、最大并发数），以及允许使用的模型、IP 或接口。

查看者（Viewer）角色不能创建密钥。**不要把密钥写在网页或 App 代码里**，请从你的服务器调用 WayJet。""",
    },
    "lost_api_key": {
        "en": """A key's secret is shown **only once**, so nobody can show it to you again, including the WayJet team.

**Lost it?** Go to **API Keys → open the key → Rotate secret**. Choose how long the old secret keeps working (1 hour, 24 hours, 7 days or No grace) while you update your app.

**Leaked it** (for example, pushed to GitHub)? Act now:
1. **Rotate secret → No grace**, or **Revoke key**. The leaked secret stops working immediately.
2. Put the new secret in an environment variable, not in your code.
3. Check **Activity** (filter by that key) and **Audit Log** for requests you didn't make.
4. Consider setting **Allowed IPs** on the new key, and a **Budget** that blocks at a limit.

See charges you didn't make? Choose **Request a refund**.""",
        "zh": """密钥只会在创建时 **显示一次**，之后任何人都无法再次查看，包括 WayJet 团队。

**密钥丢了？** 进入 **API 密钥 → 打开该密钥 → 轮换密钥**。可以选择旧密钥继续有效的时间（1 小时、24 小时、7 天或立即失效），方便你更新应用。

**密钥泄露了**（例如上传到了 GitHub）？请立即处理：
1. **轮换密钥 → 立即失效**，或 **撤销密钥**。泄露的密钥会马上失效。
2. 把新密钥放在环境变量里，不要写在代码中。
3. 在 **活动**（按该密钥筛选）和 **审计日志** 中检查是否有不是你发起的请求。
4. 建议为新密钥设置 **允许的 IP**，并创建一个达到上限时拦截的 **预算**。

发现不是你产生的扣费？请选择 **申请退款**。""",
    },
    "explain_charge": {
        "en": """Every charge is listed under **Billing → Transaction ledger** as **API usage · model name**, with the amount and your balance after it. Filter by **Top-ups**, **Charges**, **Refunds** or **Adjustments**.

**To see what a charge was for:**
1. Note the model and time from the ledger row.
2. Open **Activity**, filter by that model and time range, and open the request.
3. The details show the endpoint, tokens, input and output cost, and **Total charged**.

**Why some charges are bigger:** video is priced per second and is usually the most expensive. Images are priced per image or per image token, and text per 1M tokens. **Usage → Breakdown** shows your spend by model, by key or by user.

Think a charge is wrong? Choose **Request a refund**.""",
        "zh": """每笔扣费都记录在 **账单 → 交易记录** 中，显示为 **API 用量 · 模型名称**，并附有金额和扣费后的余额。可以按 **充值**、**扣费**、**退款** 或 **调整** 筛选。

**查看某笔扣费的明细：**
1. 记下交易记录中的模型和时间。
2. 打开 **活动**，按该模型和时间范围筛选，然后打开对应的请求。
3. 详情会显示接口、Token 数、输入和输出费用，以及 **实际扣费**。

**为什么有些扣费比较多：** 视频按秒计费，通常最贵；图片按张或按图片 Token 计费；文本按每 100 万 Token 计费。**用量 → 明细** 可以按模型、密钥或用户查看花费。

认为扣费有误？请选择 **申请退款**。""",
    },
    "refund_request": {
        "en": """**Card top-ups from the last 180 days** can be refunded, for the paid credit you haven't spent.

**To request one:** go to **Billing → Request refund** and enter the amount. The page shows the most you can request, the fee and exactly what goes back to your card.
- The request must be for **more than $10**.
- A **service fee** is kept: 10% of the amount, at least $10 and at most $200.
- If you used part of a first top-up bonus, that part is taken off the refund, and the bonus is removed.
- **While the request is reviewed, your whole balance is frozen.** Review usually takes 10–15 working days; the money then reaches your card within about 30 working days.

**Refunded in full, with no fee:** duplicate charges, a top-up that never reached your balance, a charge you didn't authorise, and our own billing errors. Email **billing@wayjet.ai** for these, and for crypto top-ups or anything the page can't refund.

**Not refundable:** bonus credit, and card top-ups older than 180 days.

**Closing your account?** Closing doesn't refund your balance. Request any refund **before** you delete the account: balance left when it's closed is forfeited.

The full rules are in the **Refund Policy**.""",
        "zh": """**最近 180 天内的银行卡充值**，未用完的付费额度可以申请退款。

**申请方式：** 进入 **账单 → 申请退款**，输入金额。页面会显示最多可申请的金额、手续费以及实际退回银行卡的金额。
- 申请金额必须 **超过 $10**。
- 会收取 **服务费**：金额的 10%，最低 $10，最高 $200。
- 如果用过首充赠送额度的一部分，这部分会从退款中扣除，赠送额度也会被移除。
- **审核期间你的全部余额会被冻结。** 审核通常需要 10–15 个工作日，之后款项约在 30 个工作日内退回银行卡。

**全额退款、不收手续费：** 重复扣款、充值未到账、未经你授权的扣款，以及我们的计费错误。这些情况，以及加密货币充值或页面无法处理的退款，请发邮件到 **billing@wayjet.ai**。

**不可退款：** 赠送额度，以及超过 180 天的银行卡充值。

**要注销账户？** 注销不会退还余额。请在删除账户 **之前** 申请退款，账户关闭时剩余的余额将作废。

完整规则见 **退款政策**。""",
    },

    "models_pricing": {
        "en": """Every model and its price is on the **Models** page. You can filter by capability, context, price or provider, and sort the list.

How prices are shown:
- **Chat models**: per 1M input and output tokens
- **Images**: per image, or per 1M image tokens
- **Video**: per second of video. Each resolution (480p, 720p, 1080p) is listed as its own model with its own price.
- **Text to speech**: per 1M characters. **Speech to text**: per minute of audio.

To compare quality and cost on your own prompt, use **Playground → Compare**. It sends one prompt to several models side by side and shows tokens, cost and latency for each.""",
        "zh": """所有模型及价格都在 **模型** 页面，可以按能力、上下文长度、价格或服务商筛选和排序。

价格的显示方式：
- **对话模型**：按每 100 万输入 / 输出 Token 计费
- **图片**：按张，或按每 100 万图片 Token 计费
- **视频**：按视频秒数计费。不同分辨率（480p、720p、1080p）是单独列出的模型，价格各不相同。
- **文字转语音**：按每 100 万字符计费。**语音转文字**：按音频分钟数计费。

想用自己的提示词比较效果和费用，可以使用 **Playground → 对比**：一次把同一个提示词发给多个模型，并排显示每个模型的 Token、费用和延迟。""",
    },
    "setup_tools": {
        "en": """Go to **CLI Tools**, pick your tool, choose models and an API key (or create one there), then click **Copy**.

Supported: **Claude Code, Codex, aider, Goose, OpenCode, Cursor, Cline, Continue, Zed, OpenAI SDK, Anthropic SDK, Vercel AI SDK, LangChain**, and plain REST.

**Claude Code:** the page builds `~/.claude/settings.json` with `ANTHROPIC_BASE_URL` (your WayJet endpoint), `ANTHROPIC_AUTH_TOKEN` (your `sk-` key) and your Opus, Sonnet and Haiku model choices. Paste it into that file and restart Claude Code.

**Any OpenAI SDK:** set the base URL to the WayJet `/v1` address shown in **API & Docs**, and use your `sk-` key. Everything else stays the same.""",
        "zh": """进入 **CLI 工具**，选择你的工具，选好模型和 API 密钥（也可以在页面上新建），然后点击 **复制**。

支持：**Claude Code、Codex、aider、Goose、OpenCode、Cursor、Cline、Continue、Zed、OpenAI SDK、Anthropic SDK、Vercel AI SDK、LangChain**，以及直接调用 REST。

**Claude Code：** 页面会生成 `~/.claude/settings.json`，包含 `ANTHROPIC_BASE_URL`（你的 WayJet 地址）、`ANTHROPIC_AUTH_TOKEN`（你的 `sk-` 密钥）以及你为 Opus、Sonnet、Haiku 选择的模型。粘贴到该文件后重启 Claude Code 即可。

**任何 OpenAI SDK：** 把 base URL 设为 **API 与文档** 中显示的 WayJet `/v1` 地址，并使用你的 `sk-` 密钥，其他代码无需修改。""",
    },
    "byok": {
        "en": """**Providers → Bring your own keys (BYOK) → Add key** lets you use your own account with a provider such as OpenAI or Anthropic.

- Your key is **tried first**. If it's paused, missing or rate-limited, the request falls back to the platform key so your app keeps working. That request is billed from your WayJet wallet.
- BYOK covers **chat requests only**. Images, audio, embeddings and rerank are always billed from your WayJet wallet, even with your own key added.

The **Providers** page also shows each provider's live health and how it handles your data.""",
        "zh": """**服务商 → 使用自己的密钥（BYOK）→ 添加密钥** 可以让你使用自己在 OpenAI、Anthropic 等服务商的账户。

- 会 **优先使用你的密钥**。如果它被暂停、缺失或被限流，请求会自动切换到平台密钥，保证应用不中断，这部分请求从你的 WayJet 余额扣费。
- BYOK **目前只适用于对话请求**。图片、音频、向量（embeddings）和重排序（rerank）始终从 WayJet 余额扣费，即使你添加了自己的密钥。

**服务商** 页面还会显示每个服务商的实时状态和数据处理政策。""",
    },
    "image_help": {
        "en": """Go to **Playground → Image**:
1. Describe the picture in the prompt box.
2. Pick a **Size** (1024x1024, 1024x1536, 1536x1024 or auto) and a **Count** (1x to 4x). Each image is billed, so 4x costs four times as much.
3. Pick a **Model** and click **Generate**.

**To edit a picture**, click the paperclip (**Attach an image to edit**). This needs a model that supports editing, such as **gpt-image-2.5-flare**. If you see "This squad only generates", switch to an editing model.

**"No image squad available"** means no image model is set up for your account yet. Ask your workspace admin.

**From code:** click **Get code** for a ready-made `POST /v1/images/generations` request. Prices are on the **Models** page.""",
        "zh": """进入 **Playground → 图片**：
1. 在输入框中描述你想要的图片。
2. 选择 **尺寸**（1024x1024、1024x1536、1536x1024 或自动）和 **数量**（1x 到 4x）。每张图片单独计费，4x 的费用是 1x 的四倍。
3. 选择 **模型**，点击 **生成**。

**编辑图片**：点击回形针图标（**上传图片进行编辑**）。需要使用支持编辑的模型，例如 **gpt-image-2.5-flare**。如果看到 "This squad only generates"，请切换到支持编辑的模型。

**"No image squad available"** 表示你的账户还没有配置图片模型，请联系工作区管理员。

**通过代码调用：** 点击 **获取代码**，可以得到现成的 `POST /v1/images/generations` 请求。价格见 **模型** 页面。""",
    },
    "video_help": {
        "en": """Go to **Playground → Video**:
1. Choose the **Model**, **Resolution**, **Duration** and **Ratio** (16:9, 9:16 for vertical, or 1:1).
2. Optional: **Start from an image**. Add a First frame, then a Last frame if you want (PNG, JPEG or WebP).
3. Write your prompt, check the **Estimated cost**, and click **Generate**.

- **How long:** jobs take **1 to 6 minutes**. Follow them under **Your clips**.
- **Cost:** the full cost is held when the job starts. A **failed job is charged $0.00**.
- **Keep your clips:** each finished clip shows an **until** date (about 30 days). Download any clip you want to keep before then.""",
        "zh": """进入 **Playground → 视频**：
1. 选择 **模型**、**分辨率**、**时长** 和 **画面比例**（16:9、竖屏 9:16 或 1:1）。
2. 可选：**从图片开始**。添加首帧图片，需要的话再添加尾帧（支持 PNG、JPEG 或 WebP）。
3. 填写提示词，查看 **预估费用**，然后点击 **生成**。

- **需要多久：** 每个任务需要 **1 到 6 分钟**，可以在 **你的片段** 中查看进度。
- **费用：** 任务开始时会先冻结全部费用。**失败的任务扣费为 $0.00**。
- **保存片段：** 每个完成的片段都会显示 **保留至** 日期（约 30 天）。想保留的片段请在此之前下载。""",
    },
    "audio_help": {
        "en": """Go to **Playground → Audio**. It has two tabs:

**Text to speech:** choose a Model, a Voice and a Format (MP3, OPUS, AAC, FLAC or WAV), type your text, and click **Generate speech**. Billed per character.

**Speech to text:** upload an audio file to get a transcript. Billed per minute of audio.

**From code:** use `POST /v1/audio/speech` and `POST /v1/audio/transcriptions`. For subtitles, set `response_format` to `srt` or `vtt`. See **API & Docs → Audio**.""",
        "zh": """进入 **Playground → 音频**，有两个标签页：

**文字转语音：** 选择模型、音色和格式（MP3、OPUS、AAC、FLAC 或 WAV），输入文字，点击 **生成语音**。按字符数计费。

**语音转文字：** 上传音频文件即可得到文字稿。按音频分钟数计费。

**通过代码调用：** 使用 `POST /v1/audio/speech` 和 `POST /v1/audio/transcriptions`。需要字幕时，把 `response_format` 设为 `srt` 或 `vtt`。详见 **API 与文档 → 音频**。""",
    },
    "budgets_alerts": {
        "en": """**Set a budget:** go to **Budgets → New budget**. Choose the period (hourly, daily, weekly or monthly), the limit, and the mode:
- **Blocks at limit**: requests are rejected with a 429 error once the limit is reached, until the budget resets.
- **Alerts only**: you're warned, but nothing is blocked.

A budget can cover everything, or just one model or one key. Alerts fire at 50%, 80% and 100%. Each budget shows Spent, Remaining and its reset date, with **Edit** and **Pause** buttons.

**Get warned by email:** **Settings → Notifications** has **Budget alert emails** and **Low-balance emails**, plus a **Webhook** to send the same alerts to Slack, PagerDuty or your own service.""",
        "zh": """**设置预算：** 进入 **预算 → 新建预算**。选择周期（每小时、每天、每周或每月）、额度和模式：
- **达到上限时拦截**：达到额度后请求会被拒绝（返回 429），直到预算重置。
- **仅提醒**：只发送提醒，不会拦截请求。

预算可以覆盖全部用量，也可以只针对某个模型或某个密钥。会在 50%、80% 和 100% 时提醒。每个预算都会显示已用、剩余和重置日期，并有 **编辑** 和 **暂停** 按钮。

**邮件提醒：** **设置 → 通知** 中有 **预算提醒邮件** 和 **低余额邮件**，还可以通过 **Webhook** 把提醒发送到 Slack、PagerDuty 或你自己的服务。""",
    },
    "team_workspace": {
        "en": """Workspaces let your team share API keys, budgets and usage.

**Invite someone:** go to **Workspace → Invite** and enter their email. They accept from the link in the email. Expired invites can be resent.

**Roles:**
- **Owner**: full control, and can transfer ownership (**Make owner**)
- **Admin**: manages the workspace
- **Member**: creates keys and makes requests
- **Viewer**: read-only. Can't create keys or use the Playground.

Switch workspace from its name at the top left. **Workspace → New workspace** creates a separate one, for example for another project.""",
        "zh": """工作区可以让团队共享 API 密钥、预算和用量。

**邀请成员：** 进入 **工作区 → 邀请**，输入对方的邮箱。对方通过邮件中的链接接受邀请。过期的邀请可以重新发送。

**角色：**
- **所有者（Owner）**：拥有全部权限，可以转让所有权（**设为所有者**）
- **管理员（Admin）**：管理工作区
- **成员（Member）**：可以创建密钥和发起请求
- **查看者（Viewer）**：只读，不能创建密钥或使用 Playground

点击左上角的工作区名称可以切换工作区。**工作区 → 新建工作区** 可以为其他项目创建单独的工作区。""",
    },
    "data_privacy": {
        "en": """You control this under **Settings → Data & privacy**:

- **Zero data retention**: your prompts and responses are never written to the request log, and earlier history is purged.
- **Retention window**: how many days the request log is kept.
- **Log request bodies**: off by default. Turn it on only if you want full prompts and responses stored for your own debugging.

Usage totals (tokens and cost) are always kept, because billing needs them. Each provider's data-handling policy is shown on the **Providers** page.""",
        "zh": """你可以在 **设置 → 数据与隐私** 中控制：

- **零数据保留**：提示词和回复永远不会写入请求日志，之前的记录也会被清除。
- **保留期限**：请求日志保留的天数。
- **记录请求内容**：默认关闭。只有在需要保存完整提示词和回复用于调试时才开启。

用量统计（Token 数和费用）会一直保留，因为计费需要用到。各服务商的数据处理政策可以在 **服务商** 页面查看。""",
    },
    "account_security": {
        "en": """1. Go to **Settings → Security → Enable two-factor**.
2. Scan the QR code with an authenticator app (Google Authenticator, 1Password or Authy), or enter the key by hand.
3. Type the 6-digit code and click **Verify & turn on**.
4. Click **Download codes** and keep your recovery codes somewhere safe. Each one works once if you lose your phone, and they won't be shown again.

Also check **Settings → Sessions**: it lists every device signed in to your account. **Revoke** any you don't recognise.""",
        "zh": """1. 进入 **设置 → 安全 → 开启两步验证**。
2. 用验证器 App（Google Authenticator、1Password 或 Authy）扫描二维码，也可以手动输入密钥。
3. 输入 6 位验证码，点击 **验证并开启**。
4. 点击 **下载恢复码** 并妥善保存。手机丢失时每个恢复码可以使用一次，之后不会再显示。

另外请检查 **设置 → 会话**：这里列出了所有已登录你账户的设备。发现不认识的设备请点击 **撤销**。""",
    },
    "account_settings": {
        "en": """**Forgot your password?** Click **Forgot password?** on the sign-in page.

**Change your password:** **Settings → Security → Change password**. This signs you out of every device.

**Signed-in devices:** **Settings → Sessions** lists them all. **Revoke** one, or click **Log out other devices**.

**Delete your account:** **Settings → Danger zone → Delete account**. The account closes at once: you're signed out on every device, your API keys stop working, and your files are removed after 30 days. Your email address, account ID and billing records are kept, as the **Privacy Policy** explains. You **can't undo** this yourself.

**Closing doesn't refund your balance.** To get unused paid credit back, request a refund first: **Billing → Request refund** (under the Refund Policy). Any balance left when the account is closed is forfeited. Billing questions: **billing@wayjet.ai**.""",
        "zh": """**忘记密码？** 在登录页面点击 **忘记密码?**。

**修改密码：** **设置 → 安全 → 修改密码**。修改后所有设备都会退出登录。

**已登录的设备：** **设置 → 会话** 会列出所有设备。可以 **撤销** 某个设备，或点击 **退出其他设备**。

**删除账户：** **设置 → 危险操作 → 删除账户**。账户会立即关闭：所有设备都会退出登录，API 密钥立即失效，文件会在 30 天后删除。邮箱地址、账户 ID 和账单记录会按 **隐私政策** 的说明保留。删除后你 **无法自行恢复**。

**注销账户不会退还余额。** 如需退回未使用的付费额度，请先申请退款：**账单 → 申请退款**（按退款政策处理）。账户关闭时剩余的余额将作废。账单问题请联系 **billing@wayjet.ai**。""",
    },
    "talk_to_human": {
        "en": """I can't connect you to a person from this chat yet, but here's how to reach the team:

- **Billing, refunds, or a charge you don't recognise:** email **billing@wayjet.ai**
- **Privacy or data requests:** email **privacy@wayjet.ai**
- **Anything else:** {support}

To get a quick answer, include your account email, what you were trying to do, and the request ID from **Activity** if there is one. **Never send your API key or password.**""",
        "zh": """目前还无法在这里直接转接人工，你可以通过以下方式联系团队：

- **账单、退款或不认识的扣费：** 发邮件到 **billing@wayjet.ai**
- **隐私或数据相关：** 发邮件到 **privacy@wayjet.ai**
- **其他问题：** {support}

为了更快得到回复，请附上账户邮箱、你想做的事情，以及 **活动** 中的请求 ID（如果有）。**请勿发送你的 API 密钥或密码。**""",
    },
}
