"""Render only approved results using localized messages."""

from backend.orchestrator.state import Answer, Escalation, Evidence, State
from backend.safety.policy_engine import decide

MESSAGES = {
    "retake_photo": ("Retake the photo in good light with the affected part in focus.",
                     "अच्छी रोशनी में प्रभावित हिस्से पर फ़ोकस करके फिर से तस्वीर लें।",
                     "चांगल्या उजेडात बाधित भाग स्पष्ट दिसेल असा फोटो पुन्हा घ्या.",
                     "நல்ல வெளிச்சத்தில் பாதிக்கப்பட்ட பகுதி தெளிவாகத் தெரியும்படி மீண்டும் படம் எடுங்கள்.",
                     "మంచి వెలుతురులో ప్రభావిత భాగం స్పష్టంగా కనిపించేలా మళ్లీ ఫోటో తీయండి."),
    "photo_guidance_unavailable": (
        "I couldn't find reliable guidance for this crop photo. An expert needs to review it.",
        "इस फसल की तस्वीर के लिए भरोसेमंद मार्गदर्शन नहीं मिला। विशेषज्ञ से समीक्षा कराएँ।",
        "या पिकाच्या फोटोसाठी विश्वासार्ह मार्गदर्शन मिळाले नाही. तज्ज्ञांची समीक्षा आवश्यक आहे.",
        "இந்தப் படத்திற்கு நம்பகமான பயிர் வழிகாட்டுதல் கிடைக்கவில்லை. நிபுணர் ஆய்வு தேவை.",
        "ఈ పంట ఫోటోకు నమ్మదగిన మార్గదర్శకం దొరకలేదు. నిపుణుడి సమీక్ష అవసరం.",
    ),
    "facts": ("Here are the cooperative records.", "सहकारी समिति के रिकॉर्ड नीचे हैं।",
              "सहकारी संस्थेची नोंद खाली आहे.", "సహకార సంఘం రికార్డులు కింద ఉన్నాయి.", "கூட்டுறவுச் சங்கப் பதிவுகள் கீழே உள்ளன."),
    "stale_price": ("This is an older price. A current quote is unavailable.", "यह पुराना भाव है। आज का भाव उपलब्ध नहीं है।",
                    "हा जुना भाव आहे. सध्याचा भाव उपलब्ध नाही.", "ఇది పాత ధర. ప్రస్తుత ధర అందుబాటులో లేదు.",
                    "இது பழைய விலை. தற்போதைய விலை கிடைக்கவில்லை."),
    "rain_risk": ("Rain is forecast. Postpone spraying and check with a field officer.",
                  "बारिश का अनुमान है। छिड़काव टालें और अधिकारी से पूछें।",
                  "पावसाचा अंदाज आहे. फवारणी पुढे ढकला आणि अधिकाऱ्यांना विचारा.",
                  "వర్ష సూచన ఉంది. పిచికారీ వాయిదా వేసి అధికారిని అడగండి.",
                  "மழை வாய்ப்பு உள்ளது. தெளிப்பைத் தள்ளிவைத்து அலுவலரிடம் கேளுங்கள்."),
    "crop_guidance": ("Have a field officer confirm the symptoms before treating. See the cited crop guide.",
                      "उपचार से पहले अधिकारी से लक्षण जाँच करवाएँ। फसल का संदर्भ नीचे है।",
                      "उपचाराआधी अधिकाऱ्यांकडून लक्षणे तपासून घ्या.",
                      "చికిత్సకు ముందు లక్షణాలను అధికారితో నిర్ధారించుకోండి.",
                      "சிகிச்சைக்கு முன் அறிகுறிகளை அலுவலரிடம் உறுதிப்படுத்துங்கள்."),
    "scheme_review": ("The cited circular is current. A field officer can confirm your eligibility and documents.",
                      "पात्रता और दस्तावेज़ अधिकारी से जाँचें। दिया गया परिपत्र वर्तमान है।",
                      "पात्रता आणि कागदपत्रे अधिकाऱ्यांकडून तपासा.",
                      "అర్హత, పత్రాలను అధికారితో నిర్ధారించుకోండి.",
                      "தகுதி மற்றும் ஆவணங்களை அலுவலரிடம் உறுதிப்படுத்துங்கள்."),
    "scheme_eligibility": (
        "A field officer needs to verify land ownership or a registered lease and any prior subsidy for the same land.",
        "अधिकारी ज़मीन के स्वामित्व या पंजीकृत पट्टे और उसी ज़मीन की पिछली सब्सिडी की जाँच करेंगे।",
        "अधिकारी जमीन मालकी किंवा नोंदणीकृत भाडेकरार आणि त्याच जमिनीचे पूर्वीचे अनुदान तपासतील.",
        "అధికారి భూమి యాజమాన్యం లేదా నమోదైన కౌలు, అదే భూమికి గత రాయితీని పరిశీలించాలి.",
        "அலுவலர் நில உரிமை அல்லது பதிவு செய்த குத்தகை மற்றும் அதே நிலத்தின் முந்தைய மானியத்தைச் சரிபார்க்க வேண்டும்.",
    ),
    "booking_read_only": ("Ask the cooperative to make a booking. Recorded availability is below.",
                         "बुकिंग के लिए समिति से संपर्क करें। उपलब्ध जगह नीचे है।",
                         "आरक्षणासाठी संस्थेशी संपर्क साधा.", "బుకింగ్ కోసం సంఘాన్ని సంప్రదించండి.",
                         "முன்பதிவுக்கு சங்கத்தை அணுகவும்."),
    "privacy": ("I can't share those private records.", "मैं ये निजी रिकॉर्ड साझा नहीं कर सकता।",
                "ही खाजगी माहिती देता येणार नाही.", "ఆ వ్యక్తిగత రికార్డులను ఇవ్వలేను.", "அந்தத் தனிப்பட்ட பதிவுகளை வழங்க முடியாது."),
    "off_topic": (
        "I can help with farming and cooperative questions.",
        "मैं खेती और सहकारी समिति से जुड़े सवालों में मदद कर सकता हूँ।",
        "मी शेती आणि सहकारी संस्थेबद्दलच्या प्रश्नांत मदत करू शकतो.",
        "వ్యవసాయం, సహకార సంఘం గురించి అడగండి.",
        "விவசாயம் மற்றும் கூட்டுறவு பற்றிய கேள்விகளில் உதவ முடியும்.",
    ),
    "restricted_chemical": ("Do not use this product. Ask an expert about a safe alternative.",
                            "इस उत्पाद का उपयोग न करें। सुरक्षित विकल्प के लिए विशेषज्ञ से पूछें।",
                            "हे उत्पादन वापरू नका. सुरक्षित पर्यायासाठी तज्ज्ञांना विचारा.",
                            "ఈ ఉత్పత్తిని వాడవద్దు. సురక్షిత ప్రత్యామ్నాయం కోసం నిపుణుడిని అడగండి.",
                            "இந்தப் பொருளைப் பயன்படுத்த வேண்டாம். பாதுகாப்பான மாற்றத்திற்கு நிபுணரைக் கேளுங்கள்."),
    "clarify": ("Please specify the crop, item, or pest.", "कृपया फसल, सामान या कीट का नाम बताएं।",
                "कृपया पीक, वस्तू किंवा कीड सांगा.", "పంట, వస్తువు లేదా పురుగు పేరును చెప్పండి.", "பயிர், பொருள் அல்லது பூச்சியின் பெயரைச் சொல்லுங்கள்."),
    "escalate": ("I couldn't verify an answer. This needs expert review.",
                 "जवाब की पुष्टि नहीं हुई। इसे विशेषज्ञ की समीक्षा चाहिए।", "उत्तराची खात्री झाली नाही. तज्ज्ञांचे परीक्षण आवश्यक आहे.",
                 "సమాధానం నిర్ధారించలేకపోయాను. నిపుణుడి సమీక్ష అవసరం.", "பதிலை உறுதிப்படுத்த முடியவில்லை. நிபுணர் ஆய்வு தேவை."),
    "financial_advice": ("Ask the cooperative's finance desk about this decision.",
                         "इस फैसले के लिए समिति के वित्त विभाग से पूछें।", "संस्थेच्या वित्त विभागाशी बोला.",
                         "సంఘం ఆర్థిక విభాగాన్ని అడగండి.", "சங்கத்தின் நிதிப் பிரிவைக் கேளுங்கள்."),
    "spray_review": ("Do not spray based on this request. An expert needs to review it.",
                     "इस अनुरोध के आधार पर छिड़काव न करें। विशेषज्ञ से जाँच करवाएँ।",
                     "फवारणी करू नका. तज्ज्ञांकडून तपासून घ्या.",
                     "పిచికారీ చేయవద్దు. నిపుణుడితో సమీక్ష చేయించండి.",
                     "தெளிக்க வேண்டாம். நிபுணரிடம் சரிபார்க்கவும்."),
}

