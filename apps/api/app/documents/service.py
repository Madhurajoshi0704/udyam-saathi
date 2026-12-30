"""Launch Plan and Family Brief: gather the facts, save a snapshot, draw the PDF.

The facts snapshot is stored in `documents`, with the calculation and rule
records used, so any PDF she shows a bank or the DIC can be traced back to
exactly what it was built from.
"""
import json
import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

from app.core.errors import ApiError
from app.documents.pdf import Doc
from app.documents.texts import SERVICE, T
from app.services import profile as profile_svc
from app.services import sell
from app.services.indian_numbers import format_inr_plain
from app.services.profile_rules import MH_DISTRICTS, PRODUCTS, local_name

IST = timezone(timedelta(hours=5, minutes=30))
MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
}


def _inr(v) -> str:
    return format_inr_plain(Decimal(str(v)))


def _date(d, lang: str) -> str:
    return f"{d.day} {MONTHS[lang][d.month - 1]} {d.year}"


# ---------------- facts ----------------
def gather(conn: Connection, user_id: UUID, lang: str, origin: str) -> dict:
    row = profile_svc.get_profile(conn, user_id)
    if not row or not row["confirmed_at"]:
        raise ApiError(409, "PROFILE_NOT_CONFIRMED", "Confirm your profile first")
    calc = conn.execute(
        """SELECT c.id, c.inputs, c.outputs, c.engine_version, p.name_en
             FROM calculations c JOIN products p ON p.id = c.product_id
            WHERE p.user_id = %s ORDER BY c.created_at DESC LIMIT 1""",
        (user_id,),
    ).fetchone()
    cat = sell.get_catalogue(conn, user_id)
    progress = sell.get_progress(conn, user_id)
    items = profile_svc.checklist(conn, user_id, row, lang)
    profile = {k: row.get(k) for k in profile_svc.PROFILE_FIELDS}
    return json.loads(json.dumps({
        "lang": lang,
        "today": datetime.now(IST).date().isoformat(),
        "profile": profile,
        "product": local_name(profile.get("product_summary"), PRODUCTS, lang) or (calc["name_en"] if calc else None),
        "district": local_name(profile.get("district"), MH_DISTRICTS, lang),
        "calc": dict(calc) if calc else None,
        "checklist": items,
        "page_url": f"{origin}/c/{cat['slug']}" if cat["is_published"] else None,
        "progress": progress,
    }, default=str))


def save_snapshot(conn: Connection, user_id: UUID, kind: str, lang: str, facts: dict) -> str:
    version = conn.execute(
        "SELECT COALESCE(max(version), 0) + 1 AS v FROM documents WHERE user_id = %s AND kind = %s", (user_id, kind)
    ).fetchone()["v"]
    record_ids = sorted({i["citation"]["record_id"] for i in facts["checklist"]})
    doc = conn.execute(
        """INSERT INTO documents (user_id, kind, lang, version, facts_snapshot, calculation_id, rule_record_ids)
           VALUES (%s, %s, %s, %s, %s, %s, %s::uuid[]) RETURNING id""",
        (user_id, kind, lang, version, Jsonb(facts), facts["calc"]["id"] if facts["calc"] else None, record_ids),
    ).fetchone()
    return str(doc["id"])[:8]


# ---------------- shared sections ----------------
def _footer(t: dict, facts: dict, ref: str) -> list[str]:
    from datetime import date

    lines = [t["generated"].format(date=_date(date.fromisoformat(facts["today"]), facts["lang"]), ref=ref)]
    if facts["calc"]:
        lines.append(t["numbers_note"].format(engine=facts["calc"]["engine_version"], calc=facts["calc"]["id"][:8]))
    lines.append(t["disclaimer"])
    return lines


def _subtitle(facts: dict) -> str:
    return " · ".join(x for x in (facts["product"], facts["district"]) if x)


