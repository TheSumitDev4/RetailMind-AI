"""Single-process entry point for a private demonstration."""

import uvicorn
from .init import initialize


def preview_app():
    from .main import app
    from .db import cfg

    # Only the explicit, synthetic Cloud demo entry point supports embedding.
    app.state.embedded_demo = cfg.demo_access and cfg.seed_demo
    return app


if __name__ == "__main__":
    initialize()
    uvicorn.run(preview_app(), host="0.0.0.0", port=3000)
