"""Start the GAIA interaction and reasoning environment."""
from __future__ import annotations
import argparse
import logging
from src.gaia.agent import Agent
from src.gaia.config import Settings
from src.gaia.reasoner import LocalReasoner, OpenAICompatibleReasoner
from src.gaia.server import create_server
from src.gaia.storage import Store

def build_agent(settings: Settings) -> Agent:
    store = Store(settings.database_path, audit_retention=settings.audit_retention)
    if settings.remote_enabled:
        reasoner = OpenAICompatibleReasoner(settings.base_url, settings.api_key, settings.model, settings.request_timeout)
    else:
        reasoner = LocalReasoner()
    return Agent(store, reasoner, settings.max_history)

def main() -> None:
    parser = argparse.ArgumentParser(description="Run the GAIA interaction and reasoning environment")
    parser.add_argument("--check", action="store_true", help="validate configuration and initialize storage")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.from_env()
    agent = build_agent(settings)
    if args.check:
        print(f"GAIA configuration OK; mode={agent.mode}; database={settings.database_path}")
        return
    server = create_server(settings, agent)
    print(f"GAIA ready at http://{settings.host}:{server.server_address[1]}")
    print(f"Mode: {agent.mode}. Press Ctrl+C to stop.")
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nShutting down GAIA...")
    finally:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    main()
