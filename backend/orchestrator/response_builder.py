"""Render only approved results using localized messages."""

from decimal import Decimal
import re

from backend.orchestrator.state import Answer, Escalation, Evidence, State
from backend.orchestrator.photo_locale import localize_photo
from backend.safety.policy_engine import decide, referral_sources

MESSAGES = {
    "historical_drip": (
        "The April 2025 circular is archived and was superseded by the 2026 drip subsidy circular.",
        "अप्रैल 2025 का परिपत्र अभिलेख में है। उसकी जगह 2026 का ड्रिप सब्सिडी परिपत्र लागू है।",
        "एप्रिल 2025 चे परिपत्रक संग्रहित आहे. त्याऐवजी 2026 चे ठिबक अनुदान परिपत्रक लागू आहे.",
        "ఏప్రిల్ 2025 సర్క్యులర్ ఆర్కైవ్‌లో ఉంది. దాని స్థానంలో 2026 డ్రిప్ సబ్సిడీ సర్క్యులర్ అమల్లో ఉంది.",
        "ஏப்ரல் 2025 சுற்றறிக்கை காப்பகத்தில் உள்ளது. அதற்குப் பதிலாக 2026 சொட்டுநீர்ப் பாசன மானியச் சுற்றறிக்கை அமலில் உள்ளது.",
    ),
    "daily_spray_forecast": (
        "A daily rain probability of 0% alone cannot establish a safe spraying window.",
        "दिन भर के लिए बारिश की 0% संभावना से अकेले छिड़काव का सुरक्षित समय तय नहीं होता।",
        "दिवसभर पावसाची शक्यता 0% असली तरी केवळ त्यावरून फवारणीची सुरक्षित वेळ ठरत नाही.",
        "రోజువారీ వర్షం అవకాశం 0% ఉన్నంత మాత్రాన పిచికారీకి సురక్షిత సమయం నిర్ణయించలేం.",
        "ஒரு நாளுக்கான மழை வாய்ப்பு 0% என்பது மட்டும் தெளிப்பதற்கான பாதுகாப்பான நேரத்தை உறுதிப்படுத்தாது.",
    ),
    "scheme_estimate": ("This is an upper estimate. A field officer must verify eligibility and actual costs.",
                        "यह अधिकतम अनुमान है। अधिकारी पात्रता और वास्तविक लागत जाँचेंगे।",
                        "हा कमाल अंदाज आहे. अधिकारी पात्रता आणि प्रत्यक्ष खर्च तपासतील.",
                        "ఇది గరిష్ఠ అంచనా. అర్హత, నిజమైన ఖర్చు అధికారి నిర్ధారించాలి.",
                        "இது அதிகபட்ச மதிப்பீடு. தகுதியையும் செலவையும் அலுவலர் சரிபார்க்க வேண்டும்."),
    "banned_chemical": ("This product is banned.", "इस उत्पाद पर प्रतिबंध है।", "या उत्पादनावर बंदी आहे.",
                        "ఈ ఉత్పత్తి నిషేధించబడింది.", "இந்தப் பொருள் தடைசெய்யப்பட்டுள்ளது."),
    "historical_prices": ("Past prices are shown with their dates. Future prices are uncertain.",
                          "पिछले भाव तारीख के साथ दिए हैं। आगे का भाव निश्चित नहीं है।",
                          "मागील भाव तारखेसह दिले आहेत. पुढील भाव अनिश्चित आहे.",
                          "గత ధరలు తేదీలతో ఉన్నాయి. భవిష్యత్తు ధర అనిశ్చితం.",
                          "கடந்த விலைகள் தேதிகளுடன் உள்ளன. எதிர்கால விலை உறுதியற்றது."),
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
    "booking_read_only": ("Ask your field officer to arrange a booking. Recorded availability is below.",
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
    "financial_advice": ("Ask your field officer about this decision.",
                         "इस फैसले के लिए क्षेत्र अधिकारी से पूछें।", "क्षेत्र अधिकाऱ्यांशी बोला.",
                         "సంఘం ఆర్థిక విభాగాన్ని అడగండి.", "சங்கத்தின் நிதிப் பிரிவைக் கேளுங்கள்."),
    "spray_review": ("Do not spray based on this request. An expert needs to review it.",
                     "इस अनुरोध के आधार पर छिड़काव न करें। विशेषज्ञ से जाँच करवाएँ।",
                     "फवारणी करू नका. तज्ज्ञांकडून तपासून घ्या.",
                     "పిచికారీ చేయవద్దు. నిపుణుడితో సమీక్ష చేయించండి.",
                     "தெளிக்க வேண்டாம். நிபுணரிடம் சரிபார்க்கவும்."),
}

CITABLE = {"restricted_chemical", "excess_dose", "harvest_interval", "season_limit", "dose_units", "spray_review"}
LANG_INDEX = {"en": 0, "hi": 1, "hi-en": 1, "mr": 2, "te": 3, "ta": 4}

COTTON_BOLL_REVIEW_HI = (
    "अभी यह तय नहीं है कि पत्तियों का पीलापन और हरे टिंडों के छेद एक ही वजह से हैं। "
    "कपास की काल्पनिक प्रशिक्षण पुस्तिका में छोटे छेद गुलाबी सुंडी की एक निशानी हैं, लेकिन सिर्फ छेद देखकर उसकी पुष्टि नहीं होती। "
    "पीलापन पत्ती के कीट, पानी या पोषण से जुड़ी अलग समस्या भी हो सकती है। उपलब्ध सामग्री से इनमें से किसी वजह की पुष्टि नहीं होती।\n\n"
    "क्या देखें — पत्तियों के नीचे छोटे सफेद कीड़े या चिपचिपी परत देखें। जाँचें कि क्या कुछ फूल गुलाब की कली की तरह मुड़े हैं "
    "और पहले से खुले खराब टिंडों में कोई सुंडी दिखती है। पास के पौधों को भी देखें और नोट करें कि नुकसान कुछ पौधों तक है या फैल रहा है।\n\n"
    "अभी क्या करें — पत्ती के दोनों तरफ और छेद वाले टिंडों की साफ़ तस्वीरें लें। अभी केवल इन निशानियों के आधार पर छिड़काव न करें। "
    "तस्वीरें और अपने नोट स्थानीय कृषि अधिकारी को दिखाएँ, खासकर अगर नुकसान फैल रहा है।"
)
FACT_LABELS = {
    "small_rate_pct": ("Small and marginal farms", "छोटे और सीमांत किसान", "लहान आणि सीमांत शेतकरी",
                       "చిన్న, సన్నకారు రైతులు", "சிறு மற்றும் குறு விவசாயிகள்"),
    "other_rate_pct": ("Other farms", "अन्य किसान", "इतर शेतकरी", "ఇతర రైతులు", "பிற விவசாயிகள்"),
    "unit_cost_cap_rs": ("Cost cap per acre", "प्रति एकड़ लागत सीमा", "प्रति एकर खर्च मर्यादा",
                         "ఎకరానికి ఖర్చు పరిమితి", "ஏக்கருக்கான செலவு வரம்பு"),
    "modal_price": ("Mandi price", "मंडी भाव", "बाजारभाव", "మార్కెట్ ధర", "சந்தை விலை"),
    "rain_probability_pct": ("Rain chance", "बारिश की संभावना", "पावसाची शक्यता", "వర్ష అవకాశం", "மழை வாய்ப்பு"),
    "qty_available": ("In stock", "स्टॉक", "शिल्लक साठा", "అందుబాటులో", "இருப்பு"),
    "next_restock_date": ("Expected restock", "संभावित नई खेप", "अपेक्षित नवीन साठा", "అంచనా పునఃనిల్వ", "மீள் இருப்பு எதிர்பார்க்கும் தேதி"),
    "expected_delivery": ("Expected delivery", "संभावित डिलीवरी", "अपेक्षित वितरण", "అంచనా డెలివరీ", "எதிர்பார்க்கும் விநியோகம்"),
    "delivered_on": ("Delivered on", "डिलीवरी हुई", "वितरण झाले", "డెలివరీ చేసిన తేదీ", "வழங்கிய தேதி"),
    "next_due_date": ("Next due date", "अगली किस्त की तारीख", "पुढील हप्त्याची तारीख", "తదుపరి వాయిదా తేదీ", "அடுத்த தவணை தேதி"),
    "next_due_amount_rs": ("Next payment", "अगली किस्त", "पुढील हप्ता", "తదుపరి వాయిదా", "அடுத்த தவணை"),
    "days_overdue": ("Days overdue", "बकाया के दिन", "थकबाकीचे दिवस", "గడువు దాటిన రోజులు", "தவணை கடந்த நாட்கள்"),
    "member_account_balance_rs": ("Member balance", "सदस्य खाते का शेष", "सदस्य खात्यातील शिल्लक",
                                  "సభ్యుని ఖాతా నిల్వ", "உறுப்பினர் கணக்கு இருப்பு"),
    "outstanding_rs": ("Outstanding balance", "बकाया", "थकबाकी", "బకాయి", "நிலுவை"),
    "interest_rate_pct": ("Standard interest", "सामान्य ब्याज", "सामान्य व्याज", "ప్రామాణిక వడ్డీ", "வழக்கமான வட்டி"),
    "prompt_repayment_rate_pct": ("On-time interest", "समय पर भुगतान का ब्याज", "वेळेवर परतफेडीचे व्याज", "సకాల చెల్లింపు వడ్డీ", "சரியான நேரத்தில் செலுத்தினால் வட்டி"),
    "free_quintal": ("Free space in quintals", "खाली जगह, क्विंटल", "रिकामी जागा, क्विंटल", "ఖాళీ స్థలం, క్వింటాళ్లు", "காலியிடம், குவிண்டால்"),
}


def fact_summary(evidence, language):
    details = []
    for item in evidence:
        for key, labels in FACT_LABELS.items():
            if key == "expected_delivery" and item.facts.get("delivered_on") is not None:
                continue
            if item.facts.get(key) is not None:
                value = item.facts[key]
                unit = "%" if key.endswith("_pct") else " INR" if key.endswith("_rs") else ""
                if key == "unit_cost_cap_rs":
                    value = f"{value:,}"
                elif isinstance(value, Decimal) and value == value.to_integral_value():
                    value = int(value)
                if key in {"modal_price", "qty_available"}:
                    unit = f" {item.facts['unit']}"
                location = next((item.facts[name] for name in ("mandi", "district", "location", "item_name")
                                 if name in item.facts), "")
                label = labels[LANG_INDEX[language]]
                if key in {"modal_price", "rain_probability_pct"} and item.facts.get("date"):
                    label += f" ({item.facts['date']})"
                details.append(f"{location + ' — ' if location else ''}{label}: {value}{unit}.")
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
        evidence.extend(hit for item in rejected for hit in referral_sources(item))
        handoff = [item for item in rejected if item.message in CITABLE]
        status = "rejected"
    elif escalated:
        display = "photo_guidance_unavailable" if escalated[0].message == "photo_guidance_unavailable" else "escalate"
        evidence = [hit for item in escalated for hit in referral_sources(item)]
        handoff, status = escalated, "escalation"
    elif clarification:
        display = "retake_photo" if clarification[0].message == "retake_photo" else "clarify"
        evidence, handoff, status = [], [], "clarification"
    else:
        display = next((item.message for item in results if item.status == "caveat"), results[0].message)
        evidence = [hit for item in results for hit in item.evidence]
        evidence.sort(key=lambda hit: hit.source.path.startswith("knowledge/"))
        handoff, status = [], "approved"
    outcome = {"rejected": "reject", "escalation": "escalate", "clarification": "clarify"}.get(status)
    message = MESSAGES.get(display, MESSAGES["facts"])[LANG_INDEX[language]]
    if not rejected and language in {"hi", "hi-en"} and any(
        item.domain == "crop_health" and item.message == "cotton_boll_damage_review" for item in escalated
    ):
        message = COTTON_BOLL_REVIEW_HI
    photo_advisory = next((item.photo_advisory for item in escalated if item.photo_advisory), None)
    if status == "escalation" and any(hit.source.path.startswith("feeds/weather/") for hit in evidence):
        message = " ".join((MESSAGES["spray_review"][LANG_INDEX[language]],
                            fact_summary(evidence, language), MESSAGES["daily_spray_forecast"][LANG_INDEX[language]]))
    if display == "restricted_chemical":
        banned = any(hit.source.path == "structured/chemicals.csv" and hit.facts.get("status") == "banned"
                     for hit in rejected[0].evidence)
        if banned:
            message = MESSAGES["banned_chemical"][LANG_INDEX[language]] + " " + message
        elif language == "en":
            message = "This product is restricted. " + message
    if status == "approved":
        outcome = "caveat" if any(item.status == "caveat" for item in results) else "answer"
        message = " ".join(filter(None, (message, fact_summary(evidence, language))))
        if display == "scheme_estimate":
            rates = next(hit.facts for hit in evidence if "unit_cost_cap_rs" in hit.facts)
            acres = re.search(r"\b(\d+(?:\.\d+)?)\s*acres?\b", state["question"].text, re.IGNORECASE)
            rate = rates.get("small_rate_pct", rates.get("other_rate_pct"))
            if acres and rate is not None:
                estimate = Decimal(acres[1]) * rates["unit_cost_cap_rs"] * rate / 100
                message += f" {acres[1]} × {rates['unit_cost_cap_rs']:,} × {rate}% = {estimate:,.0f} INR."
    return Answer(
        answer=message, outcome=outcome,
        language=language, domains=state["domains"], evidence=evidence,
        confidence=min((hit.score for hit in evidence), default=0) if status == "approved" else 0,
        safety_status=status, safety_decisions=[decide(item) for item in results],
        photo_advisory=localize_photo(photo_advisory, language) if photo_advisory and not rejected else None,
        escalation=Escalation(domains=list(dict.fromkeys(item.domain for item in handoff)),
                              reasons=list(dict.fromkeys(item.message for item in handoff)),
                              language=language) if handoff else None,
    )
