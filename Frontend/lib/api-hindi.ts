import { MUSCLE_NAMES, fill } from "@/lib/i18n";

/** Hindi for sentences the API writes: the coach's notes and the refusals people meet at the
 * desk or on their phone. {x} stands for a part that changes. A sentence that isn't here is
 * shown in English, so a reworded one on the server is never lost, only untranslated. */
const SENTENCES: [string, string][] = [
  // Coach: strength
  ["You did {a} pushing sets and only {b} pulling sets in 4 weeks. Add rows or pull-ups: shoulders stay healthier near 1:1.", "4 हफ़्ते में आपने {a} पुश सेट किए और सिर्फ़ {b} पुल सेट। रो या पुल-अप जोड़ें: दोनों बराबर हों तो कंधे ठीक रहते हैं।"],
  ["Lots of pulling ({b} sets) and little pushing ({a}). Add bench or overhead press for balance.", "पुल ज़्यादा ({b} सेट) और पुश कम ({a}) है। बराबरी के लिए बेंच या ओवरहेड प्रेस जोड़ें।"],
  ["Push and pull are balanced: {a} and {b} sets in 4 weeks.", "पुश और पुल बराबर हैं: 4 हफ़्ते में {a} और {b} सेट।"],
  ["Hamstrings got {b} sets to the quads' {a}. Add Romanian deadlifts or leg curls: it protects the knees.", "जांघ के आगे {a} सेट और पीछे सिर्फ़ {b} सेट हुए। रोमानियन डेडलिफ्ट या लेग कर्ल जोड़ें: इससे घुटने बचे रहते हैं।"],
  ["Quads and hamstrings are balanced: {a} and {b} sets in 4 weeks.", "जांघ का आगे और पीछे का हिस्सा बराबर है: 4 हफ़्ते में {a} और {b} सेट।"],
  ["New record this week: {list}, estimated 1-rep max.", "इस हफ़्ते नया रिकॉर्ड: {list}, अंदाज़न 1 रेप का सबसे ज़्यादा वज़न।"],
  ["New records this week: {list}, estimated 1-rep max.", "इस हफ़्ते नए रिकॉर्ड: {list}, अंदाज़न 1 रेप का सबसे ज़्यादा वज़न।"],
  ["{name}: no new best for {n} trained weeks. Do one lighter week at about {kg}, then build back up. Or switch rep range (8s to 5s) for a few weeks. Sleep and protein matter here too.", "{name}: {n} हफ़्ते की ट्रेनिंग में नया रिकॉर्ड नहीं बना। एक हफ़्ता हल्का करें, करीब {kg}, फिर धीरे-धीरे बढ़ाएँ। या कुछ हफ़्ते 8 की जगह 5 रेप करें। नींद और प्रोटीन का भी असर पड़ता है।"],
  ["No training for {n} days. One short session keeps the progress you have.", "{n} दिन से ट्रेनिंग नहीं हुई। एक छोटा सेशन भी अब तक की मेहनत बचा लेता है।"],
  ["No exercise aimed at {muscles} for {n}+ days (helper work doesn't count). Add one for each this week.", "{n}+ दिन से इनकी कोई एक्सरसाइज़ नहीं हुई: {muscles}। इस हफ़्ते हर एक के लिए एक एक्सरसाइज़ जोड़ें।"],
  ["Under {low} hard sets a week (4-week average): {muscles}. More sets grow muscle faster, up to about {high}.", "इनके हफ़्ते में {low} से कम मेहनत वाले सेट हैं (4 हफ़्ते का औसत): {muscles}। करीब {high} सेट तक, ज़्यादा सेट से मसल जल्दी बढ़ती है।"],
  ["{n} weeks in a row with {days}+ training days. Turning up is what builds strength.", "लगातार {n} हफ़्ते, हर हफ़्ते {days}+ दिन ट्रेनिंग। रोज़ आने से ही ताकत बनती है।"],
  ["{n} weeks in a row with training. Turning up is what builds strength.", "लगातार {n} हफ़्ते ट्रेनिंग। आते रहने से ही ताकत बनती है।"],
  ["You hit 12+ reps: time to add weight on a belt or hold a dumbbell", "12+ रेप हो गए: अब बेल्ट पर वज़न लगाएँ या डम्बल पकड़ें"],
  ["You hit 12+ reps: go heavier", "12+ रेप हो गए: अब वज़न बढ़ाएँ"],
  ["or {what} if the last set felt easy", "या {what}, अगर आख़िरी सेट आसान लगा"],
  // Coach: body and food
  ["Weigh in at least 3 times over a week or more to see your trend. Same time of day is best: morning, after the toilet, before food.", "अपना ट्रेंड देखने के लिए एक हफ़्ते या ज़्यादा में कम से कम 3 बार वज़न लिखें। रोज़ एक ही समय पर तौलें: सुबह, टॉयलेट के बाद, खाने से पहले।"],
  ["Set a goal (gain, lose or keep) to get advice on your pace.", "लक्ष्य चुनें (बढ़ाना, घटाना या बनाए रखना), तब रफ़्तार पर सलाह मिलेगी।"],
  ["Gaining slower than 0.1% a week. To build muscle, eat about 200 kcal more a day (a glass of milk and a banana).", "वज़न हफ़्ते में 0.1% से भी कम बढ़ रहा है। मसल बनाने के लिए रोज़ करीब 200 kcal ज़्यादा खाएँ (एक गिलास दूध और एक केला)।"],
  ["Gaining over 0.5% a week: much of the extra is likely fat. Eat about 200 kcal less a day.", "वज़न हफ़्ते में 0.5% से ज़्यादा बढ़ रहा है: इसमें काफ़ी चर्बी हो सकती है। रोज़ करीब 200 kcal कम खाएँ।"],
  ["Lean-gain pace (0.1 to 0.5% a week): most of the gain can be muscle. Keep adding weight or reps in the gym.", "सही रफ़्तार (हफ़्ते में 0.1 से 0.5%): ज़्यादातर बढ़त मसल हो सकती है। जिम में वज़न या रेप बढ़ाते रहें।"],
  ["Losing less than 0.25% a week. Eat about 200 to 300 kcal less a day or walk more (8,000+ steps).", "वज़न हफ़्ते में 0.25% से कम घट रहा है। रोज़ करीब 200 से 300 kcal कम खाएँ या ज़्यादा चलें (8,000+ कदम)।"],
  ["Losing over 1% a week risks losing muscle too. Eat a little more and keep protein high.", "हफ़्ते में 1% से ज़्यादा घटाने पर मसल भी जा सकती है। थोड़ा ज़्यादा खाएँ और प्रोटीन ज़्यादा रखें।"],
  ["Good fat-loss pace (0.25 to 1% a week) that keeps muscle. Keep protein high and keep lifting heavy.", "चर्बी घटाने की सही रफ़्तार (हफ़्ते में 0.25 से 1%), इसमें मसल बची रहती है। प्रोटीन ज़्यादा रखें और भारी वज़न उठाते रहें।"],
  ["Weight is drifting up ({pct}% a week). Adjust food by about 150 kcal a day.", "वज़न धीरे-धीरे बढ़ रहा है (हफ़्ते में {pct}%)। खाना रोज़ करीब 150 kcal कम करें।"],
  ["Weight is drifting down ({pct}% a week). Adjust food by about 150 kcal a day.", "वज़न धीरे-धीरे घट रहा है (हफ़्ते में {pct}%)। खाना रोज़ करीब 150 kcal बढ़ाएँ।"],
  ["Weight is steady. Strength gains now are mostly better technique and muscle.", "वज़न स्थिर है। अब ताकत बढ़ने का मतलब है बेहतर तकनीक और मसल।"],
  ["Below {low} g per kg. Add a protein food to two meals (paneer, eggs, dal, curd, chicken or whey).", "हर किलो पर {low} g से कम। दो बार के खाने में प्रोटीन जोड़ें (पनीर, अंडे, दाल, दही, चिकन या व्हे)।"],
  ["Above {high} g per kg: more than muscle needs. That is fine if you like it.", "हर किलो पर {high} g से ज़्यादा: मसल को इतने की ज़रूरत नहीं। पसंद हो तो ठीक है।"],
  ["In the {low} to {high} g per kg range that helps muscle grow.", "हर किलो पर {low} से {high} g के बीच, जो मसल बढ़ाने में मदद करता है।"],
  ["Resting {r} kcal (Mifflin-St Jeor), × {f} for {d} training days a week, {goal}.", "आराम में {r} kcal (Mifflin-St Jeor), हफ़्ते में {d} दिन ट्रेनिंग के लिए × {f}, {goal}।"],
  ["Resting {r} kcal (Mifflin-St Jeor), × {f} for {d} training days a week (not set yet, so 1 or 2 is assumed), {goal}.", "आराम में {r} kcal (Mifflin-St Jeor), हफ़्ते में {d} दिन ट्रेनिंग के लिए × {f} (दिन अभी चुने नहीं, इसलिए 1 या 2 माने), {goal}।"],
  // Sign-in and general
  ["Wrong email or password.", "ईमेल या पासवर्ड गलत है।"],
  ["Too many attempts. Wait 15 minutes and try again.", "कई बार कोशिश हो चुकी। 15 मिनट बाद फिर कोशिश करें।"],
  ["Failed to fetch", "इंटरनेट नहीं चल रहा। फिर कोशिश करें।"],
  ["Invalid credentials", "ईमेल या पासवर्ड गलत है"],
  ["If that email has a GymFlow account, a reset link is on its way.", "अगर इस ईमेल का GymFlow खाता है, तो लिंक भेज दिया गया है।"],
  ["Too many reset requests. Try again in 15 minutes.", "कई बार लिंक माँगा गया। 15 मिनट बाद फिर कोशिश करें।"],
  ["Too many sign-ups from this network. Try again in an hour, or book a demo.", "इस नेटवर्क से बहुत जिम बन चुके हैं। एक घंटे बाद कोशिश करें, या डेमो बुक करें।"],
  ["Sign-up is closed. Book a demo and we will set up your gym.", "साइन अप अभी बंद है। डेमो बुक करें, हम आपका जिम सेट कर देंगे।"],
  ["This email already has a GymFlow login. Sign in, or use Forgot password.", "इस ईमेल का लॉगिन पहले से है। लॉग इन करें, या \"पासवर्ड भूल गए\" दबाएँ।"],
  ["Too many failed logins. Try again in 15 minutes.", "कई बार गलत पासवर्ड डाला गया। 15 मिनट बाद फिर कोशिश करें।"],
  ["Session ended. Sign in again.", "लॉगिन खत्म हो गया। फिर से लॉगिन करें।"],
  ["Signed out on this device. Sign in again.", "इस फ़ोन पर लॉगआउट हो गया। फिर से लॉगिन करें।"],
  ["Current password is wrong", "अभी का पासवर्ड गलत है"],
  ["Choose a password different from the current one", "अभी वाले से अलग पासवर्ड चुनें"],
  ["Insufficient permissions", "आपके लॉगिन को इसकी अनुमति नहीं है"],
  ["Inactive user", "यह लॉगिन बंद है"],
  ["This gym's GymFlow account is paused. Contact your gym owner or GymFlow support.", "इस जिम का GymFlow अकाउंट रुका हुआ है। जिम के मालिक या GymFlow से बात करें।"],
  ["This reset link is invalid or has expired. Ask for a new one.", "यह लिंक गलत है या पुराना हो गया। नया लिंक मँगाएँ।"],
  ["Email already registered", "इस ईमेल का लॉगिन पहले से है"],
  ["A gym with this email exists. Sign in, or use another email.", "इस ईमेल से जिम पहले से बना है। लॉगिन करें, या दूसरा ईमेल डालें।"],
  ["Something went wrong", "कुछ गड़बड़ हो गई"],
  ["Date can't be in the future", "तारीख आगे की नहीं हो सकती"],
  // Members, photos, attendance
  ["Member not found", "सदस्य नहीं मिला"],
  ["QR token not found", "यह QR कार्ड इस जिम का नहीं है, या बदल गया है"],
  ["{name} has no membership. Renew at the desk to check in.", "{name} का कोई प्लान नहीं है। चेक-इन के लिए डेस्क पर प्लान लें।"],
  ["{name} has a frozen membership. Renew at the desk to check in.", "{name} का प्लान रुका हुआ है। चेक-इन के लिए डेस्क पर बात करें।"],
  ["{name} has a membership that hasn't started. Renew at the desk to check in.", "{name} का प्लान अभी शुरू नहीं हुआ है। चेक-इन के लिए डेस्क पर बात करें।"],
  ["{name} has an expired membership. Renew at the desk to check in.", "{name} का प्लान खत्म हो गया है। चेक-इन के लिए डेस्क पर रिन्यू करें।"],
  ["Enter a 10-digit mobile number", "10 अंकों का मोबाइल नंबर डालें"],
  ["Mobile number can't be empty.", "मोबाइल नंबर खाली नहीं हो सकता।"],
  ["That photo is over 8 MB. Pick a smaller one.", "फ़ोटो 8 MB से बड़ी है। छोटी फ़ोटो चुनें।"],
  ["That file isn't a photo GymFlow can read. Use a JPG, PNG or WebP photo.", "GymFlow यह फ़ोटो नहीं पढ़ सकता। JPG, PNG या WebP फ़ोटो चुनें।"],
  ["This member already has a login. Reset the password instead.", "इस सदस्य का लॉगिन पहले से है। उसका पासवर्ड बदलें।"],
  ["This member's data was erased", "इस सदस्य का डेटा हटाया जा चुका है"],
  ["Unarchive the member first", "पहले सदस्य को वापस चालू करें"],
  ["Archived members can't get a membership", "बंद किए गए सदस्य को प्लान नहीं दे सकते"],
  ["Archived members can't get a login", "बंद किए गए सदस्य को लॉगिन नहीं दे सकते"],
  ["You are not clocked in. If you forgot, ask the owner to add the shift.", "आपने आज आना दर्ज नहीं किया है। भूल गए हों, तो मालिक से शिफ्ट जुड़वाएँ।"],
  ["Only the gym's staff clock in", "यह सिर्फ़ जिम के स्टाफ के लिए है"],
  ["This shift ends in the future", "शिफ्ट का खत्म होने का समय अभी आया नहीं है"],
  ["This overlaps another shift of the same person", "इस समय इनकी एक शिफ्ट पहले से है"],
  ["Enter when the shift ended", "शिफ्ट कब खत्म हुई, वह डालें"],
  ["A shift can be at most 16 hours. Check the two times.", "शिफ्ट ज़्यादा से ज़्यादा 16 घंटे की हो सकती है। दोनों समय जाँचें।"],
  // Joining
  ["This joining form is not open. Ask at the gym's desk.", "यह फॉर्म बंद है। जिम के डेस्क पर पूछें।"],
  ["Too many forms from this network. Please ask at the desk.", "इस नेटवर्क से बहुत फॉर्म आ चुके हैं। डेस्क पर पूछें।"],
  ["Too many forms are waiting. Please ask at the desk.", "बहुत फॉर्म जाँच में हैं। डेस्क पर पूछें।"],
  ["This form was already answered", "इस फॉर्म का जवाब पहले ही दिया जा चुका है"],
  ["Someone just used this email for a login. Try again.", "अभी-अभी इस ईमेल से लॉगिन बन गया। फिर कोशिश करें।"],
  ["Pick a plan to record a payment for it", "पेमेंट लिखने के लिए प्लान चुनें"],
  // Plans
  ["{name} already has {plan} from {a} to {b}. Leave the start date empty to renew from {c}.", "{name} का {plan} पहले से {a} से {b} तक है। {c} से रिन्यू करने के लिए शुरू की तारीख खाली छोड़ें।"],
  ["{plan} is switched off. Pick another plan, or switch it on in Memberships.", "{plan} बंद है। दूसरा प्लान चुनें, या सदस्यता पेज से उसे चालू करें।"],
  ["The discount is more than the plan's price (Rs {price})", "छूट प्लान की कीमत (₹{price}) से ज़्यादा है"],
  ["Only the owner can give a discount", "छूट सिर्फ़ मालिक दे सकते हैं"],
  ["Only the owner can choose the end date", "आख़िरी तारीख सिर्फ़ मालिक चुन सकते हैं"],
  ["You already have a plan called {name}", "{name} नाम का प्लान पहले से है"],
  ["Already frozen until {date}", "यह {date} तक पहले से रुका हुआ है"],
  ["This membership is not frozen", "यह प्लान रुका हुआ नहीं है"],
  ["This plan starts on {date}. It can't be frozen before that.", "यह प्लान {date} से शुरू होगा। उससे पहले इसे रोक नहीं सकते।"],
  ["The freeze must start between today and {date}", "रोकने की तारीख आज और {date} के बीच होनी चाहिए"],
  ["A renewal already starts after this membership. Freeze that one instead, or cancel it first.", "इसके बाद का रिन्यूअल पहले से है। उसे रोकें, या पहले उसे रद्द करें।"],
  // Money
  ["A payment with this reference is already recorded", "इस रेफरेंस का पेमेंट पहले से लिखा है"],
  ["This payment reference is already recorded", "इस रेफरेंस का पेमेंट पहले से लिखा है"],
  ["This reference was already sent. Each payment has its own number.", "यह रेफरेंस पहले भेजा जा चुका है। हर पेमेंट का अपना नंबर होता है।"],
  ["The UPI reference (UTR) has 12 digits. Your UPI app shows it on the payment.", "UPI रेफरेंस (UTR) में 12 अंक होते हैं। यह आपके UPI ऐप में पेमेंट पर दिखता है।"],
  ["The desk still has to check your earlier payments. Please ask there.", "डेस्क अभी आपके पहले के पेमेंट जाँच रहा है। वहीं पूछें।"],
  ["This gym doesn't take UPI in the app yet. Please pay at the desk.", "यह जिम अभी ऐप में UPI नहीं लेता। डेस्क पर पैसे दें।"],
  ["Set the gym's UPI id in Settings first", "पहले सेटिंग्स में जिम की UPI ID डालें"],
  ["Nothing is due on this bill", "इस बिल पर कुछ बाकी नहीं है"],
  ["A UPI payment for this bill waits to be checked. Answer it first.", "इस बिल का एक UPI पेमेंट जाँच के लिए रुका है। पहले उसका जवाब दें।"],
  ["The desk cancelled this entry. If you did pay, send it again.", "डेस्क ने यह एंट्री रद्द कर दी। अगर आपने पैसे दिए हैं, तो फिर से भेजें।"],
  ["This bill is already paid", "यह बिल चुकाया जा चुका है"],
  ["Only Rs {due} is due on this bill", "इस बिल पर सिर्फ़ ₹{due} बाकी है"],
  ["Only Rs {due} is due on invoice {number}", "बिल {number} पर सिर्फ़ ₹{due} बाकी है"],
  ["Only Rs {due} is due on this payment", "इस पेमेंट पर सिर्फ़ ₹{due} बाकी है"],
  ["Invoice {number} is already paid", "बिल {number} चुकाया जा चुका है"],
  ["This payment is already voided", "यह पेमेंट पहले ही रद्द है"],
  ["This payment was already confirmed", "इस पेमेंट को पहले ही मंज़ूर किया जा चुका है"],
  ["This payment was already rejected", "इस पेमेंट को पहले ही मना किया जा चुका है"],
  ["This payment was voided, so it has no receipt", "यह पेमेंट रद्द है, इसलिए रसीद नहीं है"],
  ["Enter the amount paid", "कितने पैसे दिए, वह डालें"],
  // Excel
  ["This person was archived in the old list, so they are left out", "पुरानी लिस्ट में यह सदस्य बंद था, इसलिए छोड़ दिया"],
  ["Check the date of this shift", "शिफ्ट की तारीख जाँचें"],
  ["The name is empty", "नाम खाली है"],
  ["The name is too long", "नाम बहुत लंबा है"],
  ["The mobile number needs 10 digits", "मोबाइल नंबर में 10 अंक चाहिए"],
  ["Excel shortened this mobile number. Set the column to Text or Number without decimals, then copy again.", "Excel ने यह मोबाइल नंबर छोटा कर दिया। कॉलम को Text करें, फिर दोबारा कॉपी करें।"],
  ["This mobile number is already a member", "इस मोबाइल नंबर का सदस्य पहले से है"],
  ["The join date is in the future", "जॉइन की तारीख आगे की है"],
  ["Can't read the join date \"{v}\". Write it like 31/12/2026.", "जॉइन की तारीख \"{v}\" समझ नहीं आई। 31/12/2026 की तरह लिखें।"],
  ["Can't read the end date \"{v}\". Write it like 31/12/2026.", "खत्म होने की तारीख \"{v}\" समझ नहीं आई। 31/12/2026 की तरह लिखें।"],
  ["Can't read the due amount \"{v}\"", "बाकी रकम \"{v}\" समझ नहीं आई"],
  ["Can't read the email \"{v}\"", "ईमेल \"{v}\" समझ नहीं आया"],
  ["The due amount can't be negative or this large", "बाकी रकम माइनस में या इतनी बड़ी नहीं हो सकती"],
  ["No plan called \"{v}\". Add it in Memberships, or correct the name.", "\"{v}\" नाम का प्लान नहीं है। सदस्यता पेज पर जोड़ें, या नाम ठीक करें।"],
  ["Pick which plan to use for rows without one", "जिन लाइनों में प्लान नहीं है, उनके लिए प्लान चुनें"],
  ["The first row must have the column names, with at least Name and Mobile", "पहली लाइन में कॉलम के नाम हों, कम से कम Name और Mobile"],
  ["There is nothing to read", "इसमें कुछ नहीं है"],
  ["This doesn't look like a table. Save the sheet as CSV, or copy the cells and paste them.", "यह टेबल जैसा नहीं है। शीट को CSV में सेव करें, या सेल कॉपी करके यहाँ पेस्ट करें।"],
  ["At most {n} members at a time. Split the sheet into parts.", "एक बार में ज़्यादा से ज़्यादा {n} सदस्य। शीट को हिस्सों में बाँटें।"],
  // What a bill or payment is for
  ["Balance from before GymFlow", "GymFlow से पहले का बाकी"],
  ["Paid from the member app", "सदस्य ने ऐप से दिया"],
  ["{plan} membership, {d1} {m1} {y1} to {d2} {m2} {y2} (Rs {off} off)", "{plan} प्लान, {d1} {m1} {y1} से {d2} {m2} {y2} (₹{off} की छूट)"],
  ["{plan} membership, {d1} {m1} {y1} to {d2} {m2} {y2}", "{plan} प्लान, {d1} {m1} {y1} से {d2} {m2} {y2}"],
  ["{plan} membership", "{plan} प्लान"],
  // Training
  ["Enter a weight or at least one measurement", "वज़न या कम से कम एक नाप डालें"],
  ["Nothing to save. Type a line like: bench 60x8x3", "सेव करने को कुछ नहीं है। ऐसे लिखें: bench 60x8x3"],
  ["{name} lifts your body weight. Save the member's body weight first, so strength is counted correctly.", "{name} में शरीर का वज़न उठता है। पहले शरीर का वज़न सेव करें, तभी ताकत सही गिनी जाएगी।"],
  ["You already have an exercise with this name", "इस नाम की आपकी एक्सरसाइज़ पहले से है"],
];

