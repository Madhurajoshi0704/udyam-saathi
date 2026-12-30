# How UdyamSaathi works

This follows Sunita, our example founder, through the app. Each section says **what it does**, **where the code is**, and **why it's built that way**.

## The one rule behind everything

> **The AI explains. Code calculates and decides.**

A normal chatbot can say a wrong licence limit or invent a number. For a first-time business owner that costs money. So in UdyamSaathi:

- Rules come only from **ledger records** that have an official source and a date.
- Numbers come only from the **Number Guard** (plain Python maths).
- Yes/no decisions (do I need FSSAI? am I eligible for CMEGP?) come from the **rules engine**, not the AI.
- The AI turns speech into form fields, picks which record answers a question, and gives everyday business advice, labelled as AI advice. It never writes a rule's verdict or does a calculation.

## Sunita's journey, and the code behind each step

| She does | What happens | Code |
|---|---|---|
| Opens the site | Straight to Log in / Sign up, in her phone's language (Marathi, Hindi, else English); a मराठी / हिंदी / English switch sits in the corner | `web/src/screens/Start.tsx`, `lib/session.tsx` |
| Picks Log in or Sign up, sets phone + PIN (Sign up shows the consent first) | Phone stored only as a secret hash, PIN hashed with argon2 | `api/app/routers/auth.py`, `core/security.py` |
| Forgets her PIN | A one-time code to her phone, then a new PIN (see 10) | `POST /auth/otp`, `POST /auth/reset-pin`, `services/otp.py` |
| Holds the mic and talks | Audio goes to speech-to-text, then is thrown away (never saved) | `web/src/components/VoiceInput.tsx`, `api/app/routers/voice.py` |
| Sees "Is this correct?" | AI turns her words into profile fields; anything invalid is dropped; missing fields get a pre-written follow-up question | `api/app/services/profile.py`, `services/profile_rules.py` |
| Confirms her profile | Profile saved | `PUT /profile` |
| Opens **Rules** | Rules engine checks every ledger record against her profile | `services/rules_engine.py` |
| Opens **Numbers** | Number Guard computes cost, margin, break-even, cash needed, 3 what-ifs | `api/app/numberguard/` |
| Hears the numbers explained | A sentence we wrote in advance, with her numbers filled in by code | `services/costing.py`, `services/explain_text.py` |
| Asks "Do I need a licence?" | A chat: each answer under her question, with buttons to read it again in Marathi, Hindi or English. Same records, the advice part is translated, not rewritten | `services/ask.py`, `web/src/screens/Ask.tsx` |
| Changes her district or business in Settings | Sees which rules change, confirms with a code by SMS (or her PIN if SMS is switched off), then everything uses the new details | `POST /profile/preview`, `PUT /profile` |
| Deletes her data | A red warning says what will go; she types her PIN twice. Then one `DELETE FROM users`; the database removes everything linked | `DELETE /me` + `ON DELETE CASCADE` |

## The main pieces

### 1. Rule Ledger (`data/ledger/records/*.yaml`)
One YAML file per rule. Each has: the official link, the exact sentence from the source, the date it takes effect, machine values (`facts`), and conditions (`applicability`). Loading them: `python -m app.ledger.ingest`.
**Why YAML in Git?** Every change to a rule is visible in the history, so a second person can review it.

### 2. Rules engine (`services/rules_engine.py`)
Reads conditions like "turnover ≤ `registration_max_turnover_inr`" and checks them against her profile.
- The limit comes from the record's `facts`, never hard-coded, so when the government changes it you edit one YAML file.
- If something it needs is missing (say her yearly sales), the answer is **"need more info"**, never a guess.

### 3. Number Guard (`numberguard/engine.py`)
Plain maths with `Decimal` (exact money, no float errors). Same inputs always give the same output, and every run is saved unchanged in `calculations`. Tests check Sunita's numbers to the paisa.

Her own time counts too. If she gives her hours for one batch (making, packing, delivery), Number Guard works out her hours in a month and what she earns per hour after all costs (version ng-1.1.0). Without this, her work looks free.

She can also say her costs in one go ("rice flour 60, gas 20, 21 pieces in a batch..."). `services/costing_rules.py` places each number she said into a form field by its keywords, in Marathi, Hindi or English; it never calculates. She checks the filled form, then presses Calculate. With real AI switched on, the model does this first and the keyword reader fills what it missed. Only numbers she really said are kept.

### 4. Ask (`services/ask.py`)

