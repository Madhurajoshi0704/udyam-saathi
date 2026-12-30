# UdyamSaathi web app

React + TypeScript (Vite). Run the API first (see the root README), then:

```bash
npm install
npm run dev      # http://localhost:5173 (forwards /api to localhost:8000)
```

- `src/lib/api.ts`: typed calls to the backend
- `src/lib/i18n.ts`: all UI text in Marathi, Hindi, English (human-written; needs native review)
- `src/lib/session.tsx`: language, login token, 5-minute auto-lock
- `src/components/VoiceInput.tsx`: hold-to-talk (25 s cap) + typing fallback + transcript confirmation
- `src/components/SpeakButton.tsx`: read-aloud (Sarvam voice, or the phone's own voice)
- `src/screens/*`: one file per screen
