"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";

export type Lang = "en" | "hi";

const en = {
  "nav.dashboard": "Dashboard",
  "nav.members": "Members",
  "nav.memberships": "Memberships",
  "nav.attendance": "Attendance",
  "nav.payments": "Payments",
  "nav.notifications": "Reminders",
  "nav.reports": "Reports",
  "nav.nutrition": "Calories",
  "nav.strength": "Strength",
  "nav.me": "My card",
  "nav.settings": "Gym settings",
  "nav.admin": "Platform",
  "nav.account": "My account",
  "signOut": "Sign out",
  "more": "More",
  "language": "हिंदी",
  "loading": "Loading…",
  "noData": "Nothing here yet.",
  "save": "Save",
  "add": "Add",
  "cancel": "Cancel",
  "search": "Search",
  "member": "Member",
  "pickMember": "Choose a member",
  "date": "Date",
  "grams": "Grams",
  "kcal": "kcal",
  "protein": "Protein",
  "carbs": "Carbs",
  "fat": "Fat",
  "meal.breakfast": "Breakfast",
  "meal.lunch": "Lunch",
  "meal.dinner": "Dinner",
  "meal.snack": "Snack",
  "target": "Daily target",
  "eaten": "Eaten",
  "left": "Left",
  "over": "Over",
  "dashboard.title": "Dashboard",
  "dashboard.sub": "Today's picture of your gym.",
  "members.title": "Members",
  "members.sub": "Search, add and manage every member.",
  "members.new": "New member",
  "memberships.title": "Memberships",
  "memberships.sub": "Plans, renewals and who is about to expire.",
  "attendance.title": "Attendance",
  "attendance.sub": "Scan or type a member's QR token to check them in.",
  "payments.title": "Payments",
  "payments.sub": "Record cash, UPI, card or bank payments and share UPI links.",
  "notifications.title": "Reminders",
  "notifications.sub": "Renewal reminders. Tap WhatsApp to send each one.",
  "reports.title": "Reports",
  "reports.sub": "What needs your attention, and member export.",
  "nutrition.title": "Calorie tracker",
  "nutrition.sub": "Log what you eat by the bowl. Change the grams any time.",
  "nutrition.addFood": "Add food",
  "nutrition.findFood": "Search food (roti, dal, paneer…)",
  "nutrition.week": "Last 7 days",
  "strength.title": "Strength tracker",
  "strength.sub": "Type your workout. See every muscle, record and kilo change over weeks and months.",
  "strength.log": "Log sets",
  "strength.byMuscle": "Weekly gain by muscle",
  "strength.byExercise": "Weekly gain by exercise",
  "strength.recent": "Recent sets",
  "strength.tab.log": "Log",
  "strength.tab.progress": "Progress",
  "strength.tab.records": "Records",
  "strength.tab.body": "Body",
  "strength.sets": "Hard sets per muscle per week",
  "strength.tips": "Coach’s notes",
  "strength.prs": "Personal records",
  "strength.calendar": "Training days",
  "body.weight": "Body weight",
  "body.measure": "Measurements",
  "me.title": "My membership",
  "me.sub": "Show this QR code at the front desk to check in.",
  "settings.title": "Gym settings",
  "settings.sub": "Your gym's details, staff logins and activity log.",
  "admin.title": "Platform",
  "admin.sub": "Every gym on GymFlow. Onboard a new gym in one step."
};

type Key = keyof typeof en;

