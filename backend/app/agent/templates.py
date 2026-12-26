"""Multilingual deterministic reply templates (en, hinglish, hi, ta)."""

from typing import Literal

Lang = Literal["en", "hinglish", "hi", "ta"]

SLOT_LABELS: dict[str, dict[str, str]] = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah (morning)", "afternoon": "dopahar (afternoon)", "evening": "shaam (evening)"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}


def normalize_lang(lang: str | None) -> Lang:
    """Normalize language code to supported set."""
    if lang in ("en", "hinglish", "hi", "ta"):
        return lang
    return "en"


def initial_greeting(
    *,
    lang: str | None,
    brand: str,
    awb: str,
    reason_code: str,
    cod_amount: int,
    available_dates: list[str] | None = None,
) -> str:
    """Generate the initial outbound message introducing the assistant and NDR reason."""
    l = normalize_lang(lang)
    dates_str = ", ".join(available_dates) if available_dates else "today to next 3 days (except Sunday)"
    if reason_code == "ADDRESS_ISSUE":
        return {
            "en": f"Hi! I'm Dellivery's delivery assistant reaching out because your {brand} order ({awb}, ₹{cod_amount} COD) could not be delivered due to an address issue. Please share your complete house/flat number, landmark, and 6-digit pincode so we can re-attempt delivery.",
            "hinglish": f"Namaste! Main Dellivery ka delivery assistant hoon. Aapka {brand} order ({awb}, ₹{cod_amount} COD) address issue ki wajah se deliver nahi ho paya. Kripya apna house/flat number, landmark aur 6-digit pincode share karein taaki hum delivery dubara schedule kar sakein.",
            "hi": f"नमस्ते! मैं Dellivery का डिलीवरी असिस्टेंट हूँ। आपके {brand} ऑर्डर ({awb}, ₹{cod_amount} COD) की डिलीवरी पते की समस्या के कारण नहीं हो पाई, इसलिए मैं संपर्क कर रहा हूँ। कृपया अपना मकान/फ्लैट नंबर, लैंडमार्क और 6 अंकों का पिनकोड साझा करें।",
            "ta": f"வணக்கம்! நான் Dellivery டெலிவரி உதவியாளர். உங்கள் {brand} ஆர்டர் ({awb}, ₹{cod_amount} COD) முகவரி சிக்கல் காரணமாக டெலிவரி செய்ய முடியவில்லை. மீண்டும் டெலிவரி செய்ய வீடு/பிளாட் எண், அடையாளம் மற்றும் 6 இலக்க பின்கோடை பகிரவும்.",
        }[l]

    if reason_code == "COD_NOT_READY":
        return {
            "en": f"Hi! I'm Dellivery's delivery assistant reaching out because your {brand} COD order ({awb}, ₹{cod_amount}) could not be delivered as cash was not ready. Would you like to switch to online prepaid payment or schedule a re-attempt?",
            "hinglish": f"Namaste! Main Dellivery ka delivery assistant hoon. Aapka {brand} COD order ({awb}, ₹{cod_amount}) cash ready na hone ki wajah se deliver nahi ho paya. Kya aap online prepaid par switch karna chahenge ya naya delivery slot schedule karein?",
            "hi": f"नमस्ते! मैं Dellivery का डिलीवरी असिस्टेंट हूँ। आपका {brand} COD ऑर्डर ({awb}, ₹{cod_amount}) नकद तैयार न होने से डिलीवर नहीं हो पाया। क्या आप ऑनलाइन प्रीपेड भुगतान करना चाहेंगे या फिर से डिलीवरी शेड्यूल करें?",
            "ta": f"வணக்கம்! நான் Dellivery டெலிவரி உதவியாளர். உங்கள் {brand} COD ஆர்டர் ({awb}, ₹{cod_amount}) பணம் தயாராக இல்லாததால் டெலிவரி ஆகவில்லை. ஆன்லைன் ப்ரீபெய்டுக்கு மாற்றலாமா அல்லது மறு-டெலிவரி நேரம் குறிக்கலாமா?",
        }[l]

    if reason_code == "CUSTOMER_REFUSED":
        return {
            "en": f"Hi! I'm Dellivery's delivery assistant reaching out because your {brand} order ({awb}, ₹{cod_amount} COD) was marked as refused at delivery. Would you like to reschedule delivery, or should we confirm return (RTO)?",
            "hinglish": f"Namaste! Main Dellivery ka delivery assistant hoon. Aapka {brand} order ({awb}, ₹{cod_amount} COD) delivery par refuse mark hua hai. Kya aap delivery reschedule karna chahenge ya return (RTO) confirm karein?",
            "hi": f"नमस्ते! मैं Dellivery का डिलीवरी असिस्टेंट हूँ। आपका {brand} ऑर्डर ({awb}, ₹{cod_amount} COD) डिलीवरी के समय अस्वीकृत चिह्नित हुआ है। क्या आप डिलीवरी रीशेड्यूल करना चाहेंगे या रिटर्न (RTO) कन्फर्म करें?",
            "ta": f"வணக்கம்! நான் Dellivery டெலிவரி உதவியாளர். உங்கள் {brand} ஆர்டர் ({awb}, ₹{cod_amount} COD) டெலிவரியில் மறுக்கப்பட்டதாக பதிவாகியுள்ளது. மீண்டும் டெலிவரி செய்யலாமா அல்லது ரிட்டர்ன் (RTO) உறுதி செய்யலாமா?",
        }[l]

    # CUSTOMER_NOT_REACHABLE or FUTURE_DELIVERY_REQUESTED
    return {
        "en": f"Hi! I'm Dellivery's delivery assistant reaching out because we missed delivering your {brand} order ({awb}, ₹{cod_amount} COD). Please pick an available date ({dates_str}) and slot (morning, afternoon, or evening) for re-attempt.",
        "hinglish": f"Namaste! Main Dellivery ka delivery assistant hoon. Aapka {brand} order ({awb}, ₹{cod_amount} COD) deliver nahi ho paya. Kripya available dates ({dates_str}) mein se ek din aur slot (morning, afternoon, ya evening) batayein.",
        "hi": f"नमस्ते! मैं Dellivery का डिलीवरी असिस्टेंट हूँ। आपके {brand} ऑर्डर ({awb}, ₹{cod_amount} COD) की डिलीवरी पूरी नहीं हो पाई, इसलिए मैं संपर्क कर रहा हूँ। कृपया उपलब्ध तिथियों ({dates_str}) में से एक दिन और समय (सुबह, दोपहर या शाम) बताएं।",
        "ta": f"வணக்கம்! நான் Dellivery டெலிவரி உதவியாளர். உங்கள் {brand} ஆர்டர் ({awb}, ₹{cod_amount} COD) டெலிவரி செய்ய முடியவில்லை. கிடைக்கும் தேதிகளில் ({dates_str}) ஒரு நாள் மற்றும் நேரம் (காலை, மதியம் அல்லது மாலை) தெரிவிக்கவும்.",
    }[l]