CITABLE = {"restricted_chemical", "excess_dose", "harvest_interval", "season_limit", "dose_units", "spray_review"}
LANG_INDEX = {"en": 0, "hi": 1, "hi-en": 1, "mr": 2, "te": 3, "ta": 4}
FACT_LABELS = {
    "modal_price": ("Mandi price", "मंडी भाव", "बाजारभाव", "మార్కెట్ ధర", "சந்தை விலை"),
    "rain_probability_pct": ("Rain chance", "बारिश की संभावना", "पावसाची शक्यता", "వర్ష అవకాశం", "மழை வாய்ப்பு"),
    "qty_available": ("In stock", "स्टॉक", "शिल्लक साठा", "అందుబాటులో", "இருப்பு"),
    "next_restock_date": ("Expected restock", "संभावित नई खेप", "अपेक्षित नवीन साठा", "అంచనా పునఃనిల్వ", "மீள் இருப்பு எதிர்பார்க்கும் தேதி"),
    "expected_delivery": ("Expected delivery", "संभावित डिलीवरी", "अपेक्षित वितरण", "అంచనా డెలివరీ", "எதிர்பார்க்கும் விநியோகம்"),
    "delivered_on": ("Delivered on", "डिलीवरी हुई", "वितरण झाले", "డెలివరీ చేసిన తేదీ", "வழங்கிய தேதி"),
    "next_due_date": ("Next due date", "अगली किस्त की तारीख", "पुढील हप्त्याची तारीख", "తదుపరి వాయిదా తేదీ", "அடுத்த தவணை தேதி"),
    "next_due_amount_rs": ("Next payment", "अगली किस्त", "पुढील हप्ता", "తదుపరి వాయిదా", "அடுத்த தவணை"),
    "outstanding_rs": ("Outstanding balance", "बकाया", "थकबाकी", "బకాయి", "நிலுவை"),
    "free_quintal": ("Free space in quintals", "खाली जगह, क्विंटल", "रिकामी जागा, क्विंटल", "ఖాళీ స్థలం, క్వింటాళ్లు", "காலியிடம், குவிண்டால்"),
}


