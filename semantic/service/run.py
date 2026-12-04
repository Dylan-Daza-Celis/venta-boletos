"""Un solo escritor, exclusivamente en loopback."""
import os
import uvicorn
from .main import app


def main():
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=int(os.getenv("SEMANTIC_PORT", "8001")), workers=1, access_log=False))
    app.state.shutdown = lambda: setattr(server, "should_exit", True)
    server.run()


if __name__ == "__main__":
    main()
