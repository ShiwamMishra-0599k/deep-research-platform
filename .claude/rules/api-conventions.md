---
paths:
  - "backend/app/routers/**"
  - "research-agent/src/**/server.py"
---
# API conventions
- Validate every request body and query before use.
- Return correct status codes and error messages that leak no internals.
- Check authentication and rate limits on every non-public route.
