# UdyamSaathi

**Orders first. Spending later.** A voice-first helper for women starting a home business in Maharashtra, in Marathi, Hindi and English.

GHCI 27 Hackathon, Round 2 (Human-Centered AI) · Team: Madhura Joshi, Diya Gupta

**Try it: [udyam-saathi-nine.vercel.app](https://udyam-saathi-nine.vercel.app)** · best on a phone; sign up with a mobile number and a 4-digit PIN

| Her plan | Her rules | Her numbers | Her goal |
|---|---|---|---|
| ![Home screen with the next step and a four-part plan](docs/images/home.png) | ![Rules checklist with the official source on each card](docs/images/rules.png) | ![Cost, profit and what-if results](docs/images/numbers.png) | ![Goal bar filled by confirmed orders](docs/images/orders-goal.png) |

_Screens from the working app, using a test account with test orders._

## The problem

Sunita, our example founder, makes modak at home in Kolhapur. She wonders whether to buy a bigger steamer for ₹5,000. To decide, she needs four answers, and today they sit in four different places:

| Her question | What UdyamSaathi gives her |
|---|---|
| Which rules apply to me? | **Rule Ledger:** a checklist for her business, each item with its official source and who checked it |
| Will I make a profit? | **Number Guard:** cost, profit, break-even and what she earns per hour of her own time |
| Will people buy? | **Proof-of-Demand:** a pre-order page she shares on WhatsApp, and a goal that fills only from orders she has confirmed |
| Who can help me? | **Didi Network:** official offices, plus example founder profiles, clearly labelled as examples |

She can also practise a loan interview with a mock bank officer, and download a Launch Plan and a one-page Family Brief as PDFs.

## How the AI is kept honest

> The AI explains. Code calculates and decides.

- **The AI never writes a rule.** For a rule question it only picks which stored record fits. Code then shows that record's text, its source, and the verdict for her profile.
- **The AI never does maths.** Every amount comes from Number Guard, which is plain, tested Python.
- **If no record fits, the app is built to say so** and to name the office that can answer.
- **Everyday business advice is allowed**, but it is labelled as AI advice, and points about licences, taxes, schemes or loans are removed by code.

[How it works](docs/walkthrough.md) follows Sunita through each step, with the file behind it.

## Architecture

```mermaid
flowchart LR
    F["Founder's phone<br/>React web app"] --> API
    C["Customer's phone<br/>pre-order page"] --> API
    subgraph API["FastAPI server"]
        R["Rules engine"]
        N["Number Guard"]
        A["Ask and advice"]
        S["Shop, orders, PDFs, interview"]
    end
    L["Rule Ledger<br/>YAML files in Git"] --> DB
    API --> DB[("Postgres")]
    A --> AI["Sarvam AI<br/>speech, language model, translation"]
    API --> SMS["Message Central<br/>one-time codes by SMS"]
```

| Layer | What we use |
|---|---|
| App | React 19, TypeScript, Vite; installs on a phone as a PWA |
| Server | Python 3.12+, FastAPI, plain SQL through psycopg |
| Database | PostgreSQL with pgvector, hosted on Neon |
| Speech | Sarvam Saaras v4 (listening), Bulbul v3 (speaking) |
| Language AI | Sarvam-105B, and Mayura for translating advice |
| Hosting | Vercel |

## Results, and what is still open

| Check | Result |
|---|---|
| Automated tests | 314 pass, with the mock AI and a real Postgres |
| 40 questions in 3 languages, on the live app (24 Dec 2026) | 106 of 120 correct in the latest full run; the last four runs scored 104 to 109 |
| Active rules in the ledger | 42 |

- **The team has not reviewed the 40 test questions.** They were drafted with AI, like the records they test. [How the test is scored](eval/README.md).
- **Rules:** our team has checked the main point of all 42 against their official pages. This was not a legal review.
- **Marathi and Hindi** text still needs a native speaker's review.
- **The founder profiles are examples**, not real mentors.
- **Schemes:** we could not confirm that PMEGP, CMEGP or PMFME are open for new applications, so the app tells her to ask the District Industries Centre first.

Not built yet: a WhatsApp bot, automatic tracking of rule changes, and rules for other states. Not done yet: a trial with women founders, and a review by a CA or DIC officer.

## Run it on your computer

You need Python 3.12+, Node 22, and Docker Desktop (running). No API keys are needed: AI and speech start in mock mode, which returns sample results and says so.

**Windows**, from the repo folder in PowerShell. This one command sets everything up and runs the tests:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
```

Then start the two parts in two terminals:

```powershell
cd apps\api; .\.venv\Scripts\activate; uvicorn app.main:app --reload
cd apps\web; npm run dev
```

**macOS or Linux:**

```bash
cp .env.example .env
docker compose up -d --wait db
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m app.db.migrate        # creates the tables
python -m app.ledger.ingest     # loads the rules
python -m pytest -q
uvicorn app.main:app --reload
```

In a second terminal: `cd apps/web && npm install && npm run dev`.

Open the app at http://localhost:5173 and the API reference at http://localhost:8000/docs.

- **No Docker?** Create a free Postgres on [Neon](https://neon.tech) and put its connection string in `.env` as `DATABASE_URL`.
- **Tests skipped?** The database isn't running, or the rules aren't loaded.
- **Real AI?** Set `SARVAM_API_KEY`, `LLM_PROVIDER=sarvam` and `VOICE_PROVIDER=sarvam` in `.env`.

To put your own copy online, see [Running the live app](docs/operations.md).

## Find your way around

```
apps/web/src/screens/        one file per screen
apps/web/src/lib/i18n.ts     most of the app's text, in three languages
apps/api/app/
  routers/                   API endpoints
  services/rules_engine.py   which rules and schemes apply to her
  services/ask.py            the Ask chat
  numberguard/               all money calculations
  documents/                 Launch Plan and Family Brief PDFs
  llm/  voice/               AI and speech services, swappable
  prompts/                   the prompts, one file each
  library/                   official documents Ask can quote from
  db/migrations/             the database, as numbered SQL files
apps/api/tests/              automated tests
data/ledger/records/         the rules, one YAML file each
eval/                        the 40-question test
docs/                        the guides below
```

| Guide | What it covers |
|---|---|
| [How it works](docs/walkthrough.md) | Each step of the app, the code behind it and why |
| [The database](docs/database.md) | Tables and safety rules, in plain words |
| [Official document library](docs/library.md) | The documents Ask can quote, and what was left out |
| [The 40-question test](eval/README.md) | How Ask is tested and scored |
| [Running the live app](docs/operations.md) | Accounts, settings and deploying |

## Privacy

Voice is turned into text and not saved by our server. Speech and questions are sent to Sarvam AI to be processed, and a phone number goes to Message Central only when a code is sent. PINs and her own phone number are stored only as hashes, and customers' numbers are encrypted. We never ask for Aadhaar. She can delete all her data from Settings.

_Guidance, not legal advice. Confirm with your District Industries Centre or a CA before filing._