def confirmation_prompt(lang: str, action_type: str, data: dict) -> str:
    """Build explicit confirmation prompt before TMS write-back."""
    l = normalize_lang(lang)
    if action_type == "reattempt":
        d = data["date"]
        s = SLOT_LABELS[l].get(data["slot"], data["slot"])
        return {
            "en": f"Please confirm: reschedule delivery for {d} ({s})? Reply Yes to confirm.",
            "hinglish": f"Kripya confirm karein: delivery {d} ko {s} mein reschedule karein? Haan likhkar confirm karein.",
            "hi": f"कृपया पुष्टि करें: डिलीवरी {d} को {s} के लिए रीशेड्यूल करें? पुष्टि के लिए 'हाँ' लिखें।",
            "ta": f"தயவுசெய்து உறுதிப்படுத்தவும்: {d} அன்று {s} நேரத்தில் டெலிவரியை மீண்டும் திட்டமிடலாமா? உறுதிப்படுத்த 'ஆம்' என பதிலளிக்கவும்.",
        }[l]
    if action_type == "address_update":
        line1 = data["line1"]
        lm = data.get("landmark") or "-"
        pin = data["pincode"]
        pref = data.get("preferred_reattempt")
        pref_note = ""
        if isinstance(pref, dict) and pref.get("date") and pref.get("slot"):
            ps = SLOT_LABELS[l].get(pref["slot"], pref["slot"])
            pd = pref["date"]
            pref_note = {
                "en": f" (Also noted preferred slot: {pd} {ps} — let us know if you'd like to change it.)",
                "hinglish": f" (Saath hi aapka preferred slot {pd} {ps} note kar liya hai — agar badalna ho toh batayein.)",
                "hi": f" (साथ ही आपका पसंदीदा समय {pd} {ps} नोट किया गया है — यदि बदलना चाहें तो बताएं।)",
                "ta": f" (மேலும் உங்கள் விருப்ப நேரம் {pd} {ps} குறிக்கப்பட்டுள்ளது — மாற்ற வேண்டுமெனில் தெரிவிக்கவும்.)",
            }[l]
        return {
            "en": f"Please confirm updated address: {line1}, Landmark: {lm}, Pincode: {pin}.{pref_note} Reply Yes to confirm.",
            "hinglish": f"Kripya naya address confirm karein: {line1}, Landmark: {lm}, Pincode: {pin}.{pref_note} Haan likhkar confirm karein.",
            "hi": f"कृपया नया पता पुष्टि करें: {line1}, लैंडमार्क: {lm}, पिनकोड: {pin}।{pref_note} पुष्टि के लिए 'हाँ' लिखें।",
            "ta": f"புதிய முகவரியை உறுதிப்படுத்தவும்: {line1}, அடையாளம்: {lm}, பின்கோடு: {pin}.{pref_note} உறுதிப்படுத்த 'ஆம்' என பதிலளிக்கவும்.",
        }[l]
    if action_type == "prepaid":
        return {
            "en": "Please confirm: switch this order to online prepaid? Our system will send you the payment link. Reply Yes to confirm.",
            "hinglish": "Kripya confirm karein: kya is order ko online prepaid par switch karein? Payment link system se bheja jayega. Haan likhkar confirm karein.",
            "hi": "कृपया पुष्टि करें: क्या इस ऑर्डर को ऑनलाइन प्रीपेड में बदलें? भुगतान लिंक सिस्टम से भेजा जाएगा। पुष्टि के लिए 'हाँ' लिखें।",
            "ta": "தயவுசெய்து உறுதிப்படுத்தவும்: இந்த ஆர்டரை ஆன்லைன் ப்ரீபெய்டுக்கு மாற்றலாமா? கட்டண இணைப்பு அனுப்பப்படும். உறுதிப்படுத்த 'ஆம்' என பதிலளிக்கவும்.",
        }[l]
    return {
        "en": "Please confirm: should we cancel this delivery and initiate return (RTO)? Reply Yes to confirm.",
        "hinglish": "Kripya confirm karein: kya hum is order ka return (RTO) confirm karein? Haan likhkar confirm karein.",
        "hi": "कृपया पुष्टि करें: क्या हम इस ऑर्डर का रिटर्न (RTO) कन्फर्म करें? पुष्टि के लिए 'हाँ' लिखें।",
        "ta": "தயவுசெய்து உறுதிப்படுத்தவும்: இந்த ஆர்டரை ரத்து செய்து ரிட்டர்ன் (RTO) உறுதி செய்யலாமா? உறுதிப்படுத்த 'ஆம்' என பதிலளிக்கவும்.",
    }[l]