<img src="images/ask.png" width="260" alt="An answer in Ask, with the verdict for her, the full rule and its official source">

The AI never writes what she reads about a rule. It only does two things: says whether the records we found answer her question, and picks the one or two that do. The answer is then put together by code from text people wrote:
- each picked record's checked summary in her language, and
- if her profile is confirmed, the rules engine's verdict for her (for example "For you: Needed", with the pre-written reason and her numbers filled in).

Why: an earlier version let the AI write the answer and only checked its numbers and sources. A sentence like "you do not need FSSAI registration" cited the right record and got through. A checker cannot reliably catch a wrong "not", so we removed the chance. `tests/test_ask_trust.py` uses an AI that lies on purpose and checks none of its words reach her.

First the AI sorts her question: a rule question, an everyday business question ("a customer has not paid, what do I do?"), both at once, or off-topic. Then she gets up to four kinds of answer, each labelled so she can tell them apart:
1. **Checked rule.** A record answers her, so she sees its summary, the verdict for her, and the source. A record the AI picks wins over the label it gave the question.
2. **What I do know.** A rule question with no exact record gets the nearest records on the subject, plus the office to ask. It never gets a guess.
3. **From an official document, not checked by our team.** The AI finds a passage in an official document (`app/library/docs/`), copies a quote and explains it. Code shows this only if the quote is in the stored passage word for word and every number in the explanation is in the quote (`services/library_answer.py`).
4. **Business advice from AI.** Three practical points, using only her own price and cost per piece. Code drops a point that names a licence, tax, scheme, loan, fine or law, uses a number she did not give, or is in the wrong language (`services/advice.py`).

Off-topic, medical or harmful questions are refused, with the official places that can help. Follow-ups work because the last three turns go with the question. Business questions we could not answer are kept for reviewers with no account link (`ask_gaps`, `GET /reviewer/gaps`), and the consent screen says so. Every attempt is logged in `ai_events` with the AI's raw output. `POST /ask?trace=1` returns that output for testing.

### 5. Adapters (`llm/`, `voice/`)
The rest of the code never talks to a specific AI company. Each service is one class, so it can be swapped.

The live site uses Sarvam: Saaras for speech to text (`voice/sarvam.py`), Bulbul for reading answers aloud in a woman's voice, and sarvam-105b as the language model (`llm/sarvam_llm.py`). There is also a Claude adapter for the language model.

Without keys, everything runs in **mock** mode. The mock speech service returns a sample sentence, and the app labels it as a sample. [Running the live app](operations.md) explains how to switch real AI on and test it.

### 6. Proof-of-Demand (`services/sell.py`, `screens/Sell.tsx`, `Orders.tsx`, `PublicShop.tsx`)

<img src="images/shop-marathi.png" width="260" alt="The pre-order page a customer sees, in Marathi">

Before she spends on an oven, she tests demand. She lists what she sells and makes a pre-order page. The link goes out on WhatsApp, and her customers order without any login or payment: a pre-order is a promise to buy. Orders land in her inbox, where she can call or WhatsApp the customer, confirm and mark them delivered.

Her goal ("a big steamer, ₹5,000") fills up only from orders she has **confirmed**. Anyone can open her page and type a name, so a new order counts for nothing until she calls the customer back and presses Confirm; the screen shows how many are waiting. It fills with the money she **keeps** from each order, not the sales total: quantity times the Number Guard figure "you keep per piece". The screen then says how many more pieces pay for it, with the same rounding-up rule Number Guard uses. If she hasn't done her numbers yet, it says so instead of guessing.

Before the page goes live she ticks a box saying she has FSSAI registration or will get it before handing over any order, with a link to the Rules screen.

For real customers the page is built to survive a weak signal and strangers: a second tap within 10 minutes returns the first order instead of a copy; each order gets a 6-letter code she can quote on the phone; one device can place at most 20 orders an hour, one number 10 a day, and the page 300 a day; a hidden field catches form-filling bots; and if the network drops, the page says exactly what to do. Numbers and addresses are compared using keyed hashes, so the limits work without reading anyone's number. The page tells customers that only the seller sees their name and number.

