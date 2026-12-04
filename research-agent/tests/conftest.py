import os

os.environ.setdefault("INTERNAL_API_KEY", "k" * 48)
# Env vars beat a local .env file: tests never depend on (or pay for) a real model.
os.environ["OPENROUTER_MODEL"] = "test/model:free"
os.environ["ALLOW_PAID_MODELS"] = "false"