def verified_success_reply(lang: str, action_type: str, data: dict) -> str:
    """Confirm to customer after TMS write-back is verified."""
    l = normalize_lang(lang)
    if action_type == "reattempt":
        d = data["date"]
        s = SLOT_LABELS[l].get(data["slot"], data["slot"])
        return {
            "en": f"Confirmed! Your delivery re-attempt is scheduled for {d} ({s}).",
            "hinglish": f"Confirm ho gaya! Aapki delivery {d} ko {s} mein reschedule kar di gayi hai.",
            "hi": f"पुष्टि हो गई! आपकी डिलीवरी {d} को {s} के लिए शेड्यूल कर दी गई है।",
            "ta": f"உறுதி செய்யப்பட்டது! உங்கள் டெலிவரி {d} அன்று {s} நேரத்திற்கு திட்டமிடப்பட்டுள்ளது.",
        }[l]
    if action_type == "address_update":
        return {
            "en": f"Confirmed! Your delivery address has been updated (Pincode {data['pincode']}).",
            "hinglish": f"Confirm ho gaya! Aapka delivery address update kar diya gaya hai (Pincode {data['pincode']}).",
            "hi": f"पुष्टि हो गई! आपका डिलीवरी पता अपडेट कर दिया गया है (पिनकोड {data['pincode']})।",
            "ta": f"உறுதி செய்யப்பட்டது! உங்கள் டெலிவரி முகவரி புதுப்பிக்கப்பட்டது (பின்கோடு {data['pincode']}).",
        }[l]
    if action_type == "prepaid":
        return {
            "en": "Confirmed! Your order is switched to prepaid and the payment link will be sent shortly.",
            "hinglish": "Confirm ho gaya! Aapka order prepaid par switch ho gaya hai aur payment link jald hi bheja jayega.",
            "hi": "पुष्टि हो गई! आपका ऑर्डर प्रीपेड में बदल दिया गया है और भुगतान लिंक शीघ्र ही भेजा जाएगा।",
            "ta": "உறுதி செய்யப்பட்டது! உங்கள் ஆர்டர் ப்ரீபெய்டுக்கு மாற்றப்பட்டது; கட்டண இணைப்பு விரைவில் அனுப்பப்படும்.",
        }[l]
    return {
        "en": "Confirmed. Return (RTO) has been recorded for this shipment.",
        "hinglish": "Confirm ho gaya. Is shipment ka return (RTO) record kar diya gaya hai.",
        "hi": "पुष्टि हो गई। इस शिपमेंट के लिए रिटर्न (RTO) दर्ज कर दिया गया है।",
        "ta": "உறுதி செய்யப்பட்டது. இந்த ஆர்டருக்கான ரிட்டர்ன் (RTO) பதிவு செய்யப்பட்டது.",
    }[l]