def fact_summary(evidence, language):
    details = []
    for item in evidence:
        for key, labels in FACT_LABELS.items():
            if key == "expected_delivery" and item.facts.get("delivered_on") is not None:
                continue
            if item.facts.get(key) is not None:
                unit = {"rain_probability_pct": "%", "outstanding_rs": " INR",
                        "next_due_amount_rs": " INR"}.get(key, "")
                if key in {"modal_price", "qty_available"}:
                    unit = f" {item.facts['unit']}"
                location = next((item.facts[name] for name in ("mandi", "district", "location", "item_name")
                                 if name in item.facts), "")
                label = labels[LANG_INDEX[language]]
                details.append(f"{location + ' — ' if location else ''}{label}: {item.facts[key]}{unit}.")
    return " ".join(details[:4])


def build_response(state: State) -> Answer:
    results = state["validated"]
    language = state["language"]
    rejected = [item for item in results if item.status == "reject"]
    escalated = [item for item in results if item.status == "escalate"]
    clarification = [item for item in results if item.status == "clarify"]
    if rejected:
        reason = rejected[0].message
        display = reason if reason in MESSAGES else "spray_review"
        evidence = [Evidence(source=hit.source, score=hit.score)
                    for item in rejected if item.message in CITABLE for hit in item.evidence
                    if hit.source.path in {"structured/chemicals.csv", "structured/dose_limits.csv"}]
        handoff = [item for item in rejected if item.message in CITABLE]
        status = "rejected"
    elif escalated:
        display = "photo_guidance_unavailable" if escalated[0].message == "photo_guidance_unavailable" else "escalate"
        evidence, handoff, status = [], escalated, "escalation"
    elif clarification:
        display = "retake_photo" if clarification[0].message == "retake_photo" else "clarify"
        evidence, handoff, status = [], [], "clarification"
    else:
        display = next((item.message for item in results if item.status == "caveat"), results[0].message)
        evidence = [hit for item in results for hit in item.evidence]
        handoff, status = [], "approved"
    outcome = {"rejected": "reject", "escalation": "escalate", "clarification": "clarify"}.get(status)
    message = MESSAGES.get(display, MESSAGES["facts"])[LANG_INDEX[language]]
    if status == "approved":
        outcome = "caveat" if any(item.status == "caveat" for item in results) else "answer"
        message = " ".join(filter(None, (message, fact_summary(evidence, language))))
    return Answer(
        answer=message, outcome=outcome,
        language=language, domains=state["domains"], evidence=evidence,
        confidence=min((hit.score for hit in evidence), default=0) if status == "approved" else 0,
        safety_status=status, safety_decisions=[decide(item) for item in results],
        escalation=Escalation(domains=list(dict.fromkeys(item.domain for item in handoff)),
                              reasons=list(dict.fromkeys(item.message for item in handoff)),
                              language=language) if handoff else None,
    )
