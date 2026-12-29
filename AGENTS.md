# Contributor workflow

Use Python 3.12 and Node 22. Run commands at repository root unless indicated.
Read ARCHITECTURE.md and docs/ML.md before changing data definitions.

- Install from requirements.txt and web/package-lock.json. Update requirements.in first, then use uv pip compile requirements.in -o requirements.txt.
- Add a reviewed Alembic migration when changing api/db.py. Verify on an empty and upgraded PostgreSQL database.
- Keep currency as integer minor units in storage and localise only at presentation. Preserve ISO business dates. Avoid combining currencies or treating synthetic trends as evidence about actual retailers.
- Authorise every sensitive operation on the server. Keep the analyst plan vocabulary finite. Do not execute model text, log credentials or send transaction-level customer data to a provider.
- Test new features with python -m pytest -q, npm --prefix web test and npm --prefix web run build. For UI changes run node web/check.mjs on a private seeded instance. Format Python with Ruff and frontend files with Prettier.
- Keep .env, database files, dependency folders, compiled assets and local ML artifacts out of Git. Use synthetic data in screenshots.