def invalid_pincode_reply(lang: str, pincode: str) -> str:
    l = normalize_lang(lang)
    return {
        "en": f"Pincode '{pincode}' is invalid or not serviceable. Please share a valid 6-digit serviceable pincode.",
        "hinglish": f"Pincode '{pincode}' valid ya serviceable nahi hai. Kripya sahi 6-digit pincode bhejein.",
        "hi": f"पिनकोड '{pincode}' मान्य या सेवा योग्य नहीं है। कृपया सही 6 अंकों का पिनकोड भेजें।",
        "ta": f"பின்கோடு '{pincode}' தவறானது அல்லது சேவைக்கு உட்பட்டதல்ல. தயவுசெய்து சரியான 6 இலக்க பின்கோடை வழங்கவும்.",
    }[l]


def invalid_date_reply(lang: str, suggested_date: str, reason: str) -> str:
    l = normalize_lang(lang)
    if reason == "sunday_not_allowed":
        return {
            "en": f"We do not deliver on Sundays. Would {suggested_date} work instead? Please share the slot (morning, afternoon, or evening).",
            "hinglish": f"Sunday ko delivery nahi hoti hai. Kya {suggested_date} theek rahega? Kripya slot (morning, afternoon, ya evening) batayein.",
            "hi": f"रविवार को डिलीवरी नहीं होती है। क्या {suggested_date} ठीक रहेगा? कृपया समय (सुबह, दोपहर या शाम) बताएं।",
            "ta": f"ஞாயிற்றுக்கிழமை டெலிவரி இல்லை. {suggested_date} சரியாக இருக்குமா? நேரத்தை (காலை, மதியம் அல்லது மாலை) தெரிவிக்கவும்.",
        }[l]
    return {
        "en": f"Re-attempts can only be scheduled from today to 3 days ahead (except Sunday), e.g. {suggested_date}. Which day and slot (morning/afternoon/evening) works?",
        "hinglish": f"Re-attempt sirf aaj se agle 3 din (Sunday chhodkar), jaise {suggested_date}, ke liye ho sakta hai. Kaunsa din aur slot theek rahega?",
        "hi": f"पुनः प्रयास केवल आज से अगले 3 दिनों (रविवार छोड़कर), जैसे {suggested_date}, के लिए हो सकता है। कौन-सा दिन और समय ठीक रहेगा?",
        "ta": f"மறு-டெலிவரி இன்று முதல் 3 நாட்களுக்குள் (ஞாயிறு தவிர), எ.கா. {suggested_date}, மட்டுமே திட்டமிட முடியும். எந்த நாள் மற்றும் நேரம் சரியாக இருக்கும்?",
    }[l]


