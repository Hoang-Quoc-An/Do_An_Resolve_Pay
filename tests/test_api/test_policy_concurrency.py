import asyncio
from threading import Barrier

import httpx
from fastapi import FastAPI

from src.api import assistant
from src.services.auth_service import AuthService


def test_policy_calls_overlap_and_preserve_context(monkeypatch):
    app = FastAPI()
    app.include_router(assistant.router)
    barrier = Barrier(10, timeout=5)

    def lookup(query, *, conversation_context, audience, allow_ticket_lookup):
        assert audience == "customer" and not allow_ticket_lookup
        barrier.wait()
        return {"answer": query, "context": conversation_context}

    monkeypatch.setattr(assistant, "query_policy_chat", lookup)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            responses = await asyncio.gather(
                *(
                    client.post(
                        "/assistant/policy-question",
                        headers={"Authorization": "Bearer " + AuthService.issue_session(f"user{i}")},
                        json={"query": f"question{i}", "context": [f"prior{i}"]},
                    )
                    for i in range(10)
                )
            )
            for i, response in enumerate(responses):
                assert response.json() == {"answer": f"question{i}", "context": [f"prior{i}"]}

    asyncio.run(run())
