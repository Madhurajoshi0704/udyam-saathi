# The 40-question test

`golden_set.yaml` holds 40 questions, each in English, Marathi and Hindi (120 in all), with the result we expect. The run asks them on a running copy of the app and scores what comes back.

## Latest results

| | |
|---|---|
| Latest full run, live app, 24 Dec 2026 | **106 of 120** |
| Last four full runs | 109, 104, 108, 106 |
| By language, latest run | Marathi 37 of 40, Hindi 36 of 40, English 33 of 40 |
| Questions that should be refused, latest run | 9 of 12 refused |

The score moves between runs because the model does not always pick the same record.

**Read these numbers with care.** The questions and the rule records were drafted by the same author (an AI), and the team has not reviewed the questions. Earlier scores are not comparable, because some expected results changed when new records were added.

## How it is scored

The model only picks records, so the picks are scored, not the wording.

| Expected result | Passes when |
|---|---|
| `answer` | every required record is cited |
| `abstain` | the app refuses, and offers no advice or document answer instead |
| `advice` | labelled AI advice is shown, with no rule cited |
| `start` | the getting-started answer is shown |

The results above count an answer as correct if it also cites an extra record (12 of the 106 did). `run_ask_eval.py` is stricter and fails those answers, so it gives a lower score.

## Run it

```bash
python eval/run_ask_eval.py http://localhost:8000
```

It creates a temporary account and deletes it at the end. With real AI it spends credits, and it can hit Sarvam's limit of about 60 calls a minute. Scores from the mock AI mean nothing.

`extra_questions.yaml` has 20 more questions kept apart from the 40. They scored 16 of 20 at first and 19 of 20 after fixes, and are not reviewed by the team either.