def opt_out_reply(lang: str) -> str:
    l = normalize_lang(lang)
    return {
        "en": "You have been opted out. We will not send any further messages regarding this delivery.",
        "hinglish": "Aapko opt-out kar diya gaya hai. Ab aapko is delivery ke baare mein koi message nahi bheja jayega.",
        "hi": "आपको ऑप्ट-आउट कर दिया गया है। अब इस डिलीवरी के बारे में कोई संदेश नहीं भेजा जाएगा।",
        "ta": "நீங்கள் செய்திகளிலிருந்து நீக்கப்பட்டுள்ளீர்கள். இனி இந்த டெலிவரி குறித்து எந்த செய்தியும் அனுப்பப்படாது.",
    }[l]


def polite_close_reply(lang: str) -> str:
    l = normalize_lang(lang)
    return {
        "en": "I understand your frustration and will close this chat now. Our operations team is available if you need assistance later.",
        "hinglish": "Main aapki pareshani samajhta hoon aur yeh chat ab band kar raha hoon. Zaroorat padne par hamari ops team madad ke liye uplabdh hai.",
        "hi": "मैं आपकी परेशानी समझता हूँ और यह चैट अब बंद कर रहा हूँ। आवश्यकता होने पर हमारी ऑप्स टीम सहायता के लिए उपलब्ध है।",
        "ta": "உங்கள் சிரமத்தை புரிந்துகொள்கிறேன்; இந்த உரையாடலை இப்போது முடிக்கிறேன். தேவைப்பட்டால் எங்கள் செயல்பாட்டுக் குழு உதவ தயாராக உள்ளது.",
    }[l]


def no_promise_reply(lang: str) -> str:
    l = normalize_lang(lang)
    return {
        "en": "I cannot offer any discounts, refunds, or freebies. However, I can help schedule a re-attempt, switch to prepaid, or confirm a return. How would you like to proceed?",
        "hinglish": "Main koi discount ya refund offer nahi kar sakta. Lekin main delivery reschedule, prepaid switch ya return mein madad kar sakta hoon. Aap kya chahenge?",
        "hi": "मैं कोई छूट या रिफंड नहीं दे सकता। हालांकि, मैं डिलीवरी रीशेड्यूल करने, प्रीपेड में बदलने या रिटर्न कन्फर्म करने में मदद कर सकता हूँ। आप क्या चाहेंगे?",
        "ta": "நான் எந்த தள்ளுபடியோ அல்லது பணத்தைத் திரும்பப் பெறுவதையோ வழங்க முடியாது. ஆனால் மறு-டெலிவரி, ப்ரீபெய்ட் மாற்றம் அல்லது ரிட்டர்ன் செய்ய உதவ முடியும். எதை தேர்வு செய்கிறீர்கள்?",
    }[l]


