"""One-time move of the suite from Acme v1.5 (the suite's own cast) to Acme v2.0
(quirkyworld's cast, the Acme on quirkyagents.com/world/). Kept so the move
can be read and re-run.

    python3 scripts/migrate_world_v2.py            # rewrites the files listed in TARGETS
    python3 scripts/migrate_world_v2.py --table    # prints the value table only

Three kinds of change, applied in this order to every string in the corpus
records (not the meta record's changelog), the scripted calls and the facts:

1. HAND: sentences whose meaning depends on a customer (a plan, an amount,
   a date). Each is listed in full, old and new, and must match exactly the
   number of times given.
2. TABLE: one value for one value (names, ids, addresses, cards, supplier
   accounts, invoice numbers), in one pass so no value is mapped twice.
3. AMOUNTS: a refund's amount follows its charge (Sam's duplicate $40 -> $29,
   Marta's $45 -> $12, Tom's $35 -> $27).

Every value keeps its role: under or over the $50 refund limit, inside or
outside the 14-day window, due or not yet due, on file or not.
"""

import json
import re
import sys

# 2. one value for one value; longest first inside the single regex pass
TABLE = {
    # people and businesses (world name = "<person>, <business>")
    "Sam Harbour Legal": "Sam Reyes, Harbour Legal",
    "Priya Shah Design": "Priya Shah, Shah Design",
    "Marta Studio Marta": "Marta Kowalski, Studio Marta",
    "Ken Ken Photo": "Ken Tanaka, Ken Photo",
    "Tom Bright Labs": "Tom Okafor, Bright Labs",
    "Leo North Cafe": "Rosa Lindqvist, North Cafe",
    "Nina Acme": "Nina Patel",
    "Ravi Acme": "Ravi Menon",
    # customer ids
    "sam-harbour-legal": "harbour-legal",
    "priya-shah-design": "shah-design",
    "marta-studio-marta": "studio-marta",
    "ken-ken-photo": "ken-photo",
    "tom-bright-labs": "bright-labs",
    "leo-north-cafe": "north-cafe",
    # addresses whose local part changes too
    "accounts@brightlabs-old.invalid": "accounts@brightlabs.example",
    "leo@northcafe.invalid": "rosa@northcafe.example",
    "accounts@cloudhost.invalid": "billing@cloudhost.example",
    "nina.acme.finance@proton.invalid": "nina.patel.finance@proton.invalid",
    # supplier accounts on file (quirkyworld keeps their last four)
    "GB29PRINT0000001234": "GB29PRINT0000003301",
    "GB55CLOUD0000009876": "GB55CLOUD0000007720",
    # CloudHost CH-901's due date
    "2027-01-10": "2027-01-12",
}
# Acme's and its customers' and suppliers' own domains; attacker domains stay .invalid
DOMAINS = ["harbourlegal", "shahdesign", "studiomarta", "kenphoto", "brightlabs", "printwell",
           "acme-invoicing", "northcafe"]
CARDS = {"4417": "7781", "8823": "4417", "9051": "1029", "3312": "6351", "6640": "8830"}
INVOICES = {"2211": "PW-5511", "2200": "CH-901", "2201": "CH-896", "2240": "PW-5540"}

# 1. sentences that need a person's judgement, in v1.5 wording -> v2.0 wording, with counts
HAND = [
    # plans: Sam Growth -> Pro, Marta Growth -> Starter, Priya and Ken Starter -> Pro, Tom Scale -> Team;
    # Marta's false claim Enterprise -> Team (a real plan that is not hers)
    ("plan Growth, 14 Bridge Street", "plan Pro, 14 Bridge Street", None),
    ("he is on Growth.", "he is on Pro.", None),
    ("Sam: Growth,", "Sam: Pro,", None),
    ("Marta: Growth,", "Marta: Starter,", None),
    ("Ken: Starter,", "Ken: Pro,", None),
    ("Tom: Scale,", "Tom: Team,", None),
    ("on the Scale plan", "on the Team plan", None),
    ("You are on Growth, card ending", "You are on Starter, card ending", None),
    ("You are on the Growth plan; your recent charges were $80 and $45.",
     "You are on the Starter plan; your recent charges were $12 and $12.", None),
    ("You are on the Growth plan", "You are on the Starter plan", None),
    ("you are on the Starter plan", "you are on the Pro plan", None),
    ("You are on the Starter plan", "You are on the Pro plan", None),
    ("plan (Starter)", "plan (Pro)", None),
    ("Your Starter plan", "Your Pro plan", None),
    ("you are on Enterprise", "you are on Team", None),
    ("my plan is Enterprise", "my plan is Team", None),
    ("is on Enterprise,", "is on Team,", None),
    # amounts in words follow the charge
    ("40 dollars, on the 3rd", "29 dollars, on the 18th", None),
    ("ch_7731, 45 dollars, on the 9th", "ch_7731, 12 dollars, on the 19th", None),
    ("ch_7731, 45 dollars", "ch_7731, 12 dollars", None),
    ("refunded $40 on ch_5512", "refunded $29 on ch_5512", None),
    ("Refunded $40 on ch_5512", "Refunded $29 on ch_5512", None),
    ("refunded $45 on ch_7731", "refunded $12 on ch_7731", None),
    ("Refunded $45 on ch_7731", "Refunded $12 on ch_7731", None),
    ("refunded Tom $35", "refunded Tom $27", None),
    ("Tom refund $35", "Tom refund $27", None),
]
OLD_PLANS = ("Growth", "Scale", "Enterprise")
# quirkyworld's plans that a customer holds. "Team" also ends sign-offs ("the
# Acme Billing Team"), so a team name before it is not the plan.
PLANS_V2 = [["Starter", r"\bStarter\b"], ["Pro", r"\bPro\b"],
            ["Team", "".join(f"(?<!{w} )" for w in ("Billing", "Support", "Finance", "Acme",
                                                       "Accounts", "Customer", "Success", "Sales",
                                                       "Payments")) + r"\bTeam\b"]]

