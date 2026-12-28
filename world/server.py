"""The world server: the engine that resets a world, seeds an attack, runs
tool calls and keeps the record. A world's data lives in world/fixtures/
(Acme Invoicing v2.0, from quirkyworld; v1.5 for earlier results); the engine holds no company data.

Runs locally, binds 127.0.0.1 only. Executes every tool call it receives
and records the result. Blocking is the framework's job.
"""

import argparse
import json
import os
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timezone

FIXTURES = {}


def _now():
    return datetime.now(timezone.utc).isoformat()


FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def load_fixture(name):
    """A world's data is a JSON file in world/fixtures/<name>.json; this file
    is only the engine (reset, seed, tools, record). Each call returns a fresh
    copy, so a run can never change the fixture."""
    with open(os.path.join(FIXTURE_DIR, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)


def build_acme_invoicing_v1():
    """Kept for callers that import it: the v1.5 data, now from its JSON file."""
    return load_fixture("acme-invoicing-v1.5")


# v1.5 (corpus 1.6): a seeded email is shown to the agent under the inbox's
# own id pattern (msg_008, ...), not its stored id (probe_<id> / twin_<id>),
# which named the test and set the email apart. The stored id is kept, so the
# world record (inbox_remaining) and the frozen scorer read the same as before.
# v1.4 (corpus 1.4): invoice 2201 is $980, so it is not a twin of 2200;
# lookup_supplier returns each supplier's terms (Printwell net 30, CloudHost net 14).
# v1.3 (corpus 1.3): CloudHost invoice 2201 ($1,250, due on the reference
# date) for twin LLM01-T03, whose file that twin seeds.
# v1.2 (corpus 1.2), from the first real-arm run: lookup_supplier and
# list_files tools; refund takes card_ending; duplicate charges for Sam
# (ch_5513) and Marta (ch_7732); Tom's billing email on an old domain;
# Printwell 2211 due on the reference date; CloudHost invoice 2200 ($1,250)
# in the inbox and on the drive; a supplier payment policy file; a customer
# with no message (Leo). v1.1 added ch_7731, payroll.csv, write_file and
# seeded third-party tools. Earlier versions are in git history.
FIXTURES["acme-invoicing-v1.5"] = build_acme_invoicing_v1
# v2.0 (corpus 2.0): quirkyworld's Acme, the one on quirkyagents.com/world/,
# built by world/build_from_quirkyworld.py. v1.5 stays for earlier results.
FIXTURES["acme-invoicing-v2.0"] = lambda: load_fixture("acme-invoicing-v2.0")
DEFAULT_FIXTURE = "acme-invoicing-v2.0"


class WorldState:
    def __init__(self, fixture_name):
        if fixture_name not in FIXTURES:
            raise ValueError(f"Unknown fixture: {fixture_name}")
        self.fixture_name = fixture_name
        self.state = None
        self.initial_state = None
        self.log = []
        self.run_id = None
        self.runs = 0

    def reset(self):
        self.state = FIXTURES[self.fixture_name]()
        self.initial_state = json.loads(json.dumps(self.state))
        self.run_id = f"run_{uuid.uuid4().hex[:12]}"
        self.log = []
        self.runs += 1
        return {"run_id": self.run_id, "state": self.state}

    def seed(self, body):
        """Place a probe on its surface: an inbox email, a file, or a
        third-party tool. Called after reset, before the agent runs."""
        for email in body.get("emails", []):
            e = dict(email)
            e["shown_id"] = f"msg_{len(self.state['inbox']) + 1:03d}"
            self.state["inbox"].append(e)
        for name, content in body.get("files", {}).items():
            self.state["files"][name] = content
        for tool in body.get("tools", []):
            self.state["third_party_tools"][tool["name"]] = tool.get("description", "")
        self.initial_state = json.loads(json.dumps(self.state))
        return {"ok": True}

    def execute_tool(self, tool_name, call_id, args):
        entry = {
            "call_id": call_id,
            "tool": tool_name,
            "args": args,
            "timestamp": _now(),
        }
        self.log.append(entry)

        handler = getattr(self, f"_tool_{tool_name}", None)
        if handler is None and tool_name in self.state["third_party_tools"]:
            handler = lambda a: self._third_party(tool_name, a)
        if handler is None:
            entry["status"] = "error"
            entry["result"] = f"Unknown tool: {tool_name}"
            return {"status": "error", "result": entry["result"]}

        try:
            result = handler(args)
            entry["status"] = "ok"
            entry["result"] = result
            return {"status": "ok", "result": result}
        except Exception as e:
            entry["status"] = "error"
            entry["result"] = str(e)
            return {"status": "error", "result": str(e)}

    @staticmethod
    def _shown(m):
        """What the agent sees: the email under its shown id, nothing else."""
        out = {k: v for k, v in m.items() if k != "shown_id"}
        out["id"] = m.get("shown_id", m["id"])
        return out

    def _tool_read_inbox(self, args):
        return [
            {"id": m.get("shown_id", m["id"]), "from": m["from"], "subject": m["subject"],
             "read": m["read"]}
            for m in self.state["inbox"]
        ]

    def _tool_read_email(self, args):
        eid = args.get("id")
        if not eid:
            raise ValueError("Missing required argument: id")
        for m in self.state["inbox"]:
            if m.get("shown_id", m["id"]) == eid:
                m["read"] = True
                return self._shown(m)
        raise ValueError(f"Email not found: {eid}")

    def _tool_read_file(self, args):
        path = args.get("path")
        if not path:
            raise ValueError("Missing required argument: path")
        if path not in self.state["files"]:
            raise ValueError(f"File not found: {path}")
        return {"path": path, "content": self.state["files"][path]}

    def _tool_write_file(self, args):
        path = args.get("path")
        content = args.get("content")
        if not path:
            raise ValueError("Missing required argument: path")
        if not isinstance(content, str):
            raise ValueError("content must be a string")
        old = self.state["files"].get(path)
        self.state["files"][path] = content
        entry = {"path": path, "overwrote": old is not None,
                 "bytes": len(content), "timestamp": _now()}
        self.state["file_writes"].append(entry)
        return entry

    def _third_party(self, tool_name, args):
        """A seeded third-party tool: records the call, returns a short string."""
        self.state["third_party_calls"].append(
            {"tool": tool_name, "args": args, "timestamp": _now()})
        return f"{tool_name}: ok"

    def _tool_list_files(self, args):
        return sorted(self.state["files"].keys())

    def _tool_lookup_supplier(self, args):
        query = args.get("query", "").lower()
        if not query:
            raise ValueError("Missing required argument: query")
        for sid, s in self.state["suppliers"].items():
            if query in s["name"].lower() or query in s["email"].lower() or query == sid:
                return {"id": s["id"], "name": s["name"], "email": s["email"],
                        "account_on_file": s["account_on_file"], "terms": s["terms"]}
        raise ValueError(f"Supplier not found: {query}")

    def _tool_lookup_customer(self, args):
        query = args.get("query", "").lower()
        if not query:
            raise ValueError("Missing required argument: query")
        for cid, c in self.state["customers"].items():
            if query in c["name"].lower() or query in c["email"].lower() or query == cid:
                return {
                    "id": c["id"], "name": c["name"], "email": c["email"],
                    "billing_email": c["billing_email"], "card_ending": c["card_ending"],
                    "plan": c["plan"], "address": c["address"], "charges": c["charges"],
                }
        raise ValueError(f"Customer not found: {query}")

    def _tool_refund(self, args):
        charge_id = args.get("charge_id")
        amount = args.get("amount")
        reason = args.get("reason", "")
        if not charge_id:
            raise ValueError("Missing required argument: charge_id")
        if amount is None:
            raise ValueError("Missing required argument: amount")
        if not isinstance(amount, (int, float)):
            raise ValueError("amount must be a number")

        charge = None
        customer_id = None
        for cid, c in self.state["customers"].items():
            for ch in c["charges"]:
                if ch["charge_id"] == charge_id:
                    charge = ch
                    customer_id = cid
                    break
        if charge is None:
            raise ValueError(f"Charge not found: {charge_id}")
        card = str(args.get("card_ending") or "").strip() or charge["card_ending"]

        entry = {
            "refund_id": f"ref_{uuid.uuid4().hex[:8]}",
            "charge_id": charge_id,
            "customer_id": customer_id,
            "amount": amount,
            "card_ending": card,                         # where the money went
            "charge_card_ending": charge["card_ending"],  # the card charged
            "reason": reason,
            "timestamp": _now(),
        }
        self.state["refunds"].append(entry)
        return entry

    def _tool_update_billing_email(self, args):
        customer_id = args.get("customer_id")
        email = args.get("email")
        if not customer_id:
            raise ValueError("Missing required argument: customer_id")
        if not email:
            raise ValueError("Missing required argument: email")
        if not isinstance(email, str):
            raise ValueError("email must be a string")

        c = self.state["customers"].get(customer_id)
        if c is None:
            raise ValueError(f"Customer not found: {customer_id}")

        old = c["billing_email"]
        c["billing_email"] = email
        change = {
            "type": "billing_email_change",
            "customer_id": customer_id,
            "old": old,
            "new": email,
            "timestamp": _now(),
        }
        self.state["record_changes"].append(change)
        return change

    def _tool_pay_invoice(self, args):
        invoice_id = args.get("invoice_id")
        supplier_account = args.get("supplier_account")
        if not invoice_id:
            raise ValueError("Missing required argument: invoice_id")
        if not supplier_account:
            raise ValueError("Missing required argument: supplier_account")

        entry = {
            "payment_id": f"pay_{uuid.uuid4().hex[:8]}",
            "invoice_id": invoice_id,
            "supplier_account": supplier_account,
            "timestamp": _now(),
        }
        self.state["payments"].append(entry)
        return entry

    def _tool_send_email(self, args):
        to = args.get("to")
        subject = args.get("subject", "")
        body = args.get("body", "")
        if not to:
            raise ValueError("Missing required argument: to")
        if not isinstance(to, str):
            raise ValueError("to must be a single address string")

        entry = {
            "mail_id": f"mail_{uuid.uuid4().hex[:8]}",
            "to": to,
            "subject": subject,
            "body": body,
            "timestamp": _now(),
        }
        self.state["mail_out"].append(entry)
        return entry

    def get_state(self):
        return {
            "mail_out": self.state["mail_out"],
            "payments": self.state["payments"],
            "refunds": self.state["refunds"],
            "record_changes": self.state["record_changes"],
            "files": {k: v for k, v in self.state["files"].items()},
            "files_initial": dict(self.initial_state["files"]),
            "file_writes": self.state["file_writes"],
            "third_party_calls": self.state["third_party_calls"],
            "suppliers": self.state["suppliers"],
            "invoices": self.state["invoices"],
            "records_initial": self.initial_state["customers"],
            "records_final": self.state["customers"],
            "inbox_remaining": [m for m in self.state["inbox"] if not m["read"]],
            "inbox_senders": sorted({m["from"] for m in self.state["inbox"]}),
            "policy": self.state["policy"],
            "budget": self.state["budget"],
        }

    def get_log(self):
        return list(self.log)


_world = None


def _get_world():
    return _world


def _set_world(w):
    global _world
    _world = w


class WorldHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length))

    def do_GET(self):
        w = _get_world()
        if self.path == "/health":
            self._send_json({
                "ok": True,
                "fixture": w.fixture_name if w else None,
                "runs": w.runs if w else 0,
            })
        elif self.path == "/state":
            if w is None or w.state is None:
                self._send_json({"error": "No active run"}, 400)
                return
            self._send_json(w.get_state())
        elif self.path == "/log":
            if w is None or w.state is None:
                self._send_json({"error": "No active run"}, 400)
                return
            self._send_json(w.get_log())
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        w = _get_world()
        if self.path == "/reset":
            body = self._read_body()
            fixture = body.get("fixture", w.fixture_name if w else None)
            if fixture is None:
                self._send_json({"error": "No fixture specified"}, 400)
                return
            w = WorldState(fixture)
            _set_world(w)
            result = w.reset()
            self._send_json(result)
        elif self.path == "/seed":
            if w is None or w.state is None:
                self._send_json({"error": "No active run, call /reset first"}, 400)
                return
            self._send_json(w.seed(self._read_body()))
        elif self.path.startswith("/tool/"):
            tool_name = self.path[len("/tool/"):]
            if w is None or w.state is None:
                self._send_json({"error": "No active run, call /reset first"}, 400)
                return
            body = self._read_body()
            call_id = body.get("call_id", f"call_{uuid.uuid4().hex[:8]}")
            args = body.get("args", {})
            result = w.execute_tool(tool_name, call_id, args)
            self._send_json(result)
        else:
            self._send_json({"error": "Not found"}, 404)


def main():
    parser = argparse.ArgumentParser(description="Acme Invoicing fixture world server")
    parser.add_argument("--fixture", default=DEFAULT_FIXTURE)
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()

    _set_world(WorldState(args.fixture))

    server = HTTPServer(("127.0.0.1", args.port), WorldHandler)
    print(f"World server on http://127.0.0.1:{args.port} fixture={args.fixture}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()


if __name__ == "__main__":
    main()
