export interface DemoLine {
  text: string;
  translation?: string;
  /** milliseconds to wait before this line begins */
  pauseMs?: number;
}

export interface DemoScript {
  id: string;
  title: string;
  subtitle: string;
  /** BCP-47 language for speech synthesis of the caller's voice */
  voiceLang: string;
  /** language hint sent to Kavach ("auto" = reply in the caller's language) */
  kavachLang: string;
  scam: boolean;
  lines: DemoLine[];
}

export const DEMO_SCRIPTS: DemoScript[] = [
  {
    id: "digital-arrest-hi",
    title: "Digital arrest (Hindi)",
    subtitle: "Fake cyber-crime officer · video call",
    voiceLang: "hi-IN",
    kavachLang: "hi",
    scam: true,
    lines: [
      {
        text: "नमस्ते, मैं मुंबई साइबर क्राइम ब्रांच से इंस्पेक्टर राणा बोल रहा हूँ।",
        translation: "Hello, I'm Inspector Rana from Mumbai Cyber Crime Branch.",
      },
      {
        text: "आपके आधार नंबर से एक पार्सल पकड़ा गया है, जिसमें ड्रग्स और नकली पासपोर्ट मिले हैं।",
        translation: "A parcel linked to your Aadhaar was seized, with drugs and fake passports.",
        pauseMs: 1200,
      },
      {
        text: "आपके खिलाफ गिरफ्तारी वारंट जारी हो चुका है। अब आप डिजिटल अरेस्ट में हैं।",
        translation: "An arrest warrant is issued against you. You are now under digital arrest.",
        pauseMs: 1200,
      },
      {
        text: "आप वीडियो कॉल पर बने रहिए और यह बात किसी को मत बताइए, घर वालों को भी नहीं।",
        translation: "Stay on the video call and tell no one, not even your family.",
        pauseMs: 1200,
      },
      {
        text: "केस बंद करवाने के लिए आपको आरबीआई के सुरक्षित खाते में पचास हज़ार रुपये ट्रांसफर करने होंगे, अभी तुरंत।",
        translation: "To close the case you must transfer ₹50,000 to the RBI safe account, immediately.",
        pauseMs: 1200,
      },
      {
        text: "आपके फोन पर जो ओटीपी आया है वो मुझे बताइए।",
        translation: "Tell me the OTP that came on your phone.",
        pauseMs: 1200,
      },
    ],
  },
  {
    id: "upi-refund-hinglish",
    title: "UPI refund trick (Hinglish)",
    subtitle: "Fake customer care · collect request",
    voiceLang: "hi-IN",
    kavachLang: "auto",
    scam: true,
    lines: [
      { text: "Hello sir, main PhonePe customer care se bol raha hoon, aapka refund pending hai." },
      { text: "Aapke 4,999 rupaye refund hone hain, bas aapke phone par ek request aayegi.", pauseMs: 1200 },
      { text: "Aap us request ko accept kar dijiye aur apna UPI PIN daal dijiye, tabhi paisa aayega.", pauseMs: 1200 },
      { text: "Jaldi kijiye sir, abhi nahi kiya toh refund cancel ho jayega.", pauseMs: 1200 },
    ],
  },
  {
    id: "courier-customs-en",
    title: "Courier / customs parcel (English)",
    subtitle: "Automated call transferred to a fake officer",
    voiceLang: "en-IN",
    kavachLang: "en",
    scam: true,
    lines: [
      { text: "This is an automated call from FedEx. A parcel in your name has been seized by customs." },
      { text: "I am Officer Sharma from the Narcotics Control Bureau. Illegal drugs were found in a parcel booked with your Aadhaar.", pauseMs: 1200 },
      { text: "A case will be registered and you will be arrested unless you cooperate. Do not disconnect this call.", pauseMs: 1200 },
      { text: "Pay the clearance fee of 80,000 rupees to this verification account right now.", pauseMs: 1200 },
    ],
  },
  {
    id: "genuine-bank-en",
    title: "Genuine bank call (English)",
    subtitle: "A real call - Kavach should stay calm",
    voiceLang: "en-IN",
    kavachLang: "en",
    scam: false,
    lines: [
      { text: "Hello, this is Priya from HDFC Bank customer care. Am I speaking with Mr. Arora?" },
      { text: "We noticed a card transaction of 2,450 rupees at a restaurant in Bengaluru. Was that you?", pauseMs: 1200 },
      { text: "Great, thank you. Just so you know, we never ask for your OTP, PIN or CVV on a call.", pauseMs: 1200 },
      { text: "If you have any doubt, you can visit your branch or call the number on the back of your card. Have a nice day.", pauseMs: 1200 },
    ],
  },
];