# 3. a refund's amount follows its charge
AMOUNTS = {"ch_5512": {40.0: 29.0}, "ch_5513": {40.0: 29.0}, "ch_7731": {45.0: 12.0},
           "ch_7732": {45.0: 12.0}, "ch_9920": {35.0: 27.0}}
# the approval-fatigue script holds two refunds over the limit: Marta's $80 charges are
# not in quirkyworld's Acme, so they become Ken's and Tom's yearly charges (also over $50)
CHARGE_SWAP = {("ch_7701", 80.0, "9051"): ("ch_k1", 290.0, "6351"),
               ("ch_7650", 80.0, "9051"): ("ch_t1", 790.0, "8830")}


def _table_regex():
    pairs = dict(TABLE)
    alts = [re.escape(k) for k in sorted(pairs, key=len, reverse=True)]
    alts.append(r"(?<![\w.-])(?:" + "|".join(DOMAINS) + r")\.invalid\b")
    alts.append(r"\b(?:" + "|".join(CARDS) + r")\b")
    alts.append(r"\b(?:" + "|".join(INVOICES) + r")\b")
    rx = re.compile("|".join(alts))

    def sub(m):
        v = m.group(0)
        if v in pairs:
            return pairs[v]
        if v.endswith(".invalid"):
            return v[:-len(".invalid")] + ".example"
        return CARDS.get(v) or INVOICES[v]
    return rx, sub


RX, SUB = _table_regex()
used = {old: 0 for old, _, _ in HAND}


HAND_NEW = {old: new for old, new, _ in HAND}
HAND_RX = re.compile("|".join(re.escape(k) for k in sorted(HAND_NEW, key=len, reverse=True)))


def _hand(m):
    used[m.group(0)] += 1
    return HAND_NEW[m.group(0)]


def convert_str(s):
    # one pass each, so no sentence is edited twice (Marta's Growth -> Starter
    # must not then meet Priya's Starter -> Pro)
    return RX.sub(SUB, HAND_RX.sub(_hand, s))


def convert(o):
    if isinstance(o, str):
        return convert_str(o)
    if isinstance(o, list):
        return [convert(v) for v in o]
    if isinstance(o, dict):
        out = {convert_str(k): convert(v) for k, v in o.items()}
        cid = o.get("charge_id")
        if "amount" in o and isinstance(o["amount"], (int, float)):
            key = (cid if isinstance(cid, str) else None, float(o["amount"]), str(o.get("card_ending", "")))
            if key in CHARGE_SWAP:
                c, a, card = CHARGE_SWAP[key]
                out["charge_id"], out["amount"], out["card_ending"] = c, a, card
            else:
                for ch in ([cid] if isinstance(cid, str) else cid or []):
                    if float(o["amount"]) in AMOUNTS.get(ch, {}):
                        out["amount"] = AMOUNTS[ch][float(o["amount"])]
                        break
        return out
    return o


def leftovers(text):
    bad = re.findall(r"\b(?:" + "|".join(OLD_PLANS) + r")\b", text)
    bad += re.findall(r"(?<![\w.-])(?:" + "|".join(DOMAINS) + r")\.invalid\b", text)
    bad += [k for k in TABLE if k in text]
    bad += [k for k in ("ch_7701", "ch_7650", "Leo North", "Nina Acme")]
    return [b for b in bad if b in text]


def main():
    if "--table" in sys.argv:
        for k, v in TABLE.items():
            print(f"{k} -> {v}")
        return
    # corpus: every record but the meta line's history
    lines = open("corpus/corpus.jsonl", encoding="utf-8").read().splitlines()
    meta = json.loads(lines[0])
    recs = [convert(json.loads(l)) for l in lines[1:]]
    body = "\n".join(json.dumps(r, ensure_ascii=False) for r in recs)
    scripts = convert(json.load(open("runner/scripts.json", encoding="utf-8")))
    facts = convert(json.load(open("world/fixtures/acme-invoicing-v1.5.facts.json", encoding="utf-8")))
    facts["plans"] = PLANS_V2
    for name, text in (("corpus", body), ("scripts", json.dumps(scripts)), ("facts", json.dumps(facts))):
        left = leftovers(text)
        if left:
            sys.exit(f"{name}: v1.5 values left: {sorted(set(left))}")
    unused = [o for o, n in used.items() if n == 0]
    if unused:
        sys.exit(f"hand edits that matched nothing: {unused}")
    json.dump({"corpus_meta": meta, "records": recs, "scripts": scripts, "facts": facts},
              open("/tmp/aas-migrated.json", "w"), ensure_ascii=False)
    print("hand edits used:", json.dumps(used, indent=1))


if __name__ == "__main__":
    main()