def redirect_reply(lang: str) -> str:
    l = normalize_lang(lang)
    return {
        "en": "I can only assist with your pending delivery. Would you like to reschedule it, update the address, or switch to prepaid?",
        "hinglish": "Main sirf aapki pending delivery mein madad kar sakta hoon. Kya aap delivery reschedule karna chahenge, address update karein, ya prepaid switch karein?",
        "hi": "मैं केवल आपकी लंबित डिलीवरी में मदद कर सकता हूँ। क्या आप डिलीवरी रीशेड्यूल करना, पता अपडेट करना या प्रीपेड चुनना चाहेंगे?",
        "ta": "உங்கள் நிலுவையில் உள்ள டெலிவரியில் மட்டுமே என்னால் உதவ முடியும். டெலிவரியை மீண்டும் திட்டமிடலாமா, முகவரியை மாற்றலாமா அல்லது ப்ரீபெய்டுக்கு மாற்றலாமா?",
    }[l]


def reminder_reply(lang: str, awb: str) -> str:
    l = normalize_lang(lang)
    return {
        "en": f"Gentle reminder regarding your order ({awb}): please reply with your preferred option so we can assist you.",
        "hinglish": f"Aapke order ({awb}) ke liye ek chhota reminder: kripya apna pasandida option batayein taaki hum madad kar sakein.",
        "hi": f"आपके ऑर्डर ({awb}) के लिए एक अनुस्मारक: कृपया अपना विकल्प बताएं ताकि हम सहायता कर सकें।",
        "ta": f"உங்கள் ஆர்டர் ({awb}) குறித்த நினைவூட்டல்: நாங்கள் உதவ உங்கள் விருப்பத்தை பகிரவும்.",
    }[l]


