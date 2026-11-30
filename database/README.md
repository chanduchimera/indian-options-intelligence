# Database

Milestone 1 schema is owned by SQLAlchemy models in `backend/app/db/models.py` and Alembic revision `backend/alembic/versions/0001_milestone1_auth.py`.

See `DATABASE_SCHEMA.md` at the repository root.

Compose uses PostgreSQL 16. The Linux agent fallback may use SQLite (`sqlite+aiosqlite`) for verification when Docker is unavailable.
