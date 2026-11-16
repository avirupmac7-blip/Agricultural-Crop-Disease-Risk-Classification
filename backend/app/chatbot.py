"""Rule-based assistant grounded in crops.yaml (no external API, works offline, 3 languages).
It matches crop + disease names (in any supported language) and intent keywords."""
from . import registry

T = {
    "en": {"hello": "Hi! Ask me about a crop disease, e.g. 'tomato late blight treatment'.",
           "unknown": "I can help with tomato, potato, rice and wheat diseases. Try asking about a disease name or treatment.",
           "pick": "Which crop do you mean? I know: {crops}.",
           "list": "{crop} diseases I know: {ds}.",
           "risk": "Base risk of {d} in {c} is {r}/100. Risk rises at: {st}."},
    "hi": {"hello": "नमस्ते! किसी फसल रोग के बारे में पूछें, जैसे 'टमाटर पछेती झुलसा उपचार'।",
           "unknown": "मैं टमाटर, आलू, चावल और गेहूँ के रोगों में मदद कर सकता हूँ। रोग का नाम या उपचार पूछें।",
           "pick": "आप किस फसल की बात कर रहे हैं? मैं जानता हूँ: {crops}।",
           "list": "{crop} के रोग: {ds}।",
           "risk": "{c} में {d} का मूल जोखिम {r}/100 है। जोखिम इन अवस्थाओं में बढ़ता है: {st}।"},
    "kn": {"hello": "ನಮಸ್ಕಾರ! ಬೆಳೆ ರೋಗದ ಬಗ್ಗೆ ಕೇಳಿ, ಉದಾ. 'ಟೊಮೆಟೊ ತಡವಾದ ಅಂಗಮಾರಿ ಚಿಕಿತ್ಸೆ'.",
           "unknown": "ನಾನು ಟೊಮೆಟೊ, ಆಲೂಗಡ್ಡೆ, ಭತ್ತ ಮತ್ತು ಗೋಧಿ ರೋಗಗಳಿಗೆ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ರೋಗದ ಹೆಸರು ಅಥವಾ ಚಿಕಿತ್ಸೆ ಕೇಳಿ.",
           "pick": "ನೀವು ಯಾವ ಬೆಳೆ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೀರಿ? ನನಗೆ ತಿಳಿದಿರುವುದು: {crops}.",
           "list": "{crop} ರೋಗಗಳು: {ds}.",
           "risk": "{c} ನಲ್ಲಿ {d} ಮೂಲ ಅಪಾಯ {r}/100. ಈ ಹಂತಗಳಲ್ಲಿ ಅಪಾಯ ಹೆಚ್ಚು: {st}."},
}
GREET = ("hi", "hello", "hey", "नमस्ते", "ನಮಸ್ಕಾರ")
RISK_WORDS = ("risk", "danger", "serious", "जोखिम", "ख़तरा", "खतरा", "ಅಪಾಯ")


def _match_crop(msg: str):
    for c, cd in registry.crops().items():
        if c in msg or any(v.lower() in msg for v in cd["name"].values()):
            return c
    return None


def _match_disease(msg: str, crop: str | None):
    pool = [crop] if crop else list(registry.crops())
    for c in pool:
        for k, d in registry.crops()[c]["diseases"].items():
            if k == "healthy":
                continue
            names = [k.replace("_", " ")] + [v.lower() for v in d["name"].values()]
            if any(n in msg for n in names):
                return c, k
    return crop, None


def reply(message: str, lang: str = "en", context: dict | None = None) -> str:
    lang = lang if lang in T else "en"
    t, msg = T[lang], message.lower().strip()
    context = context or {}
    if not msg or msg in GREET:
        return t["hello"]
    crop = _match_crop(msg) or context.get("crop")
    crop, dis = _match_disease(msg, _match_crop(msg))
    if not dis and context.get("disease") and context.get("crop") and context["disease"] != "healthy":
        crop, dis = context["crop"], context["disease"]      # "what should I do?" about the last scan
    if crop and dis:
        d = registry.disease(crop, dis)
        name, cname = registry.pick(d["name"], lang), registry.pick(registry.crops()[crop]["name"], lang)
        if any(w in msg for w in RISK_WORDS):
            return t["risk"].format(d=name, c=cname, r=int(d["base_risk"] * 100),
                                    st=", ".join(d.get("peak_stages", [])) or "-")
        return f"{cname} - {name}: {registry.pick(d['advice'], lang)}"
    if crop:
        ds = [registry.pick(d["name"], lang) for k, d in registry.crops()[crop]["diseases"].items() if k != "healthy"]
        return t["list"].format(crop=registry.pick(registry.crops()[crop]["name"], lang), ds=", ".join(ds))
    return t["unknown"]