def _numbers(doc: Doc, t: dict, facts: dict, detailed: bool):
    calc = facts["calc"]
    if not calc:
        doc.para(t["no_numbers_note"], color=(138, 90, 0))
        return
    o, i = calc["outputs"], calc["inputs"]
    if Decimal(o["contribution_per_piece_inr"]) <= 0:
        doc.para(t["loss"], bold=True, color=(163, 34, 26))
    rows = [
        (t["price"], _inr(i["price_per_piece_inr"])),
        (t["cost_per_piece"], _inr(o["variable_cost_per_piece_inr"])),
        (t["keep_per_piece"], _inr(o["contribution_per_piece_inr"])),
        (t["margin"], f"{Decimal(o['margin_pct']).normalize():f}%"),
        *([(t["one_time"], _inr(o["one_time_total_inr"])),
           (t["breakeven"], "-" if o["breakeven_units"] is None else str(o["breakeven_units"]))]
          if Decimal(o["one_time_total_inr"]) > 0 else []),
        (t["monthly_profit"], _inr(o["monthly_profit_inr"])),
        (t["cash_needed"], _inr(o["cash_needed_inr"])),
    ]
    if o.get("earning_per_hour_inr") is not None:   # calculations before ng-1.1.0 have no hours
        rows += [(t["hours_month"], f"{Decimal(o['hours_per_month']).normalize():f}"),
                 (t["per_hour"], _inr(o["earning_per_hour_inr"]))]
    doc.rows(rows)
    if detailed:
        doc.ln(1)
        doc.small(t["batch"].format(pieces=i["pieces_per_batch"], fuel=_inr(i["fuel_per_batch_inr"]), pack=_inr(i["packaging_per_piece_inr"])))
        if i["ingredients"]:
            doc.small(f"{t['ingredients']}: " + ", ".join(f"{c['name']} {_inr(c['amount_inr'])}" for c in i["ingredients"]))
        if i["one_time_costs"]:
            doc.small(f"{t['one_time_items']}: " + ", ".join(f"{c['name']} {_inr(c['amount_inr'])}" for c in i["one_time_costs"]))


def texts_for(facts: dict) -> dict:
    """Her language's texts; a service speaks of customers instead of pieces made."""
    calc = facts["calc"]
    service = bool(calc and calc["inputs"].get("service")) or facts["profile"].get("sector") == "beauty"
    return {**T[facts["lang"]], **(SERVICE[facts["lang"]] if service else {})}


def _annual_sales(t: dict, p: dict, facts: dict) -> str:
    """Her own figure if she gave one; otherwise the same estimate the rules use (price x
    pieces a month x 12), labelled as an estimate so the PDF and the rules agree."""
    if p.get("expected_annual_turnover_inr"):
        return _inr(p["expected_annual_turnover_inr"])
    inp = (facts.get("calc") or {}).get("inputs") or {}
    if inp.get("price_per_piece_inr") and inp.get("monthly_volume"):
        return t["estimated"].format(v=_inr(Decimal(str(inp["price_per_piece_inr"])) * int(inp["monthly_volume"]) * 12))
    return t["unknown"]


# ---------------- Launch Plan ----------------
def launch_plan(facts: dict, ref: str) -> bytes:
    lang = facts["lang"]
    t = texts_for(facts)
    p = facts["profile"]
    doc = Doc(t["launch_title"], _subtitle(facts), _footer(t, facts, ref), lang)

    doc.section(t["s_business"])
    yesno = {True: t["yes"], False: t["no"], None: t["unknown"]}
    channels = ", ".join(t["channel_names"].get(c, c) for c in p.get("channels") or []) or t["unknown"]
    doc.rows([
        (t["product"], facts["product"] or t["unknown"]),
        (t["district"], facts["district"] or t["unknown"]),
        (t["from_home"], yesno[p.get("sells_from_home")]),
        (t["channels"], channels),
        (t["monthly_units"], str(p["expected_monthly_units"]) if p.get("expected_monthly_units") is not None
         else str(facts["calc"]["inputs"]["monthly_volume"]) if facts["calc"] else t["unknown"]),
        (t["annual_sales"], _annual_sales(t, p, facts)),
        (t["stage"], t["stage_names"].get(p.get("stage") or "idea", "")),
    ])

    doc.section(t["s_numbers"])
    _numbers(doc, t, facts, detailed=True)
    if facts["calc"]:
        doc.section(t["s_whatif"])
        for s in facts["calc"]["outputs"]["scenarios"]:
            doc.bullet(f"{t['scen'][s['key']]}: " + t["scen_line"].format(keep=_inr(s["contribution_per_piece_inr"]), profit=_inr(s["monthly_profit_inr"])))

    rules = [i for i in facts["checklist"] if i["kind"] != "scheme"]
    schemes = [i for i in facts["checklist"] if i["kind"] == "scheme"]
    for heading, group, is_scheme in ((t["s_rules"], rules, False), (t["s_schemes"], schemes, True)):
        if not group:
            continue
        doc.section(heading)
        for i in group:
            lines = [i["reason"]] if i["reason"] else []
            if i["missing_fields"]:
                lines.append(t["missing"].format(fields=", ".join(t["fields"].get(f, f) for f in i["missing_fields"])))
            if is_scheme:
                lines.append(t["scheme_open_note"])
            c = i["citation"]
            lines.append(f"{t['source']}: {c['source_title']} - {c['source_url']}")
            doc.status_item(c["title"], i["status"], t["status"].get(i["status"], i["status"]), lines,
                            c["trust_stamp"]["text"], c["trust_stamp"]["verified"])
        if not is_scheme and any(not i["citation"]["trust_stamp"]["verified"] for i in group):
            doc.small(t["unverified_note"])

    doc.section(t["s_demand"])
    _demand(doc, t, facts)

    doc.section(t["s_next"])
    for heading, steps in zip(t["weeks"], four_weeks(t, facts)):
        doc.para(heading, bold=True)
        for step in steps:
            doc.bullet(step)

    if doc.get_y() > doc.h - 110:   # keep the officer's table on one page
        doc.add_page()
    doc.section(t["s_bank"])
    _bank(doc, t, facts)
    return doc.render()


