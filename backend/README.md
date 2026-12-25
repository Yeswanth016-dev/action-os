# Backend

Run these commands from the action-os directory.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp .env.example .env
```

Add your Sarvam key to .env to enable live planning.

```sh
cd backend
python -m uvicorn app.main:app --reload
```

The API is available at http://127.0.0.1:8000 and interactive documentation
at http://127.0.0.1:8000/docs. SQLite data is stored in action-os/action_os.db
by default. Relative SQLite paths are resolved from the project root.

Run tests from backend/ with `python -m pytest -q`. Tests use temporary
databases and a simulated planner. They do not call Sarvam.

See ../docs/api-contract.md for the client contract. Sarvam integration uses
the official SDK's chat.completions_v2 method, as described in the
[developer quickstart](https://docs.sarvam.ai/api/getting-started/quickstart)
and [chat documentation](https://docs.sarvam.ai/api/token-factory/chat-completions).
