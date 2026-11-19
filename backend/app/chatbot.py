"""Rule-based assistant grounded in crops.yaml (no external API, works offline, 3 languages).
It matches crop + disease names (in any supported language) and intent keywords."""
import re
from difflib import SequenceMatcher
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
    "bn": {"hello": "নমস্কার! ফসলের রোগ নিয়ে জিজ্ঞাসা করুন, যেমন 'টমেটো নাবি ধসা রোগের চিকিৎসা'।",
           "unknown": "আমি টমেটো, আলু, ধান ও গমের রোগ নিয়ে সাহায্য করতে পারি। রোগের নাম বা চিকিৎসা জিজ্ঞাসা করুন।",
           "pick": "আপনি কোন ফসলের কথা বলছেন? আমি জানি: {crops}।",
           "list": "{crop}-এর রোগ: {ds}।",
           "risk": "{c}-এ {d}-এর মূল ঝুঁকি {r}/100। এই পর্যায়গুলিতে ঝুঁকি বাড়ে: {st}।"},
    "kn": {"hello": "ನಮಸ್ಕಾರ! ಬೆಳೆ ರೋಗದ ಬಗ್ಗೆ ಕೇಳಿ, ಉದಾ. 'ಟೊಮೆಟೊ ತಡವಾದ ಅಂಗಮಾರಿ ಚಿಕಿತ್ಸೆ'.",
           "unknown": "ನಾನು ಟೊಮೆಟೊ, ಆಲೂಗಡ್ಡೆ, ಭತ್ತ ಮತ್ತು ಗೋಧಿ ರೋಗಗಳಿಗೆ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ರೋಗದ ಹೆಸರು ಅಥವಾ ಚಿಕಿತ್ಸೆ ಕೇಳಿ.",
           "pick": "ನೀವು ಯಾವ ಬೆಳೆ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೀರಿ? ನನಗೆ ತಿಳಿದಿರುವುದು: {crops}.",
           "list": "{crop} ರೋಗಗಳು: {ds}.",
           "risk": "{c} ನಲ್ಲಿ {d} ಮೂಲ ಅಪಾಯ {r}/100. ಈ ಹಂತಗಳಲ್ಲಿ ಅಪಾಯ ಹೆಚ್ಚು: {st}."},
}
ASK = {"en": "Your last scan found {d} on {c}. Do you want advice on that? Say yes, or ask about a crop or disease by name.",
       "hi": "आपके पिछले स्कैन में {c} पर {d} मिला था। क्या आप उसकी सलाह चाहते हैं? हाँ कहें, या फसल/रोग का नाम पूछें।",
       "kn": "ನಿಮ್ಮ ಹಿಂದಿನ ಸ್ಕ್ಯಾನ್‌ನಲ್ಲಿ {c} ಮೇಲೆ {d} ಕಂಡುಬಂದಿತ್ತು. ಅದರ ಸಲಹೆ ಬೇಕೇ? ಹೌದು ಎನ್ನಿ, ಅಥವಾ ಬೆಳೆ/ರೋಗದ ಹೆಸರು ಕೇಳಿ."}
ASK["bn"] = "আপনার আগের স্ক্যানে {c}-এ {d} পাওয়া গিয়েছিল। এর পরামর্শ চান? 'হ্যাঁ' বলুন, অথবা ফসল বা রোগের নাম লিখে জিজ্ঞাসা করুন।"
YES = ("yes", "yeah", "yep", "ok", "okay", "sure", "haan", "han", "हाँ", "हां", "जी", "ಹೌದು", "হ্যাঁ", "হাঁ", "জি")
# common words that sit close to crop names ("what" ~ "wheat", "price" ~ "rice")
NOT_NAMES = {"what", "that", "this", "when", "where", "which", "while", "price", "nice", "mice", "tell", "wheel", "white", "tomatoes"}
GREET = ("hi", "hello", "hey", "नमस्ते", "ನಮಸ್ಕಾರ", "নমস্কার", "হ্যালো")
RISK_WORDS = ("risk", "danger", "serious", "जोखिम", "ख़तरा", "खतरा", "ಅಪಾಯ", "ঝুঁকি", "বিপদ")


def _has(name: str, msg: str) -> bool:
    """True if `name` appears in msg, allowing a typo (e.g. 'tomatto', 'late blite')."""
    name = name.lower()
    if name in msg:
        return True
    if len(name) < 5 or not name.isascii():   # too short to guess, or Hindi/Kannada: exact only
        return False
    words = re.findall(r"[a-z]+", msg)
    n = len(name.split())
    for i in range(len(words) - n + 1):
        w = " ".join(words[i:i + n])
        if w in NOT_NAMES or w[0] != name[0]:
            continue
        if SequenceMatcher(None, name, w).ratio() >= 0.84:
            return True
    return False


def _match_crop(msg: str):
    for c, cd in registry.crops().items():
        if any(_has(n, msg) for n in [c.replace("_", " "), *cd["name"].values()]):
            return c
    return None


def _match_disease(msg: str, crop: str | None):
    pool = [crop] if crop else list(registry.crops())
    for c in pool:
        for k, d in registry.crops()[c]["diseases"].items():
            if k == "healthy":
                continue
            names = [k.replace("_", " "), *d["name"].values()]
            names += [n.replace("leaf ", "").replace(" leaf", "") for n in names if "leaf" in n.lower()]   # "wheat rust" ~ Leaf Rust
            if any(_has(n, msg) for n in names):
                return c, k
    return crop, None


def reply(message: str, lang: str = "en", context: dict | None = None) -> str:
    lang = lang if lang in T else "en"
    t, msg = T[lang], message.lower().strip()
    context = context or {}
    if not msg or msg in GREET:
        return t["hello"]
    crop = _match_crop(msg)
    crop, dis = _match_disease(msg, crop)
    last_ok = context.get("crop") in registry.crops() and context.get("disease") not in (None, "healthy")
    if not dis and last_ok and msg.strip(" .!") in YES:      # user confirmed the question we asked
        crop, dis = context["crop"], context["disease"]
    elif not dis and not crop and last_ok:                   # unclear what they mean: ask, don't guess
        c, k = context["crop"], context["disease"]
        return ASK[lang].format(d=registry.pick(registry.disease(c, k)["name"], lang),
                                c=registry.pick(registry.crops()[c]["name"], lang))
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