Safety details: the server sets every price (a customer can't send their own), customer phone numbers are encrypted with AES-GCM, and simple limits stop a stranger flooding her inbox.

### 7. Launch Plan and Family Brief (`documents/`)
Two PDFs from the Home screen, in her language. The **Launch Plan** has her business, her numbers, the what-if cases, each rule with its source and trust stamp, schemes (never shown as open unless confirmed), her pre-orders, and next steps. The **Family Brief** is one page in plain words for her husband or in-laws: what she will make, how much money it needs, when it pays back, what happens if sales are 30% lower, and how they can help.

How it works: `service.py` reads her saved profile, latest Number Guard result, checklist and orders. Every sentence comes from `texts.py`, written by us, with the numbers filled in; no AI writes any of it. `pdf.py` draws it with fpdf2 and bundled Noto fonts, with text shaping on so Marathi conjuncts (क्ष, त्र, श्री) join correctly. Each PDF is saved in the `documents` table with the calculation and rule versions it used, and the footer prints that reference. On a phone, the button opens the share sheet so she can send it on WhatsApp.

The Launch Plan also has **her first four weeks** (set up, test demand, first batch, decide), built from her checklist and what she has done in the app, and a **one-table summary for a bank or DIC officer**: her own money, cash needed, the shortfall, expected profit, break-even, confirmed pre-orders and registrations needed, marked as her own unaudited estimates.

The explanation under her numbers is also a pre-written sentence filled by code. In an early test the model wrote it in English for a Marathi user, used a what-if margin as hers and added loan advice, so it no longer writes it.

The web app installs on a phone like an app (manifest and icons) and opens even on a dropped connection (`public/sw.js` keeps the app's files; her data and rules always come fresh from the server).

### 8. Didi Network (`services/network.py`, `screens/Network.tsx`)
Two lists. **Where to get official help** comes from the Rule Ledger's contact records, with the same source and trust stamp as the rules. **Women who started like you** are, for now, example profiles: each card says "Example profile", and a banner says they are not real people yet. The database itself refuses a non-example person unless someone is named as having verified them.

Matching is plain: same district first, then the same product, then a shared language, and the reasons are shown on the card. When she asks for help, she picks a topic (prices, FSSAI, first customers, packing, first loan) and gets a pre-written message with her product and district filled in. For an example profile nothing can be sent; with a real person she would read the message and send it on WhatsApp herself.

### 9. Look and feel (`apps/web/src/index.css`)
One stylesheet holds the whole look: a dark night-plum theme with gold buttons, the Mukta font (made for Devanagari and Latin together), and a rangoli drawn in SVG (`components/Rangoli.tsx`). Five tabs sit at the bottom so she can reach Home, Numbers, Sell, Orders and Ask with a thumb. Home shows one next step and her four-part plan. The PIN is typed into four boxes laid over one real input, so the number pad and paste work as usual. District names and dates show in Marathi or Hindi; digits stay Latin so prices, phone numbers and dates read the same way.

Every field shows a grey example. It is only a hint and is never saved, so an example can't end up in her numbers or PDFs.

### 10. Codes by SMS (`services/otp.py`, `services/sms.py`)
Used for a forgotten PIN and for changing district, business or kind of business on a saved profile.
- **Sending:** `services/sms.py` is the only file that talks to an SMS service. The live site uses Message Central, tested on one real number on 24 Dec 2026. An adapter for Fast2SMS is also written, but has not been tested.
- A code is never shown on screen. If no service is set, a forgotten PIN cannot be reset (the screen says to ask the team) and a profile change is confirmed with her PIN.
- Safety: we never store a code in readable form. Codes last 10 minutes, allow 5 tries, work once, at most 3 an hour and 6 a day per account, and at most 40 SMS a day for the whole app (`SMS_DAILY_CAP`), so nobody can drain the SMS credit. A number nobody registered never gets an SMS. The answer to "send a code" is the same for any number, so no one can find out who uses the app.
- Aadhaar is not collected.

### 11. Speed and limits

- The API runs in Vercel's Singapore region (`"regions": ["sin1"]` in `vercel.json`), next to the Neon database. In Washington, every query crossed the world: a profile save took 2.4 s, now about 0.4 s.
- Sarvam allows about 60 model calls a minute, and each question on Ask uses two or three of them. When Sarvam is busy, Ask says "too many people are asking, try again in a minute" and shows a Try again button. It never says "no official record" in that case.

## Terms used here

- **Embedding / pgvector:** a list of numbers that represents the meaning of a text, so we can find similar text. pgvector stores them in Postgres.
- **Hybrid search:** meaning-similarity (60%) plus keyword match (40%), plus a boost when she names a scheme.
- **Abstain:** the system deliberately doesn't answer because it can't verify one.
- **Cascade delete:** deleting a parent row automatically deletes its children.
- **argon2:** a slow-on-purpose hashing method, so a stolen database can't easily reveal PINs.