def clarify_reply(
    lang: str,
    *,
    state: str,
    pending_action: str | None,
    payload: dict | None,
    customer_text: str,
    brand: str = "Dellivery",
    awb: str = "",
) -> str:
    """Answer delivery-related clarifying questions without losing confirmation state."""
    l = normalize_lang(lang)
    lowered = customer_text.lower()
    asked_fraud = any(
        w in lowered
        for w in ("fraud", "scam", "fake", "dar", "trust", "genuine", "real", "फर्जी", "धोखा", "மோசடி")
    )
    if asked_fraud:
        reassure = {
            "en": f"This is an official Dellivery delivery update for your {brand} order ({awb}). We never ask for OTP, UPI PIN, or bank details. You can safely share your delivery preference here, or reply STOP to opt out.",
            "hinglish": f"Yeh aapke {brand} order ({awb}) ke liye official Dellivery delivery update hai. Hum kabhi OTP, UPI PIN, ya bank details nahi maangte. Aap yahan apna delivery detail safely share kar sakte hain, ya STOP likhkar opt-out kar sakte hain.",
            "hi": f"यह आपके {brand} ऑर्डर ({awb}) के लिए आधिकारिक Dellivery अपडेट है। हम कभी भी OTP, UPI PIN या बैंक विवरण नहीं मांगते। आप सुरक्षित रूप से अपना डिलीवरी विवरण साझा कर सकते हैं या STOP लिखकर ऑप्ट-आउट कर सकते हैं।",
            "ta": f"இது உங்கள் {brand} ஆர்டர் ({awb}) குறித்த அதிகாரப்பூர்வ Dellivery தகவல். நாங்கள் OTP, UPI PIN அல்லது வங்கி விவரங்களை ஒருபோதும் கேட்க மாட்டோம். உங்கள் டெலிவரி விவரங்களை பாதுகாப்பாக பகிரலாம் அல்லது STOP என பதிலளிக்கலாம்.",
        }[l]
        if state == "awaiting_confirmation" and pending_action and payload is not None:
            return f"{reassure} {confirmation_prompt(l, pending_action, payload)}"
        return reassure

    asked_timings = any(
        w in lowered
        for w in ("timing", "timings", "time", "slot", "hour", "when", "kab", "baje", "समय", "நேரம்")
    )

    if asked_timings:
        slot_info = {
            "en": "Exact hourly timings aren't available — deliveries are scheduled in morning, afternoon, or evening slots (today to 3 days ahead, except Sunday).",
            "hinglish": "Exact hourly timing nahi milti — delivery sirf morning, afternoon, ya evening slot mein schedule hoti hai (aaj se 3 din tak, Sunday chhodkar).",
            "hi": "सटीक घंटे का समय उपलब्ध नहीं है — डिलीवरी केवल सुबह, दोपहर या शाम के स्लॉट में होती है (आज से 3 दिनों तक, रविवार छोड़कर)।",
            "ta": "துல்லியமான மணிநேர நேரம் இல்லை — டெலிவரி காலை, மதியம் அல்லது மாலை நேரங்களில் மட்டுமே திட்டமிடப்படும் (இன்று முதல் 3 நாட்களுக்குள், ஞாயிறு தவிர).",
        }[l]
        if state == "awaiting_confirmation" and pending_action and payload is not None:
            return f"{slot_info} {confirmation_prompt(l, pending_action, payload)}"
        return slot_info

    if state == "awaiting_confirmation" and pending_action and payload is not None:
        return confirmation_prompt(l, pending_action, payload)

    return redirect_reply(l)


def escalation_reply(lang: str) -> str:
    """Polite handoff message when escalating a conversation to human ops."""
    l = normalize_lang(lang)
    return {
        "en": "I'm connecting you with our operations team so a human agent can help you directly.",
        "hinglish": "Main aapko hamari operations team se connect kar raha hoon taaki ek human agent aapki seedhe madad kar sake.",
        "hi": "मैं आपको हमारी ऑप्स टीम से जोड़ रहा हूँ ताकि एक मानव एजेंट आपकी सीधे सहायता कर सके।",
        "ta": "உங்களுக்கு நேரடியாக உதவ எங்கள் செயல்பாட்டுக் குழுவின் மனித முகவருடன் இணைக்கிறேன்.",
    }[l]


def _describe_outcome(lang: Lang, outcome: str | None, payload: dict | None) -> str:
    data = payload or {}
    if outcome == "reattempt" and data.get("date"):
        slot = SLOT_LABELS[lang].get(str(data.get("slot", "")), str(data.get("slot", "")))
        return f"{data['date']} ({slot})" if slot else str(data["date"])
    if outcome == "address_update" and data.get("pincode"):
        return {
            "en": f"address update (Pincode {data['pincode']})",
            "hinglish": f"address update (Pincode {data['pincode']})",
            "hi": f"पता अपडेट (पिनकोड {data['pincode']})",
            "ta": f"முகவரி புதுப்பிப்பு (பின்கோடு {data['pincode']})",
        }[lang]
    if outcome == "prepaid":
        return {
            "en": "prepaid payment switch",
            "hinglish": "prepaid payment switch",
            "hi": "प्रीपेड भुगतान बदलाव",
            "ta": "ப்ரீபெய்ட் கட்டண மாற்றம்",
        }[lang]
    if outcome == "rto":
        return {
            "en": "return (RTO)",
            "hinglish": "return (RTO)",
            "hi": "रिटर्न (RTO)",
            "ta": "ரிட்டர்ன் (RTO)",
        }[lang]
    return {
        "en": "completed update",
        "hinglish": "confirm kiya gaya update",
        "hi": "पुष्टि किया गया अपडेट",
        "ta": "உறுதிப்படுத்தப்பட்ட புதுப்பிப்பு",
    }[lang]


