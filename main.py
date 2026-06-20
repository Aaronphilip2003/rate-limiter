from typing import TypedDict
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import time

app = FastAPI()


class RateLimitData(TypedDict):
    count: int
    window_start: float


# In-memory storage
rate_limit_store: dict[str, RateLimitData] = {}

# Configuration
LIMIT = 5
WINDOW = 60  # seconds


@app.middleware("http")
async def rate_limiter(request: Request, call_next):
    client = request.client

    if client is None:
        return JSONResponse(
            status_code=400,
            content={"error": "Unable to determine client IP"}
        )

    client_ip = client.host
    current_time = time.time()

    # First request from this IP
    if client_ip not in rate_limit_store:
        rate_limit_store[client_ip] = {
            "count": 1,
            "window_start": current_time
        }

    else:
        user_data = rate_limit_store[client_ip]

        # Reset window if expired
        if current_time - user_data["window_start"] > WINDOW:
            user_data["count"] = 1
            user_data["window_start"] = current_time

        else:
            user_data["count"] += 1

            # Reject if limit exceeded
            if user_data["count"] > LIMIT:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "Rate limit exceeded",
                        "limit": LIMIT,
                        "window_seconds": WINDOW,
                        "current_count": user_data["count"]
                    }
                )

    print(
        f"IP={client_ip} "
        f"COUNT={rate_limit_store[client_ip]['count']}"
    )

    response = await call_next(request)

    current_count = rate_limit_store[client_ip]["count"]

    response.headers["X-RateLimit-Limit"] = str(LIMIT)
    response.headers["X-RateLimit-Remaining"] = str(
        max(0, LIMIT - current_count)
    )

    return response


@app.get("/")
async def read_root():
    return {
        "message": "Hello World"
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy"
    }