const PARTS: Record<string, string> = {
  "plus 10% for a lean gain": "वज़न बढ़ाने के लिए 10% ज़्यादा", "minus 20% to lose fat": "चर्बी घटाने के लिए 20% कम", "to keep your weight": "वज़न बनाए रखने के लिए",
  "1 or 2": "1 या 2", "3 to 5": "3 से 5", "6 or 7": "6 या 7",
  Jan: "जन॰", Feb: "फ़र॰", Mar: "मार्च", Apr: "अप्रैल", May: "मई", Jun: "जून", Jul: "जुल॰", Aug: "अग॰", Sep: "सित॰", Oct: "अक्टू॰", Nov: "नव॰", Dec: "दिस॰",
};

const exact = new Map(SENTENCES.filter(([en]) => !en.includes("{")));
let patterns: { test: RegExp; keys: string[]; hindi: string }[] | null = null;

function compile() {
  return SENTENCES.filter(([en]) => en.includes("{")).map(([en, hindi]) => {
    const keys: string[] = [];
    const source = en.split(/(\{\w+\})/).map((part) => {
      const key = /^\{(\w+)\}$/.exec(part)?.[1];
      if (key) keys.push(key);
      return key ? "(.+?)" : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }).join("");
    return { test: new RegExp(`^${source}$`), keys, hindi };
  });
}

/** "quads (6.5), chest" with the muscles in Hindi. */
const muscles = (list: string) => list.replace(/[a-z]+/g, (word) => MUSCLE_NAMES[word]?.hi ?? word);

export function apiHindi(text: string): string {
  const whole = exact.get(text);
  if (whole) return whole;
  patterns ??= compile();
  for (const { test, keys, hindi } of patterns) {
    const found = test.exec(text);
    if (found) return fill(hindi, Object.fromEntries(keys.map((key, i) => [key, key === "muscles" ? muscles(found[i + 1]) : PARTS[found[i + 1]] ?? found[i + 1]])));
  }
  return text;
}

/** A sentence from the API in the language the app is showing. */
export const said = (text: string, lang: string) => (lang === "hi" ? apiHindi(text) : text);
