"""``mita-api``: run the HTTP server."""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "mitaungkot.web_api:app",
        host=os.getenv("MITA_HOST", "127.0.0.1"),
        port=int(os.getenv("MITA_PORT", "8000")),
        reload=os.getenv("MITA_RELOAD") == "1",
    )


if __name__ == "__main__":
    main()
