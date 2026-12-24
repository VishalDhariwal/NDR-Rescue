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
) -> str:
    """Generate the initial outbound message tailored to NDR reason and language."""
    l = normalize_lang(lang)
    if reason_code == "ADDRESS_ISSUE":
        return {
            "en": f"Hi! Your {brand} order ({awb}) could not be delivered due to an address issue. Please share your complete house/flat number, landmark, and 6-digit pincode.",
            "hinglish": f"Namaste! Aapka {brand} order ({awb}) address issue ki wajah se deliver nahi ho paya. Kripya apna house/flat number, landmark aur 6-digit pincode bhejein.",
            "hi": f"नमस्ते! आपका {brand} ऑर्डर ({awb}) पते की समस्या के कारण डिलीवर नहीं हो पाया। कृपया अपना मकान/फ्लैट नंबर, लैंडमार्क और 6 अंकों का पिनकोड साझा करें।",
            "ta": f"வணக்கம்! உங்கள் {brand} ஆர்டர் ({awb}) முகவரி சிக்கல் காரணமாக டெலிவரி செய்ய முடியவில்லை. தயவுசெய்து வீடு/பிளாட் எண், அடையாளம் (landmark) மற்றும் 6 இலக்க பின்கோடை பகிரவும்.",
        }[l]

    if reason_code == "COD_NOT_READY":
        return {
            "en": f"Hi! Delivery for your {brand} COD order ({awb}, ₹{cod_amount}) failed as cash was not ready. Would you like to switch to online prepaid payment or schedule a re-attempt?",
            "hinglish": f"Namaste! Aapka {brand} COD order ({awb}, ₹{cod_amount}) cash ready na hone ki wajah se deliver nahi ho paya. Kya aap online prepaid payment karna chahenge ya naya delivery slot schedule karein?",
            "hi": f"नमस्ते! आपका {brand} COD ऑर्डर ({awb}, ₹{cod_amount}) नकद तैयार न होने से डिलीवर नहीं हो पाया। क्या आप ऑनलाइन प्रीपेड भुगतान करना चाहेंगे या फिर से डिलीवरी शेड्यूल करें?",
            "ta": f"வணக்கம்! உங்கள் {brand} COD ஆர்டர் ({awb}, ₹{cod_amount}) பணம் தயாராக இல்லாததால் டெலிவரி ஆகவில்லை. ஆன்லைன் ப்ரீபெய்டுக்கு மாற்றலாமா அல்லது மறு-டெலிவரி நேரம் குறிக்கலாமா?",
        }[l]

    if reason_code == "CUSTOMER_REFUSED":
        return {
            "en": f"Hi! Your {brand} order ({awb}) was marked as refused at delivery. Would you like to reschedule delivery, or should we confirm return (RTO)?",
            "hinglish": f"Namaste! Aapka {brand} order ({awb}) delivery par refuse mark hua hai. Kya aap delivery reschedule karna chahenge ya return (RTO) confirm karein?",
            "hi": f"नमस्ते! आपका {brand} ऑर्डर ({awb}) डिलीवरी के समय अस्वीकृत चिह्नित हुआ है। क्या आप डिलीवरी रीशेड्यूल करना चाहेंगे या रिटर्न (RTO) कन्फर्म करें?",
            "ta": f"வணக்கம்! உங்கள் {brand} ஆர்டர் ({awb}) டெலிவரியில் மறுக்கப்பட்டதாக பதிவாகியுள்ளது. மீண்டும் டெலிவரி செய்யலாமா அல்லது ரிட்டர்ன் (RTO) உறுதி செய்யலாமா?",
        }[l]

    # CUSTOMER_NOT_REACHABLE or FUTURE_DELIVERY_REQUESTED
    return {
        "en": f"Hi! We missed delivering your {brand} order ({awb}). Please share a convenient day (today to next 3 days, except Sunday) and slot (morning, afternoon, or evening) for re-attempt.",
        "hinglish": f"Namaste! Aapka {brand} order ({awb}) deliver nahi ho paya. Kripya agle 3 din (Sunday chhodkar) mein koi din aur slot (morning, afternoon, ya evening) batayein.",
        "hi": f"नमस्ते! आपका {brand} ऑर्डर ({awb}) डिलीवर नहीं हो पाया। कृपया आज से अगले 3 दिनों (रविवार को छोड़कर) में कोई दिन और समय (सुबह, दोपहर या शाम) बताएं।",
        "ta": f"வணக்கம்! உங்கள் {brand} ஆர்டர் ({awb}) டெலிவரி செய்ய முடியவில்லை. இன்று முதல் அடுத்த 3 நாட்களுக்குள் (ஞாயிறு தவிர) ஒரு நாள் மற்றும் நேரம் (காலை, மதியம் அல்லது மாலை) தெரிவிக்கவும்.",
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
        return {
            "en": f"Please confirm updated address: {line1}, Landmark: {lm}, Pincode: {pin}. Reply Yes to confirm.",
            "hinglish": f"Kripya naya address confirm karein: {line1}, Landmark: {lm}, Pincode: {pin}. Haan likhkar confirm karein.",
            "hi": f"कृपया नया पता पुष्टि करें: {line1}, लैंडमार्क: {lm}, पिनकोड: {pin}। पुष्टि के लिए 'हाँ' लिखें।",
            "ta": f"புதிய முகவரியை உறுதிப்படுத்தவும்: {line1}, அடையாளம்: {lm}, பின்கோடு: {pin}. உறுதிப்படுத்த 'ஆம்' என பதிலளிக்கவும்.",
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
