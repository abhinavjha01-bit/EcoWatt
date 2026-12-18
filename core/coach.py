"""AI Energy Coach: LLM answers grounded in the user's own numbers, with an
offline rule-based fallback (English / Hindi / Marathi) so the demo never breaks."""
from __future__ import annotations

import os

import requests

LANGS = {"English": "en", "हिंदी (Hindi)": "hi", "मराठी (Marathi)": "mr"}

SYSTEM = (
    "You are EcoWatt, a friendly energy-saving coach for Indian homes and businesses. "
    "Answer ONLY using the user's data summary below plus general, well-established energy-efficiency "
    "knowledge. Quote rupee and kWh figures from the summary. Be concrete: name the appliance, the time, "
    "the setting, and the monthly rupee saving. Keep answers under 150 words, use short bullet points. "
    "Reply in {lang}."
)


def build_context(stats: dict) -> str:
    lines = [f"- {k}: {v}" for k, v in stats.items() if k != "findings"]
    lines.append("- Top waste findings (Rs/year):")
    for f in stats.get("findings", [])[:6]:
        lines.append(f"    * {f['title']}: Rs {f['rs_year']:,.0f}/yr, fix: {f['fix']}")
    return "\n".join(lines)


def ask_llm(question: str, stats: dict, lang: str, history: list[dict], cfg: dict) -> str | None:
    """OpenAI-compatible chat endpoint (works with OpenAI, Groq, OpenRouter, Gemini's OpenAI endpoint,
    local Ollama ...). Returns None if not configured or on failure."""
    key = cfg.get("api_key") or os.getenv("LLM_API_KEY")
    base = (cfg.get("base_url") or os.getenv("LLM_BASE_URL") or "").rstrip("/")
    model = cfg.get("model") or os.getenv("LLM_MODEL")
    if not (key and base and model):
        return None
    msgs = [{"role": "system", "content": SYSTEM.format(lang=lang) + "\n\nUSER DATA:\n" + build_context(stats)}]
    msgs += history[-6:] + [{"role": "user", "content": question}]
    try:
        r = requests.post(f"{base}/chat/completions", timeout=30,
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                          json={"model": model, "messages": msgs, "temperature": 0.3, "max_tokens": 500})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    except Exception as e:  # noqa: BLE001
        return f"_(LLM unavailable: {type(e).__name__}. Showing offline answer.)_\n\n" + offline_answer(question, stats, lang)


