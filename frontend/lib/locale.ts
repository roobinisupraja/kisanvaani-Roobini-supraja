import type { Language } from './types';

export const languages = { en: 'English', hi: 'हिन्दी', mr: 'मराठी', ta: 'தமிழ்', te: 'తెలుగు' };
const labels: Record<string, string[]> = {
  orders: ['Orders', 'ऑर्डर', 'ऑर्डर', 'ஆர்டர்கள்', 'ఆర్డర్లు'],
  dashboard: ['Overview', 'सारांश', 'आढावा', 'கண்ணோட்டம்', 'అవలోకనం'],
  assistant: ['Assistant', 'सहायक', 'सहाय्यक', 'உதவியாளர்', 'సహాయకుడు'],
  photo: ['Crop photo', 'फसल की तस्वीर', 'पिकाचा फोटो', 'பயிர் படம்', 'పంట ఫోటో'],
  market: ['Market prices', 'मंडी भाव', 'बाजारभाव', 'சந்தை விலை', 'మార్కెట్ ధరలు'],
  weather: ['Weather', 'मौसम', 'हवामान', 'வானிலை', 'వాతావరణం'],
  schemes: ['Schemes', 'योजनाएँ', 'योजना', 'திட்டங்கள்', 'పథకాలు'],
  support: ['Expert support', 'विशेषज्ञ सहायता', 'तज्ज्ञ मदत', 'நிபுணர் உதவி', 'నిపుణుల సహాయం'],
  profile: ['Profile', 'प्रोफ़ाइल', 'प्रोफाइल', 'சுயவிவரம்', 'ప్రొఫైల్'],
  logout: ['Sign out', 'साइन आउट', 'बाहेर पडा', 'வெளியேறு', 'సైన్ అవుట్'],
  language: ['Language', 'भाषा', 'भाषा', 'மொழி', 'భాష'],
  welcome: ['Welcome', 'स्वागत है', 'स्वागत', 'வரவேற்பு', 'స్వాగతం'],
  signin: ['Sign in', 'साइन इन', 'साइन इन', 'உள்நுழைவு', 'సైన్ ఇన్'],
  token: ['Session token', 'सत्र टोकन', 'सत्र टोकन', 'அமர்வு குறியீடு', 'సెషన్ టోకెన్'],
  loading: ['Loading…', 'लोड हो रहा है…', 'लोड होत आहे…', 'ஏற்றுகிறது…', 'లోడ్ అవుతోంది…'],
  empty: ['No records available.', 'कोई रिकॉर्ड उपलब्ध नहीं है।', 'नोंदी उपलब्ध नाहीत.', 'பதிவுகள் இல்லை.', 'రికార్డులు అందుబాటులో లేవు.'],
  ask: ['Ask KisanVaani', 'किसानवाणी से पूछें', 'किसानवाणीला विचारा', 'கிசான்வாணியைக் கேளுங்கள்', 'కిసాన్‌వాణిని అడగండి'],
  speak: ['Speak to KisanVaani', 'किसानवाणी से बोलें', 'किसानवाणीशी बोला', 'கிசான்வாணியுடன் பேசுங்கள்', 'కిసాన్‌వాణితో మాట్లాడండి'],
  question: ['Your question', 'आपका सवाल', 'तुमचा प्रश्न', 'உங்கள் கேள்வி', 'మీ ప్రశ్న'],
  send: ['Send question', 'सवाल भेजें', 'प्रश्न पाठवा', 'கேள்வியை அனுப்புங்கள்', 'ప్రశ్న పంపండి'],
  recent: ['Recent questions', 'हाल के सवाल', 'अलीकडील प्रश्न', 'சமீபத்திய கேள்விகள்', 'ఇటీవలి ప్రశ్నలు'],
  photoRecent: ['Recent photo analyses', 'हाल की तस्वीर जाँच', 'अलीकडील फोटो तपासणी', 'சமீபத்திய பட ஆய்வுகள்', 'ఇటీవలి ఫోటో విశ్లేషణలు'],
  requests: ['Open expert requests', 'खुले विशेषज्ञ अनुरोध', 'खुल्या तज्ज्ञ विनंत्या', 'நிலுவை நிபுணர் கோரிக்கைகள்', 'పెండింగ్ నిపుణుల అభ్యర్థనలు'],
  sources: ['Sources', 'स्रोत', 'संदर्भ', 'ஆதாரங்கள்', 'మూలాలు'],
  retry: ['Try again', 'फिर से कोशिश करें', 'पुन्हा प्रयत्न करा', 'மீண்டும் முயலுங்கள்', 'మళ్లీ ప్రయత్నించండి'],
  warning: ['Caution', 'सावधानी', 'काळजी', 'எச்சரிக்கை', 'జాగ్రత్త'],
  clarify: ['More information needed', 'और जानकारी चाहिए', 'आणखी माहिती हवी', 'மேலும் தகவல் தேவை', 'మరింత సమాచారం అవసరం'],
  blocked: ['Request blocked', 'अनुरोध रोका गया', 'विनंती रोखली', 'கோரிக்கை தடுக்கப்பட்டது', 'అభ్యర్థన నిరోధించబడింది'],
  PENDING: ['Awaiting assignment', 'आवंटन बाकी', 'नियुक्ती बाकी', 'ஒதுக்கீடு நிலுவையில்', 'కేటాయింపు పెండింగ్'],
  ASSIGNED: ['Assigned', 'आवंटित', 'नेमणूक झाली', 'ஒதுக்கப்பட்டது', 'కేటాయించబడింది'],
  IN_REVIEW: ['In review', 'समीक्षा जारी', 'परीक्षण सुरू', 'ஆய்வில்', 'పరిశీలనలో'],
  ANSWERED: ['Answered', 'जवाब मिला', 'उत्तर मिळाले', 'பதில் கிடைத்தது', 'సమాధానం వచ్చింది'],
  CLOSED: ['Closed', 'बंद', 'बंद', 'மூடப்பட்டது', 'మూసివేయబడింది'],
};

export function label(language: Language, key: string) {
  const index = Object.keys(languages).indexOf(language);
  const row = labels[key];
  return row ? row[Math.max(0, index)] : key;
}

export function displayDate(value: string | null | undefined, language: Language) {
  if (!value) return '';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat(language + '-IN', { dateStyle: 'medium', timeZone: 'Asia/Kolkata' }).format(parsed);
}