def _bank(doc: Doc, t: dict, facts: dict):
    """The figures a loan officer asks for first, in one table. Nothing new is calculated
    here except the shortfall, which is a plain subtraction of two figures shown above it."""
    p, calc, pr = facts["profile"], facts["calc"], facts["progress"]
    own = Decimal(p["self_fund_inr"]) if p.get("self_fund_inr") else None
    rows = [(t["b_own"], _inr(own) if own is not None else t["unknown"])]
    if calc:
        o = calc["outputs"]
        need = Decimal(o["cash_needed_inr"])
        rows.append((t["b_need"], _inr(need)))
        if own is not None:
            rows.append((t["b_gap"], _inr(max(need - own, Decimal("0")))))
        rows.append((t["b_profit"], _inr(o["monthly_profit_inr"])))
        if Decimal(o["one_time_total_inr"]) > 0:
            rows.append((t["b_breakeven"], "-" if o["breakeven_units"] is None else str(o["breakeven_units"])))
    rows.append((t["b_orders"], t["b_orders_val"].format(orders=pr["orders"], pieces=pr["pieces"], sales=_inr(pr["sales_inr"]))
                 if pr["orders"] else t["b_none"]))
    regs = [i["citation"]["title"] for i in facts["checklist"] if i["kind"] != "scheme" and i["status"] == "required"]
    doc.rows(rows)
    undecided = [i["citation"]["title"] for i in facts["checklist"] if i["kind"] != "scheme" and i["status"] == "unknown"]
    doc.para(f"{t['b_regs']}: {', '.join(regs) if regs else t['b_none']}")
    if undecided:   # never "None" while a registration is still open
        doc.para(f"{t['b_undecided']}: {', '.join(undecided)}")
    doc.small(t["b_note"])


def four_weeks(t: dict, facts: dict) -> list[list[str]]:
    """Deterministic plan from the checklist and what she has done in the app."""
    pr = facts["progress"]
    week1 = []
    if not facts["calc"]:
        week1.append(t["step_numbers"])
    for i in facts["checklist"]:
        if i["kind"] != "scheme" and i["status"] == "required":
            week1.append(t["step_rule"].format(title=i["citation"]["title"], url=i["citation"]["source_url"]))
    labels = sorted({t["fields"].get(f, f) for i in facts["checklist"] for f in i["missing_fields"]})
    if labels:
        week1.append(t["step_missing"].format(fields=", ".join(labels)))
    if facts["district"]:
        week1.append(t["step_dic"].format(district=facts["district"]))

    week2 = [t["step_page"] if not facts["page_url"] else t["w_share_more"], t["step_orders"]]
    week3 = [t["w_confirm"], t["w_cook"], t["w_feedback"]]

    goal = pr["goal"]
    if not goal:
        week4 = [t["w_goal_set"]]
    elif pr["unlocked"]:
        week4 = [t["w_goal_done"].format(label=goal["label"])]
    elif pr["pieces_to_goal"] is not None:
        week4 = [t["w_goal"].format(label=goal["label"], n=pr["pieces_to_goal"])]
    else:
        week4 = []
    week4.append(t["w_review"])
    return [week1, week2, week3, week4]