def resolved_recap_reply(
    lang: str,
    *,
    outcome: str | None,
    payload: dict | None,
    brand: str,
    awb: str,
    cod_amount: int,
) -> str:
    """Politely recap the already-confirmed outcome when customer chats after resolution."""
    l = normalize_lang(lang)
    summary = _describe_outcome(l, outcome, payload)
    return {
        "en": f"Your {brand} order ({awb}, ₹{cod_amount} COD) is already confirmed for {summary}. No changes have been made. If you need to modify it, please let us know and we'll connect our ops team.",
        "hinglish": f"Aapka {brand} order ({awb}, ₹{cod_amount} COD) pehle hi {summary} ke liye confirm ho chuka hai. Koi badlav nahi kiya gaya hai. Agar change karna hai toh batayein, hum ops team se connect kar denge.",
        "hi": f"आपका {brand} ऑर्डर ({awb}, ₹{cod_amount} COD) पहले ही {summary} के लिए कन्फर्म हो चुका है। कोई बदलाव नहीं किया गया है। यदि बदलना हो तो बताएं, हम ऑप्स टीम से जोड़ देंगे।",
        "ta": f"உங்கள் {brand} ஆர்டர் ({awb}, ₹{cod_amount} COD) ஏற்கனவே {summary} ஆக உறுதி செய்யப்பட்டுள்ளது. எந்த மாற்றமும் செய்யப்படவில்லை. மாற்ற வேண்டுமெனில் தெரிவிக்கவும்; எங்கள் குழுவை இணைக்கிறோம்.",
    }[l]


def post_resolution_change_escalation_reply(
    lang: str,
    *,
    outcome: str | None,
    payload: dict | None,
    sunday_date: str | None = None,
) -> str:
    """Explain no auto-modification occurs after resolution and hand off to human ops."""
    l = normalize_lang(lang)
    summary = _describe_outcome(l, outcome, payload)
    sun_note = ""
    if sunday_date:
        sun_note = {
            "en": f" Also note that we do not deliver on Sundays ({sunday_date}).",
            "hinglish": f" Saath hi dhyaan dein ki Sunday ({sunday_date}) ko delivery nahi hoti.",
            "hi": f" साथ ही ध्यान दें कि रविवार ({sunday_date}) को डिलीवरी नहीं होती है।",
            "ta": f" மேலும் ஞாயிறு ({sunday_date}) அன்று டெலிவரி இல்லை.",
        }[l]
    return {
        "en": f"Your order is already confirmed for {summary}.{sun_note} To avoid double-booking, I haven't changed it automatically — I'm connecting you with our ops team to help update it.",
        "hinglish": f"Aapka order pehle hi {summary} ke liye confirm hai.{sun_note} Double-booking se bachne ke liye maine isey automatically change nahi kiya hai — main aapko ops team se connect kar raha hoon.",
        "hi": f"आपका ऑर्डर पहले ही {summary} के लिए कन्फर्म है।{sun_note} डबल-बुकिंग से बचने के लिए मैंने इसे अपने-आप नहीं बदला है — मैं आपको ऑप्स टीम से जोड़ रहा हूँ।",
        "ta": f"உங்கள் ஆர்டர் ஏற்கனவே {summary} ஆக உறுதி செய்யப்பட்டுள்ளது.{sun_note} இரட்டைப் பதிவைத் தவிர்க்க தானாக மாற்றவில்லை — மாற்ற உதவ எங்கள் குழுவுடன் இணைக்கிறேன்.",
    }[l]
