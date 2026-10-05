"""Questions worded differently from every example in dataset/intents.py, with the topic each should
reach. Do not copy these into intents.py: they measure how well the bot copes with new wording."""

PARAPHRASES = [
    ("ok how much i have", "check_balance"),
    ("how much credit do i have", "check_balance"),
    ("credit left?", "check_balance"),
    ("check money", "check_balance"),
    ("do i still have money", "check_balance"),
    ("how much funds remaining", "check_balance"),
    ("show me my credits", "check_balance"),
    ("我有多少钱", "check_balance"),
    ("还有多少额度", "check_balance"),
    ("how do i put money in", "add_credits"),
    ("i want to buy credit", "add_credits"),
    ("can i pay by visa", "add_credits"),
    ("my key not work", "api_errors"),
    ("cannot login", "account_settings"),
    ("how to make pic", "image_help"),
    ("how much is gpt-4o", "models_pricing"),
    ("where do i see what i spent", "explain_charge"),
    ("can i get my money back", "refund_request"),
    ("can i invite my friend", "team_workspace"),
    ("my app stopped working, says payment required", "out_of_balance_error"),
    ("too many request error", "rate_limit_error"),
    ("how to delete account", "account_settings"),
    ("i need to talk to someone", "talk_to_human"),
    ("how to use with cursor", "setup_tools"),
    ("generate a video from a photo", "video_help"),
    ("convert speech to text", "audio_help"),
    ("set monthly spending cap", "budgets_alerts"),
    ("is my data safe", "data_privacy"),
    ("enable 2 step verification", "account_security"),
    ("someone stole my key", "lost_api_key"),
    ("where to get token", "create_api_key"),
    ("use my own anthropic account", "byok"),
    ("钱不够了 请求失败", "out_of_balance_error"),
    ("怎么邀请别人", "team_workspace"),
    ("图片怎么编辑", "image_help"),
]

# Must not get a guide.
UNRELATED = [
    "what's 2+2",
    "recommend a good restaurant",
    "write a poem about love",
    "who is the president",
    "今天天气怎么样",
]