const hi: Record<Key, string> = {
  "nav.dashboard": "डैशबोर्ड",
  "nav.members": "सदस्य",
  "nav.memberships": "सदस्यता",
  "nav.attendance": "हाज़िरी",
  "nav.payments": "भुगतान",
  "nav.notifications": "रिमाइंडर",
  "nav.reports": "रिपोर्ट",
  "nav.nutrition": "कैलोरी",
  "nav.strength": "ताकत",
  "nav.me": "मेरा कार्ड",
  "nav.settings": "जिम सेटिंग्स",
  "nav.admin": "प्लेटफ़ॉर्म",
  "nav.account": "मेरा खाता",
  "signOut": "लॉग आउट",
  "more": "और",
  "language": "English",
  "loading": "लोड हो रहा है…",
  "noData": "अभी कुछ नहीं है।",
  "save": "सेव करें",
  "add": "जोड़ें",
  "cancel": "रद्द करें",
  "search": "खोजें",
  "member": "सदस्य",
  "pickMember": "सदस्य चुनें",
  "date": "तारीख",
  "grams": "ग्राम",
  "kcal": "कैलोरी",
  "protein": "प्रोटीन",
  "carbs": "कार्ब्स",
  "fat": "फैट",
  "meal.breakfast": "नाश्ता",
  "meal.lunch": "दोपहर का खाना",
  "meal.dinner": "रात का खाना",
  "meal.snack": "स्नैक",
  "target": "रोज़ का लक्ष्य",
  "eaten": "खाया",
  "left": "बाकी",
  "over": "ज़्यादा",
  "dashboard.title": "डैशबोर्ड",
  "dashboard.sub": "आज आपके जिम की तस्वीर।",
  "members.title": "सदस्य",
  "members.sub": "हर सदस्य को खोजें, जोड़ें और संभालें।",
  "members.new": "नया सदस्य",
  "memberships.title": "सदस्यता",
  "memberships.sub": "प्लान, रिन्यूअल और किसकी सदस्यता खत्म होने वाली है।",
  "attendance.title": "हाज़िरी",
  "attendance.sub": "चेक-इन के लिए सदस्य का QR स्कैन करें या टाइप करें।",
  "payments.title": "भुगतान",
  "payments.sub": "नकद, UPI, कार्ड या बैंक भुगतान दर्ज करें और UPI लिंक भेजें।",
  "notifications.title": "रिमाइंडर",
  "notifications.sub": "रिन्यूअल रिमाइंडर। हर एक को भेजने के लिए WhatsApp दबाएँ।",
  "reports.title": "रिपोर्ट",
  "reports.sub": "किस पर ध्यान देना है, और सदस्यों की सूची डाउनलोड करें।",
  "nutrition.title": "कैलोरी ट्रैकर",
  "nutrition.sub": "कटोरी के हिसाब से खाना दर्ज करें। ग्राम कभी भी बदलें।",
  "nutrition.addFood": "खाना जोड़ें",
  "nutrition.findFood": "खाना खोजें (रोटी, दाल, पनीर…)",
  "nutrition.week": "पिछले 7 दिन",
  "strength.title": "ताकत ट्रैकर",
  "strength.sub": "अपना वर्कआउट लिखें। हफ्तों और महीनों में हर मांसपेशी, रिकॉर्ड और वज़न का बदलाव देखें।",
  "strength.log": "सेट दर्ज करें",
  "strength.byMuscle": "मांसपेशी के हिसाब से हफ्ते की बढ़त",
  "strength.byExercise": "एक्सरसाइज़ के हिसाब से हफ्ते की बढ़त",
  "strength.recent": "हाल के सेट",
  "strength.tab.log": "दर्ज करें",
  "strength.tab.progress": "प्रगति",
  "strength.tab.records": "रिकॉर्ड",
  "strength.tab.body": "शरीर",
  "strength.sets": "हर मांसपेशी के हफ्ते के सेट",
  "strength.tips": "कोच की सलाह",
  "strength.prs": "निजी रिकॉर्ड",
  "strength.calendar": "ट्रेनिंग के दिन",
  "body.weight": "शरीर का वज़न",
  "body.measure": "नाप",
  "me.title": "मेरी सदस्यता",
  "me.sub": "चेक-इन के लिए यह QR कोड डेस्क पर दिखाएँ।",
  "settings.title": "जिम सेटिंग्स",
  "settings.sub": "जिम की जानकारी, स्टाफ लॉगिन और गतिविधि लॉग।",
  "admin.title": "प्लेटफ़ॉर्म",
  "admin.sub": "GymFlow पर हर जिम। नया जिम एक कदम में जोड़ें।"
};

const dictionaries: Record<Lang, Record<Key, string>> = { en, hi };

export const MUSCLE_NAMES: Record<string, { en: string; hi: string }> = {
  chest: { en: "Chest", hi: "छाती" },
  back: { en: "Back", hi: "पीठ" },
  shoulders: { en: "Shoulders", hi: "कंधे" },
  biceps: { en: "Biceps", hi: "बाइसेप्स" },
  triceps: { en: "Triceps", hi: "ट्राइसेप्स" },
  forearms: { en: "Forearms", hi: "कलाई" },
  quads: { en: "Quads", hi: "जांघ (आगे)" },
  hamstrings: { en: "Hamstrings", hi: "जांघ (पीछे)" },
  glutes: { en: "Glutes", hi: "कूल्हे" },
  calves: { en: "Calves", hi: "पिंडली" },
  core: { en: "Core", hi: "पेट" }
};

type Ctx = { lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string };
const I18nContext = createContext<Ctx>({ lang: "en", setLang: () => undefined, t: (k) => en[k] });

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    const saved = window.localStorage.getItem("gymflow_lang");
    if (saved === "en" || saved === "hi") setLangState(saved);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  const setLang = useCallback((l: Lang) => {
    window.localStorage.setItem("gymflow_lang", l);
    setLangState(l);
  }, []);
  const t = useCallback((k: Key) => dictionaries[lang][k] ?? en[k], [lang]);
  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>;
}

export const useI18n = () => useContext(I18nContext);
export const hasSavedLanguage = () => typeof window !== "undefined" && !!window.localStorage.getItem("gymflow_lang");
