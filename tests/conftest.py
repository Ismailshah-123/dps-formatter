"""Test-wide isolation: never read a developer's or deployment's .env during tests, so test
results do not depend on local secrets (e.g. EXAM_BOOTSTRAP_TOKEN)."""
from app.core.config import Settings

Settings.model_config["env_file"] = None
