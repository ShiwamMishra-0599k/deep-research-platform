from fastapi.testclient import TestClient

from research_agent.server import create_app

client = TestClient(create_app())  # no `with`: lifespan (Redis) not started


def test_research_requires_key():
    assert client.post("/research", json={"query": "q"}).status_code == 401
    assert client.post("/research", json={"query": "q"}, headers={"X-Internal-Key": "wrong"}).status_code == 401


def test_metrics_requires_key():
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers={"X-Internal-Key": "k" * 48}).status_code == 200


def test_no_cors_headers():
    r = client.options("/research", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
