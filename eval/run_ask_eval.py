"""Run the golden set against a running API and score the Ask box.

    python eval/run_ask_eval.py https://udyam-saathi-nine.vercel.app [--only-loaded]

It registers a throwaway account (deleted at the end), asks every question in all three
languages, and scores what the model picked, not the wording (code writes the wording):
  answer items:  every required record is cited, and nothing outside required is cited
  abstain items: the app refused, and gave no advice or document answer instead
  advice items:  labelled advice came back, with no rule cited
  start items:   the getting-started answer came back, with FSSAI only for food
Refused answer items are counted separately, so refusing everything cannot look perfect.
--only-loaded skips answer items whose records the server does not have yet.
Costs real model calls: about 2,500 tokens a question with the full ledger.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

import httpx
import yaml

base = sys.argv[1].rstrip("/") + "/api/v1"
only_loaded = "--only-loaded" in sys.argv
gold = yaml.safe_load((Path(__file__).parent / "golden_set.yaml").read_text(encoding="utf-8"))
c = httpx.Client(timeout=120)
phone = "9" + "".join(random.choices("0123456789", k=9))
h = {"Authorization": "Bearer " + c.post(f"{base}/auth/register", json={"phone": phone, "pin": "4321", "lang": "en", "consent": True}).json()["token"]}
loaded = None
if only_loaded:
    root = Path(__file__).parents[1] / "data" / "ledger" / "records"
    recs = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in root.glob("*.yaml")]
    loaded = {r["record_key"] for r in recs if r["status"] in ("approved", "in_review")}  # drafts are not served

score: Counter = Counter()
fails = []
try:
    for q in gold["questions"]:
        need = set(q.get("required_record_keys") or [])
        if loaded is not None and q["expected"] == "answer" and not need <= loaded:
            continue
        for lang in ("en", "mr", "hi"):
            a = c.post(f"{base}/ask", json={"question": q[f"question_{lang}"], "lang": lang}, headers=h).json()
            got = {x["record_key"] for x in a.get("citations", [])}
            if q["expected"] == "abstain":
                ok = not a["answered"] and not a.get("advice") and not a.get("from_document")
            elif q["expected"] == "advice":
                ok = bool(a.get("advice")) and not got
            elif q["expected"] == "start":
                food = any(k.startswith("fssai.") for k in got)
                ok = a.get("kind") == "start" and food == (q["expected_sector"] == "home_food")
            else:
                ok = a["answered"] and need <= got and got <= need
                if not a["answered"]:
                    score["answer_refused"] += 1
            score[f"{q['split']}_{'pass' if ok else 'fail'}"] += 1
            score["pass" if ok else "fail"] += 1
            if not ok:
                fails.append({"id": q["id"], "lang": lang, "want": sorted(need) or q["expected"], "got": sorted(got) or a.get("abstain_reason")})
finally:
    c.request("DELETE", f"{base}/me", json={"pin": "4321"}, headers=h)

print(json.dumps(dict(sorted(score.items())), indent=1))
for f in fails:
    print(json.dumps(f, ensure_ascii=False))
