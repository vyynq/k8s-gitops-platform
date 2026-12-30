"""catalog-api: a small service used to exercise the platform.

It exposes a few business endpoints plus the operational ones the platform
relies on (health probes and Prometheus metrics). Two environment variables
let us inject faults on purpose, which is how the SLO alerts and the chaos
experiments are tested:

- FAULT_LATENCY_MS: extra latency added to every /api request
- FAULT_ERROR_RATE: share of /api requests that fail with a 500 (0.0 to 1.0)
"""

import os
import random
import time

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

APP_VERSION = os.getenv("APP_VERSION", "dev")

REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled, by route and status code.",
    ["method", "route", "status"],
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency, by route.",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5),
)

ITEMS = {
    1: {"id": 1, "name": "keyboard", "stock": 12},
    2: {"id": 2, "name": "monitor", "stock": 4},
    3: {"id": 3, "name": "headset", "stock": 0},
}

app = FastAPI(title="catalog-api", version=APP_VERSION)


def _fault_latency() -> float:
    return float(os.getenv("FAULT_LATENCY_MS", "0")) / 1000


def _fault_error_rate() -> float:
    return float(os.getenv("FAULT_ERROR_RATE", "0"))


@app.middleware("http")
async def observe(request: Request, call_next):
    # Use the route template (/api/items/{item_id}) rather than the raw path,
    # otherwise every item id would create a new time series.
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        if path != "/metrics":
            LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
            REQUESTS.labels(request.method, path, str(status)).inc()


def _maybe_fail():
    delay = _fault_latency()
    if delay:
        time.sleep(delay)
    if random.random() < _fault_error_rate():
        raise HTTPException(status_code=500, detail="injected fault")


@app.get("/")
def root():
    return {"service": "catalog-api", "version": APP_VERSION}


@app.get("/api/items")
def list_items():
    _maybe_fail()
    return list(ITEMS.values())


@app.get("/api/items/{item_id}")
def get_item(item_id: int):
    _maybe_fail()
    if item_id not in ITEMS:
        raise HTTPException(status_code=404, detail="item not found")
    return ITEMS[item_id]


@app.get("/healthz")
def healthz():
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    """Readiness: the service can take traffic."""
    return {"status": "ready"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
