"""10 simultaneous users against an isolated, single-worker Resolve Pay API.

Run with --offline for local policy retrieval without external model calls.
Default mode uses the configured Gemini model and the same 40 policy questions.
"""
import argparse
import asyncio
import csv
import json
import logging
import math
import os
import secrets
import socket
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import mean

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
USERS = 10


def seed():
    from src.models.customer import Customer
    from src.models.transaction import Account, AccountStatus, AccountType, Transaction, TransactionStatus
    from src.services.db import SessionLocal

    now = datetime.now(UTC)
    with SessionLocal() as db:
        for u in range(USERS):
            db.add(Customer(customer_id=f"load{u}", phone_number=f"090000000{u}",
                            full_name=f"Test {u}", kyc_status="verified", created_at=now))
        db.flush()
        for u in range(USERS):
            db.add(Account(account_id=f"acc{u}", customer_id=f"load{u}", type=AccountType.PERSONAL,
                           balance=1000000, status=AccountStatus.ACTIVE))
            for i in range(20):
                db.add(Transaction(tx_id=f"tx{u}-{i}", owner_id=f"load{u}", amount=10000+i,
                                   status=TransactionStatus.SUCCESS, money_deducted=True,
                                   created_at=now-timedelta(minutes=i)))
        db.commit()


async def benchmark(url, folder, offline):
    from src.services.auth_service import AuthService
    from src.services.rag_service import _is_policy_question

    questions = json.loads((ROOT / "data/corpus/rag_eval_40.json").read_text(encoding="utf8"))
    assert len(questions) == 40
    results = []
    origin = time.perf_counter()
    clients = [httpx.AsyncClient(base_url=url, trust_env=False, timeout=180,
                                headers={"Authorization": "Bearer " + AuthService.issue_session(f"load{u}")})
               for u in range(USERS)]

    async def request(kind, batch, u, gate):
        case = questions[batch * USERS + u] if kind == "policy" else None
        status, error, source = 0, "", "database"
        await gate.wait()
        start = time.perf_counter()
        try:
            if case:
                source = "unknown"
                resp = await clients[u].post("/assistant/policy-question", json={"query": case["question"]},
                                             headers={"Connection": "close"})
            else:
                resp = await clients[u].get(f"/accounts/acc{u}/recent-transactions")
            elapsed = time.perf_counter() - start
            status = resp.status_code
            resp.raise_for_status()
            data = resp.json()
            if case:
                answer = data["answer"].strip()
                if not answer:
                    error = "empty_answer"
                elif not _is_policy_question(case["question"]):
                    source = "guardrail"
                elif offline or "\n\nCăn cứ tham chiếu:" in answer or answer.startswith("Xin chào! Mình là Trợ lý AI"):
                    source = "fallback"
                else:
                    source = "gemini"
            elif [t["tx_id"] for t in data["transactions"]] != [f"tx{u}-{i}" for i in range(10)]:
                error = "unexpected_history"
        except Exception as exc:
            elapsed = time.perf_counter() - start
            error = type(exc).__name__
        return [kind, batch+1, u+1, case["id"] if case else "", round(start-origin, 6),
                round(elapsed, 6), status, source, error]

    try:
        with (folder / "requests.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["endpoint","batch","user","case","start_s","seconds","http","source","error"])
            for kind, batches, limit in [("transactions", 10, 1), ("policy", 4, 10)]:
                rows = []
                for batch in range(batches):
                    gate = asyncio.Barrier(USERS)
                    wave = await asyncio.gather(*(request(kind, batch, u, gate) for u in range(USERS)))
                    rows.extend(wave)
                    writer.writerows(wave)
                    f.flush()
                    print(kind, batch+1, Counter(x[7] for x in wave), flush=True)
                times = sorted(x[5] for x in rows if not x[8])
                p95 = times[math.ceil(.95*len(times))-1] if times else None
                sources = dict(Counter(x[7] for x in rows))
                valid = len(times) == len(rows) and (kind != "policy" or sources.get("gemini") == 35)
                summary = dict(endpoint=kind, users=USERS, requests=len(rows), errors=len(rows)-len(times),
                               mean_s=mean(times) if times else None, p95_s=p95, sources=sources,
                               target_s=limit, passed=(p95 < limit if valid else None))
                results.append(summary)
                print(summary, flush=True)
                (folder / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    finally:
        await asyncio.gather(*(c.aclose() for c in clients))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        db = Path(tmp) / "load.db"
        os.environ.update(DATABASE_URL="sqlite:///" + db.as_posix(), DATABASE_SEED_ON_STARTUP="false",
                          APP_ENV="test", TESTING="true", AUTH_SECRET_KEY=secrets.token_hex(32),
                          OPENAI_API_KEY="", MISTRAL_API_KEY="")
        if args.offline:
            os.environ["GEMINI_API_KEY"] = ""
        from src.config import get_settings

        if not args.offline:
            if not get_settings().gemini_api_key:
                sys.exit("Missing GEMINI_API_KEY")
            try:
                socket.getaddrinfo("generativelanguage.googleapis.com", 443)
            except socket.gaierror:
                sys.exit("Gemini DNS unavailable. Use --offline for fallback measurements.")
        from src.main import app
        from src.services.db import engine

        if Path(engine.url.database).resolve() != db.resolve():
            raise RuntimeError("Expected temporary database")
        mode = "offline" if args.offline else "gemini"
        folder = ROOT / "eval/results" / (datetime.now().strftime("load10_%Y%m%d_%H%M%S_") + mode)
        folder.mkdir(parents=True)
        print(folder, flush=True)
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/api/v1"
        logging.getLogger("src.services.rag_service").setLevel(logging.ERROR)
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic()+30
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Local API failed to start")
                time.sleep(.05)
            seed()
            asyncio.run(benchmark(url, folder, args.offline))
        finally:
            server.should_exit = True
            thread.join()
            engine.dispose()


if __name__ == "__main__":
    main()
