async def test_live_ok(client):
    r = await client.get("/api/v1/health/live")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


async def test_ready_reports_503_when_database_down(client):
    r = await client.get("/api/v1/health/ready")
    assert r.status_code == 503
    assert r.json()["database"] == "down"


async def test_correlation_id_generated_and_echoed(client):
    r = await client.get("/api/v1/health/live")
    assert len(r.headers["X-Request-ID"]) == 32
    r = await client.get("/api/v1/health/live", headers={"X-Request-ID": "abc-12345678"})
    assert r.headers["X-Request-ID"] == "abc-12345678"


async def test_invalid_correlation_id_replaced(client):
    r = await client.get("/api/v1/health/live", headers={"X-Request-ID": "bad id!"})
    assert r.headers["X-Request-ID"] != "bad id!"


async def test_unknown_route_uses_consistent_error_format(client):
    r = await client.get("/api/v1/nope")
    body = r.json()["error"]
    assert r.status_code == 404 and body["code"] == "http_error" and body["request_id"]
