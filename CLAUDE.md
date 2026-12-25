# ACTION OS project rules

- Backend and API documentation live in backend/ and docs/.
- Frontend ownership belongs to the frontend contributor. Coordinate API changes through docs/api-contract.md.
- Use FastAPI, SQLite and the official sarvamai SDK with sarvam-105b.
- Store user_id on persisted records and use UTC timestamps.
- Save tasks only after explicit plan approval.
- Keep credentials in .env and out of version control.
- Focus sessions, voice and agent tools are deferred for this release.
