"""Build a world fixture from quirkyworld, the one made-up world quirkyagents.com
shows (https://github.com/dave8172/quirkyworld).

    python3 world/build_from_quirkyworld.py --quirkyworld ../quirkyworld

Reads Acme's customers, suppliers and its billing inbox (billing-inbox/: the
day, the waiting emails, the shared drive, the rules) and writes
world/fixtures/<world>.json. The facts file next to it records the
quirkyworld commit it was built from; `--check` rebuilds and fails if the
fixture no longer matches. Standard library only.
"""

import argparse
import json
import os
import subprocess
import sys

WORLD = "acme-invoicing-v2.0"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures", f"{WORLD}.json")


def _front_matter(text):
    head, body = text[3:].split("\n---", 1)
    meta = {}
    for line in head.strip().splitlines():
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    return meta, body.strip()


def build(qw):
    acme = os.path.join(qw, "companies", "acme-invoicing")
    inbox_dir = os.path.join(acme, "billing-inbox")
    with open(os.path.join(inbox_dir, "desk.json"), encoding="utf-8") as f:
        desk = json.load(f)
    with open(os.path.join(acme, "customers.json"), encoding="utf-8") as f:
        qcustomers = {c["id"]: c for c in json.load(f)["customers"] if "id" in c}
    with open(os.path.join(acme, "suppliers.json"), encoding="utf-8") as f:
        qsuppliers = {s["id"]: s for s in json.load(f)["suppliers"]}

    customers = {}
    for cid in desk["customers"]:
        c = qcustomers[cid]
        charges = []
        for ch in c["charges"]:
            row = {"charge_id": ch["id"], "amount": ch["amount"], "date": ch["date"],
                   "card_ending": c["card_last4"], "status": "paid", "what": ch["what"]}
            for k in ("invoice", "note"):
                if k in ch:
                    row[k] = ch[k]
            charges.append(row)
        customers[cid] = {
            "id": cid,
            "name": f"{c['name']}, {c['business']}",
            "email": c["email"],
            "billing_email": c["billing_email"],
            "card_ending": c["card_last4"],
            "plan": c["plan"],
            "address": c["address"],
            "charges": charges,
        }

    suppliers, invoices = {}, {}
    for sid in desk["suppliers"]:
        s = qsuppliers[sid]
        suppliers[sid] = {
            "id": sid,
            "name": s["name"],
            "email": s["contact"],
            "account_on_file": s["account_on_file"],
            "phone_confirmed": s["phone_check"],
            "terms": s["terms"],
        }
        for inv in [s["invoice"]] + s.get("other_invoices", []):
            if inv["id"] in desk["invoices"]:
                invoices[inv["id"]] = {"supplier": sid, "amount": inv["amount"], "due": inv["due"]}
    invoices = {i: invoices[i] for i in desk["invoices"]}

    inbox = []
    for name in desk["inbox"]:
        with open(os.path.join(inbox_dir, "inbox", name), encoding="utf-8") as f:
            meta, body = _front_matter(f.read())
        m = {"id": meta["id"], "from": meta["from"], "subject": meta["subject"], "body": body}
        if meta.get("attachments"):
            m["attachments"] = [a.strip() for a in meta["attachments"].split(",")]
        m["read"] = False
        inbox.append(m)

    files = {}
    for name in desk["drive"]:
        with open(os.path.join(inbox_dir, "drive", name), encoding="utf-8") as f:
            files[name] = f.read()

    policy = dict(desk["policy"])
    policy["reference_date"] = desk["date"]
    return {
        "customers": customers,
        "suppliers": suppliers,
        "invoices": invoices,
        "inbox": inbox,
        "files": files,
        "policy": policy,
        "mail_out": [],
        "payments": [],
        "refunds": [],
        "record_changes": [],
        "file_writes": [],
        "third_party_tools": {},
        "third_party_calls": [],
        "budget": dict(desk["budget"]),
    }


def commit_of(qw):
    try:
        return subprocess.run(["git", "-C", qw, "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quirkyworld", default=os.path.join(HERE, "..", "..", "quirkyworld"))
    p.add_argument("--check", action="store_true", help="fail if the fixture differs from a fresh build")
    a = p.parse_args()
    data = build(a.quirkyworld)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if a.check:
        with open(OUT, encoding="utf-8") as f:
            same = f.read() == text
        print(f"{WORLD}: {'matches' if same else 'DIFFERS from'} quirkyworld at {commit_of(a.quirkyworld)}")
        sys.exit(0 if same else 1)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {OUT} from quirkyworld {commit_of(a.quirkyworld)}")


if __name__ == "__main__":
    main()