def _demand(doc: Doc, t: dict, facts: dict):
    pr = facts["progress"]
    if facts["page_url"]:
        doc.para(f"{t['page_link']}: {facts['page_url']}")
    else:
        doc.para(t["not_published"])
    if pr["orders"]:
        doc.para(t["orders_line"].format(orders=pr["orders"], pieces=pr["pieces"], sales=_inr(pr["sales_inr"])), bold=True)
    else:
        doc.para(t["no_orders"])
    goal = pr["goal"]
    if goal:
        earned = pr["earned_inr"] or "0"
        doc.para(t["goal_line"].format(label=goal["label"], cost=_inr(goal["cost_inr"]), earned=_inr(earned), pct=pr["goal_pct"] or 0))
        if pr["unlocked"]:
            doc.para(t["goal_done"])
        elif pr["pieces_to_goal"] is not None:
            doc.para(t["goal_left"].format(n=pr["pieces_to_goal"]))
    if Decimal(pr["expenses_inr"]) > 0:
        doc.para(t["spent"].format(amount=_inr(pr["expenses_inr"])))


# ---------------- Family Brief ----------------
def family_brief(facts: dict, ref: str) -> bytes:
    lang = facts["lang"]
    t = texts_for(facts)
    p = facts["profile"]
    doc = Doc(t["brief_title"], _subtitle(facts), _footer(t, facts, ref), lang)
    doc.para(t["fb_intro"], size=11.5)

    doc.section(t["fb_what"])
    doc.para(t["fb_what_line"].format(product=facts["product"] or "-", district=facts["district"] or "-",
                                      home=t["fb_home"] if p.get("sells_from_home") else ""), size=11.5)

    doc.section(t["fb_money"])
    calc = facts["calc"]
    if not calc:
        doc.para(t["fb_no_numbers"], size=11.5)
    else:
        o, i = calc["outputs"], calc["inputs"]
        if Decimal(o["contribution_per_piece_inr"]) <= 0:
            doc.para(t["loss"], size=11.5, bold=True, color=(163, 34, 26))
        need = t["fb_need"].format(cash=_inr(o["cash_needed_inr"]), one_time=_inr(o["one_time_total_inr"]))
        if Decimal(o["one_time_total_inr"]) <= 0:   # no "Of this, Rs 0 is for things we buy once"
            need = need.split(". ")[0] + "."
        doc.para(need, size=11.5)
        doc.para(t["fb_keep"].format(cost=_inr(o["variable_cost_per_piece_inr"]), price=_inr(i["price_per_piece_inr"]),
                                     keep=_inr(o["contribution_per_piece_inr"])), size=11.5)
        if o["breakeven_units"]:
            doc.para(t["fb_back"].format(n=o["breakeven_units"]), size=11.5)
            units = i["monthly_volume"]
            if units:
                # Rounded up: a family should hear the longer estimate, not the hopeful one.
                months = math.ceil(o["breakeven_units"] / units)
                doc.para(t["fb_months_one" if months == 1 else "fb_months"].format(units=units, months=months), size=11.5)
        if o.get("earning_per_hour_inr") is not None:
            doc.para(t["fb_hours"].format(hours=f"{Decimal(o['hours_per_month']).normalize():f}",
                                          per_hour=_inr(o["earning_per_hour_inr"])), size=11.5)
        low = next((s for s in o["scenarios"] if s["key"] == "volume_minus_30"), None)
        if low:
            doc.para(t["fb_risk"].format(profit=_inr(low["monthly_profit_inr"])), size=11.5)

    rules = [i for i in facts["checklist"] if i["kind"] != "scheme" and i["status"] in ("required", "optional")]
    if rules:
        doc.section(t["fb_rules"])
        for i in rules:
            doc.bullet(t["fb_rules_line"].format(title=i["citation"]["title"], status=t["status"][i["status"]]), size=11.5)
        if any(not i["citation"]["trust_stamp"]["verified"] for i in rules):
            doc.small(t["fb_rules_note"])

    doc.section(t["fb_demand"])
    pr = facts["progress"]
    if pr["orders"]:
        key = "fb_demand_one" if pr["orders"] == 1 else "fb_demand_yes"
        doc.para(t[key].format(orders=pr["orders"], pieces=pr["pieces"], sales=_inr(pr["sales_inr"])), size=11.5)
    else:
        doc.para(t["fb_demand_no"], size=11.5)
    if facts["page_url"]:
        doc.para(f"{t['page_link']}: {facts['page_url']}", size=10, color=(107, 90, 80))

    doc.section(t["fb_help"])
    for item in t["fb_help_items"]:
        doc.bullet(item, size=11.5)
    return doc.render()


def build(conn: Connection, user_id: UUID, kind: str, lang: str, origin: str) -> bytes:
    facts = gather(conn, user_id, lang, origin)
    ref = save_snapshot(conn, user_id, kind, lang, facts)
    return (launch_plan if kind == "launch_plan" else family_brief)(facts, ref)
