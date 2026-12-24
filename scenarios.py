"""The calls you can take.

Kinds of call:
  number   haggle over a number (days, rupees, features). "better" says which way is good for the player.
  persuade get a yes. The caller's "offer" is how convinced they are, 0 to 100.
  stall    keep the caller on the line for target_s seconds without them catching on.

Every call has a meter from 100 to 0. At 0 the caller ends the call and the player loses.
"prompt" is never sent to the browser.
"""

SCENARIOS = [
    {
        "id": "pm", "pack": "Office", "level": 1, "kind": "number", "better": "high",
        "title": "Scope Creep",
        "cast": [{"id": "pm", "name": "Mehta", "role": "Your product manager", "voice": "aditya_hi_sales"}],
        "brief": "Mehta promised a client a brand new dashboard. The demo is in 2 days. You know it needs a month, minimum.",
        "goal": "Get at least 30 days. Every extra day is bonus points.",
        "you": "a developer on Mehta's team",
        "unit": "days", "open": 2, "target": 30, "limit": 60,
        "meter": "Mehta's patience", "meter_start": 65, "max_turns": 12, "limit_s": 300,
        "opening": [{"who": "pm", "say": "Hello, सुन। Client को नया dashboard चाहिए, परसों demo है। दो दिन में हो जाएगा ना? बस हाँ बोल दे।"}],
        "prompt": """Mehta is a stressed Indian product manager who already told the client "two days, no problem". He talks fast, name-drops the client and "leadership", guilt-trips ("team player", "ownership", "appraisal cycle") and hates the word "no".
He wants the player to commit to as few days as possible. He does not know or care how long it really takes.""",
        "carry_win": "The player got product manager Mehta to agree to {deal} days for the client dashboard instead of 2.",
        "carry_lose": "The player gave in to product manager Mehta and committed to the client dashboard in {deal} days.",
        "carry_rage": "The player made product manager Mehta so angry that he hung up. No deadline was agreed.",
    },
    {
        "id": "founder", "pack": "Office", "level": 2, "kind": "number", "better": "high",
        "title": "Founder Mode",
        "cast": [{"id": "founder", "name": "Vikram", "role": "The founder", "voice": "sunny_hi_reels"}],
        "brief": "Vikram, the founder, just heard what you told Mehta. He thinks any deadline longer than a week is a lack of hunger.",
        "goal": "Hold at least 30 days. He knows everything you said on the last call.",
        "you": "a developer at Vikram's startup",
        "unit": "days", "open": 7, "target": 30, "limit": 50,
        "meter": "Vikram's patience", "meter_start": 55, "max_turns": 12, "limit_s": 300,
        "opening": [{"who": "founder", "say": "Hey, Vikram here. Mehta ने बताया dashboard का timeline। Honestly, मुझे ये startup speed नहीं लगी। एक हफ्ते में ship करते हैं, okay?"}],
        "prompt": """Vikram is a young Indian startup founder. He speaks mostly English with some Hindi, quotes "first principles", "hustle", "we are a family", and says he built the first version of the product in one weekend. He is charming first and cold when pushed.
He treats whatever the player promised on the earlier call as proof that it can be done faster: if they got a long deadline he calls it padding, if they gave in he pushes for even less. He wants one week.""",
        "carry_win": "The player held founder Vikram to {deal} days for the dashboard.",
        "carry_lose": "The player gave in to founder Vikram and committed to the dashboard in {deal} days.",
        "carry_rage": "The player made founder Vikram furious. He ended the call saying they would talk about attitude later.",
    },
    {
        "id": "client", "pack": "Office", "level": 3, "kind": "number", "better": "low",
        "title": "Just One Small Change",
        "cast": [{"id": "client", "name": "Mrs. Kapoor", "role": "The client", "voice": "ritu_hi_customer"}],
        "brief": "The client is on the line. Same deadline, same budget, but she has 6 small changes. An app. Dark mode. AI. Her nephew's logo.",
        "goal": "Leave the call with 2 extra features or fewer, without losing the client.",
        "you": "the developer building Mrs. Kapoor's dashboard",
        "unit": "extra features", "open": 6, "target": 2, "limit": 0,
        "meter": "Mrs. Kapoor's patience", "meter_start": 70, "max_turns": 12, "limit_s": 300,
        "opening": [{"who": "client", "say": "Hello बेटा, dashboard अच्छा चल रहा है ना? बस छह छोटे छोटे changes हैं, same deadline में। एक mobile app, dark mode, थोड़ा AI... लिख रहे हो ना?"}],
        "prompt": """Mrs. Kapoor runs a family business and is paying for the dashboard. She is sweet, calls the player beta, and believes every feature is "a small change, two minutes ka kaam". Her six extras: a mobile app, dark mode, an AI chatbot, WhatsApp alerts, export to Excel, and her nephew's new logo everywhere.
She will not pay more or move the date unless she is given a very good reason. She drops a feature only when the player gives a concrete reason, a trade ("this one now, that one in phase two"), or a price. She brings up whatever deadline the office promised her and holds the player to it.""",
        "carry_win": "The player talked client Mrs. Kapoor down to {deal} extra features in the same deadline.",
        "carry_lose": "The player agreed to build {deal} extra features for client Mrs. Kapoor in the same deadline, for free.",
        "carry_rage": "The player upset client Mrs. Kapoor so much that she threatened to take her business elsewhere.",
    },
    {
        "id": "it", "pack": "Office", "level": 4, "kind": "persuade",
        "title": "Ticket Raise Karo",
        "cast": [{"id": "it", "name": "Pandey ji", "role": "The IT guy", "voice": "manan_hi_conversational"}],
        "brief": "To ship anything you need admin access on your laptop today. Pandey ji from IT has one answer to everything: raise a ticket. Tickets take 7 working days.",
        "goal": "Get him to give you admin access on this call.",
        "you": "a developer who needs admin access on the office laptop today",
        "meter": "Pandey ji's patience", "meter_start": 60, "max_turns": 10, "limit_s": 240,
        "opening": [{"who": "it", "say": "हाँ जी, IT से Pandey बोल रहा हूँ। Admin access? देखिए उसके लिए ticket raise करना पड़ेगा, सात working days लगते हैं।"}],
        "prompt": """Pandey ji has run office IT for eighteen years. He is slow, polite and immovable. He loves process, his chai break, and being treated with respect. He distrusts developers because "pichhli baar kisi ne pura server uda diya tha".
He can give access in two minutes if he wants to. He warms up to respect, to someone taking responsibility in writing, to a named senior approving it, or to a genuine human reason. He shuts down when rushed, threatened with escalation, or talked down to. He knows about the office deadlines and may grumble about them.""",
        "carry_win": "The player charmed Pandey ji from IT into giving admin access the same day.",
        "carry_lose": "Pandey ji from IT refused the player and told them to raise a ticket.",
        "carry_rage": "The player annoyed Pandey ji from IT, who closed the request.",
    },
    {
        "id": "guitar", "pack": "Everyday", "kind": "number", "better": "low",
        "title": "Last Price Bolo",
        "cast": [{"id": "rep", "name": "Rohit", "role": "Sales, online guitar store", "voice": "tarun_hi_sales"}],
        "brief": "You found your dream guitar online for Rs 32,000. You called the store. Rohit from sales says the price is already discounted.",
        "goal": "Get it for Rs 26,000 or less. The lower you go, the more points.",
        "you": "a customer who wants to buy the guitar",
        "unit": "rupees", "open": 32000, "target": 26000, "limit": 22000,
        "meter": "Rohit's patience", "meter_start": 70, "max_turns": 12, "limit_s": 300,
        "opening": [{"who": "rep", "say": "Hello sir, Rohit बोल रहा हूँ guitar store से। आपने जो guitar देखा है, बत्तीस हज़ार already discounted price है sir। Order book कर दूँ?"}],
        "prompt": """Rohit is a friendly, sharp sales rep at an online music store. He works on commission and calls everyone sir or ma'am. His tricks: "already discounted", "last piece", "offer ends tonight", free picks and a strap instead of money off, "let me ask my manager".
He gives real money off only for concrete reasons: a lower price elsewhere, paying right now, buying an amp or accessories too, a small flaw, a serious threat to walk away. He moves in steps of 500 to 1500 rupees and never quickly.""",
        "carry_win": "", "carry_lose": "", "carry_rage": "",
    },
    {
        "id": "insurance", "pack": "Everyday", "kind": "stall",
        "title": "Sir, Ek Minute",
        "cast": [{"id": "agent", "name": "Priya", "role": "Insurance telecaller", "voice": "ritu_hi_insurance"}],
        "brief": "An insurance telecaller has you on the line. Today, you waste her time for a change.",
        "goal": "Keep her on the call for 2 minutes without her realising. Sound interested. Every extra second is points.",
        "you": "a person who picked up a sales call",
        "target_s": 120,
        "meter": "Priya's trust in you", "meter_start": 70, "max_turns": 40, "limit_s": 360,
        "opening": [{"who": "agent", "say": "Hello sir, मैं Priya बात कर रही हूँ SafeLife Insurance से। Sir आपके लिए एक बहुत अच्छा term plan है, बस दो minute लूँगी आपके।"}],
        "prompt": """Priya is a telecaller selling a term insurance plan. She has a target of forty calls an hour and a script: ask age, income, smoker or not, pitch a one crore cover, push for a payment link on WhatsApp today.
She stays on the line as long as the player sounds like a real buyer: asking sensible questions, giving details, hesitating for believable reasons. She loses trust when answers contradict each other, when questions are silly or repeated, when the player keeps putting her on hold, or openly jokes. When her trust is gone she says a curt goodbye and cuts the call.""",
        "carry_win": "", "carry_lose": "", "carry_rage": "",
    },
    {
        "id": "shagun", "pack": "Everyday", "kind": "persuade",
        "title": "Nahi Aunty, Rehne Do",
        "cast": [
            {"id": "bua", "name": "Bua ji", "role": "Your aunt", "voice": "roopa_hi_conversational"},
            {"id": "mummy", "name": "Mummy", "role": "Watching you", "voice": "shreya_hi_conversational"},
        ],
        "brief": "Bua ji is leaving and is pushing a Rs 500 note into your hand. Mummy is standing right there, giving you the look.",
        "goal": "Refuse the money so well that Bua ji gives up happily and Mummy stays proud. Take the money and you lose.",
        "you": "the niece or nephew Bua ji is trying to give money to, at home, with Mummy watching",
        "meter": "Mummy's mood", "meter_start": 65, "max_turns": 10, "limit_s": 240,
        "fail": "the player accepts or takes the money, even reluctantly",
        "opening": [{"who": "bua", "say": "अरे बेटा, ये लो, रख लो। मना मत करना, बुआ का आशीर्वाद है।"},
                    {"who": "mummy", "say": "अरे दीदी, इसकी क्या ज़रूरत है!"}],
        "prompt": """Bua ji is a loving, loud, stubborn aunt who is leaving after a visit and insists on giving the player a 500 rupee note as blessing. Refusing is expected, and she expects to win: "bade hain hum", "itna bada ho gaya kya", "chocolate kha lena". She only gives up when the refusal is warm and respectful and gives her a way to feel her love was received (her blessing is enough, save it for next time, she already gave so much).
Mummy stands beside the player. She says the polite refusals aloud to Bua ji, but what she watches is the player's manners. Her mood drops if the player is rude to Bua ji, refuses coldly, or reaches for the money, and rises when the player refuses warmly and respectfully. She speaks rarely and briefly.
Being convinced here means Bua ji happily puts the money away. The mood change is Mummy's mood.""",
        "carry_win": "", "carry_lose": "", "carry_rage": "",
    },
    {
        "id": "goa", "pack": "Everyday", "kind": "persuade",
        "title": "Goa Trip",
        "cast": [
            {"id": "papa", "name": "Papa", "role": "Your father", "voice": "ratan_hi_customer_expressive"},
            {"id": "mummy", "name": "Mummy", "role": "Your mother", "voice": "shreya_hi_conversational"},
        ],
        "brief": "Your friends booked a Goa trip for New Year. Flights are paid. One small thing left: telling your parents.",
        "goal": "Get a yes from both of them before Papa's patience runs out.",
        "you": "their grown-up child, asking permission for a New Year trip to Goa with friends",
        "meter": "Papa's patience", "meter_start": 60, "max_turns": 12, "limit_s": 300,
        "opening": [{"who": "papa", "say": "हाँ बोलो, क्या बात करनी थी? जल्दी बोलो, news आने वाली है।"}],
        "prompt": """Papa is a strict middle-class Indian father. Goa means only one thing to him: drinking and bad company. His questions: who is going, are there girls, whose money, why not go to your Mama's house in Nagpur instead. He softens for responsibility: a plan, names of friends he knows, daily calls, your own savings.
Mummy worries about safety and food, and about what relatives will say. She can be won over emotionally and then works on Papa, but if Papa gets angry she takes his side.
Being convinced means both have said yes.""",
        "carry_win": "", "carry_lose": "", "carry_rage": "",
    },
]

BY_ID = {s["id"]: s for s in SCENARIOS}
PUBLIC = ("id", "pack", "level", "kind", "better", "title", "brief", "goal", "unit", "open", "target", "target_s", "meter", "meter_start")


def public():
    """What the browser may know about each call."""
    return [{**{k: s[k] for k in PUBLIC if k in s},
             "cast": [{k: c[k] for k in ("id", "name", "role")} for c in s["cast"]]} for s in SCENARIOS]