# ----------------------------------------------------------------------------- offline fallback
T = {
    "en": dict(
        bill="Your average bill is **Rs {bill:,.0f}/month** ({kwh:,.0f} kWh). The biggest driver is **{top_app}** "
             "({top_share:.0f}% of use). The bill was highest in **{peak_month}**.",
        save="Top 3 ways to cut your bill:\n{items}\n\nTogether: about **₹{total:,.0f}/year**.",
        when="Cheapest hours to run heavy appliances: **{cheap}** (solar hours). Avoid **{peak}** (evening peak, "
             "~{gap:.0f}% costlier and dirtier power).",
        ac="Set the AC to **24-25°C** and run the ceiling fan with it. Each +1°C saves ~6% of cooling energy. "
           "For you that is about **Rs {ac_rs:,.0f}/year** going from 22°C to 25°C.",
        solar="A **{kw} kWp** rooftop system would generate about **{gen:,.0f} kWh/year**, roughly {pct:.0f}% of your use. "
              "Try the What-If tab for payback.",
        forecast="Next 7 days: expected **{fc:,.0f} kWh** (about Rs {fc_rs:,.0f}). Highest day: **{fc_day}**.",
        default="I can help with: why your bill is high, how to save, best time to run appliances, AC settings, "
                "solar, or next week's forecast. Try: *'How can I save money?'*",
    ),
    "hi": dict(
        bill="आपका औसत बिल **₹{bill:,.0f}/माह** ({kwh:,.0f} यूनिट) है। सबसे ज़्यादा बिजली **{top_app}** में जाती है "
             "({top_share:.0f}%)। सबसे ज़्यादा बिल **{peak_month}** में आया।",
        save="बिल घटाने के 3 सबसे अच्छे तरीके:\n{items}\n\nकुल बचत: लगभग **₹{total:,.0f}/साल**।",
        when="भारी उपकरण चलाने का सबसे सस्ता समय: **{cheap}** (सोलर घंटे)। **{peak}** से बचें (शाम का पीक, "
             "~{gap:.0f}% महँगी बिजली)।",
        ac="AC को **24-25°C** पर रखें और साथ में पंखा चलाएँ। हर +1°C पर ~6% बिजली बचती है। "
           "22°C से 25°C करने पर आपकी बचत लगभग **₹{ac_rs:,.0f}/साल** होगी।",
        solar="**{kw} kW** रूफटॉप सोलर साल में लगभग **{gen:,.0f} यूनिट** बनाएगा, यानी आपकी खपत का ~{pct:.0f}%। "
              "What-If टैब में पेबैक देखें।",
        forecast="अगले 7 दिन: अनुमानित **{fc:,.0f} यूनिट** (लगभग ₹{fc_rs:,.0f})। सबसे ज़्यादा खपत: **{fc_day}**।",
        default="मैं इनमें मदद कर सकता हूँ: बिल ज़्यादा क्यों है, बचत कैसे करें, उपकरण कब चलाएँ, AC सेटिंग, "
                "सोलर, या अगले हफ़्ते का अनुमान। पूछें: *'पैसे कैसे बचाऊँ?'*",
    ),
    "mr": dict(
        bill="तुमचे सरासरी बिल **₹{bill:,.0f}/महिना** ({kwh:,.0f} युनिट) आहे. सर्वाधिक वीज **{top_app}** वापरते "
             "({top_share:.0f}%). सर्वात जास्त बिल **{peak_month}** मध्ये आले.",
        save="बिल कमी करण्याचे 3 उत्तम मार्ग:\n{items}\n\nएकूण बचत: सुमारे **₹{total:,.0f}/वर्ष**.",
        when="जड उपकरणे चालवण्याची सर्वात स्वस्त वेळ: **{cheap}** (सौर तास). **{peak}** टाळा (संध्याकाळचा पीक, "
             "~{gap:.0f}% महाग वीज).",
        ac="AC **24-25°C** वर ठेवा आणि सोबत पंखा चालवा. प्रत्येक +1°C ने ~6% वीज वाचते. "
           "22°C वरून 25°C केल्यास सुमारे **₹{ac_rs:,.0f}/वर्ष** बचत होईल.",
        solar="**{kw} kW** रूफटॉप सोलर वर्षाला सुमारे **{gen:,.0f} युनिट** तयार करेल, म्हणजे तुमच्या वापराच्या ~{pct:.0f}%. "
              "What-If टॅबमध्ये पेबॅक पहा.",
        forecast="पुढील 7 दिवस: अंदाजे **{fc:,.0f} युनिट** (सुमारे ₹{fc_rs:,.0f}). सर्वाधिक वापर: **{fc_day}**.",
        default="मी यात मदत करू शकतो: बिल जास्त का आहे, बचत कशी करावी, उपकरणे कधी चालवावीत, AC सेटिंग, "
                "सोलर, किंवा पुढच्या आठवड्याचा अंदाज. विचारा: *'पैसे कसे वाचवू?'*",
    ),
}

KEYWORDS = {
    "bill": ["bill", "high", "expensive", "why", "बिल", "ज़्यादा", "जास्त", "महंगा", "का"],
    "save": ["save", "reduce", "cut", "tip", "बचत", "बचा", "वाचव", "कम", "कमी"],
    "when": ["when", "time", "cheap", "hour", "schedule", "कब", "समय", "वेळ", "कधी"],
    "ac": ["ac", "air condition", "cool", "temperature", "एसी", "ठंड", "तापमान"],
    "solar": ["solar", "panel", "rooftop", "सोलर", "सौर"],
    "forecast": ["forecast", "next week", "predict", "tomorrow", "अनुमान", "अंदाज", "अगले", "पुढील"],
}


def offline_answer(q: str, s: dict, lang: str) -> str:
    code = LANGS.get(lang, "en") if lang in LANGS else ("hi" if "Hindi" in lang else "mr" if "Marathi" in lang else "en")
    t = T[code]
    ql = q.lower()
    intent = max(KEYWORDS, key=lambda k: sum(w in ql for w in KEYWORDS[k]))
    if not any(w in ql for w in KEYWORDS[intent]):
        intent = "default"
    items = "\n".join(f"{i+1}. **{f['title']}** → {f['fix']} (₹{f['rs_year']:,.0f}/yr)"
                      for i, f in enumerate(s["findings"][:3]))
    fmt = dict(s, items=items, total=sum(f["rs_year"] for f in s["findings"][:3]))
    return t[intent].format(**fmt)
