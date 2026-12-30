# Running the live app

For whoever runs UdyamSaathi: the accounts behind it, the settings, and how to deploy a copy.

## The accounts

| Service | What it does | If it stops |
|---|---|---|
| **GitHub** | Holds the code. A push to `main` updates the live site | No updates; the site stays up |
| **Vercel** | Hosts the website and the API, and holds all the secret keys | The site is down |
| **Neon** | The Postgres database: accounts, profiles, orders, rules | Nobody can log in, and most features stop |
| **Sarvam AI** | Speech, the Ask chat, and filling forms from speech | Ask shows an error and real speech stops; rules, numbers and orders still work |
| **Message Central** | Sends one-time codes by SMS | A forgotten PIN can't be reset, and changes to a saved district or business can't be confirmed |

Google Fonts also serves the app's font. It needs no account.

## Settings

Set these in Vercel under **Settings > Environment Variables**. For local use they go in `.env`; [`.env.example`](../.env.example) lists them all.

| Name | Value |
|---|---|
| `DATABASE_URL` | The Neon connection string, with pooling **off** |
| `AUTO_SETUP` | `true`: creates the tables and loads the rules at start |
| `JWT_SECRET` | Long random text; signs logins |
| `PHONE_PEPPER` | Long random text; protects phone numbers. See the warning below |
| `LEDGER_ALLOW_UNREVIEWED` | `true` also shows rules the team has not checked yet, stamped as such. Today all 42 are checked |
| `LLM_PROVIDER`, `VOICE_PROVIDER` | `sarvam`, or `mock` to switch real AI off |
| `SARVAM_API_KEY` | From the Sarvam dashboard |
| `OTP_PROVIDER` | `messagecentral`, or `none` to switch SMS off |
| `MESSAGECENTRAL_AUTH_TOKEN` | From the Message Central console, Developer Guide > API Credentials |
| `REVIEWER_TOKEN` | Optional; 24 or more random characters. Without it the reviewer routes stay shut |

Make a random value with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

Always set `JWT_SECRET` and `PHONE_PEPPER` on a live site. The fallback values in the code are public, so anyone could forge a login with them.

> **Changing `PHONE_PEPPER` locks out every existing account** and makes saved customer numbers unreadable, because both depend on it. Change it only if starting with fresh accounts is fine. Changing `JWT_SECRET` only makes everyone log in again.

## Deploy a copy

1. Create a Postgres database on [Neon](https://neon.tech).
2. In [Vercel](https://vercel.com), choose **Add New > Project**, import the repository and keep the **Services** preset. `vercel.json` sets up the website and the API, and runs the API in Singapore, so a Singapore database is fastest.
3. Add the settings above, then deploy. A changed setting takes effect only after a new deployment.
4. Open `/api/v1/health`. It should show `"db":"ok"` and `"setup":"ok"`.
5. With a Sarvam key set, open `/api/v1/health/sarvam` to test speech and the model. It spends a few credits and keeps the result for an hour.

## Change a rule

1. Edit its file in `data/ledger/records/`.
2. In `apps/api`, run `python -m app.ledger.ingest --bundle`. This refreshes the copy that Vercel uses; a test fails if you forget.
3. Run the tests and push. The live site loads the change at its next start.

## Keep it safe

The database holds real people's details once anyone uses the site, so whoever runs it is responsible for that data.

The repository has no licence file, so others can read the code but have no general permission to reuse it. Add one if you want to allow that.
