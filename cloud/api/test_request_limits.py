from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from cloud.api.request_limits import RequestLimits


def limited_client(rate=60):
    app = FastAPI()
    app.add_middleware(RequestLimits, max_body=32, rate_per_minute=rate)

    @app.post("/echo")
    async def echo(request: Request):
        return {"bytes": len(await request.body())}

    return TestClient(app)


def test_actual_size_not_just_declared_length():
    client = limited_client()
    assert client.post("/echo", content=b"x" * 40, headers={"Content-Length": "2"}).status_code == 413
    assert client.post("/echo", content=b"x", headers={"Content-Length": "2"}).status_code == 400
    result = client.post("/echo", content=b"test")
    assert result.status_code == 200 and result.json() == {"bytes": 4}
    assert result.headers["cache-control"] == "no-store"


def test_local_request_budget():
    client = limited_client(rate=1)
    assert client.post("/echo", content=b"test").status_code == 200
    response = client.post("/echo", content=b"test")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
