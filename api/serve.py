"""Single-process entry point for a private demonstration."""

import uvicorn
from .init import initialize

if __name__ == "__main__":
    initialize()
    uvicorn.run("api.main:app", host="0.0.0.0", port=3000)
