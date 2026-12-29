# Vercel deployment

ACTION OS is configured as two projects connected to the same repository.

## Backend project

Create a Vercel project for this repository and set **Root Directory** to `backend`. Vercel detects the Python FastAPI app through `main.py`, which exports `app` from `app.main`. The Python version is pinned to 3.12 in `.python-version`, and dependencies are in `requirements.txt`.

Add these backend environment variables for Production, Preview, and Development as appropriate:

- `DATABASE_URL` or `POSTGRES_URL` must be a PostgreSQL connection URL in hosted deployments. Supabase's Vercel integration supplies `POSTGRES_URL`, which the backend accepts. The backend rejects SQLite on Vercel because function filesystems are temporary. For local runs the default remains `sqlite:///./action_os.db`.
- `SARVAM_API_KEY` is the Sarvam subscription key. It is read by the backend only.

Deploy the backend and copy its public project URL.

## Frontend project

Create a second Vercel project for the same repository and set **Root Directory** to `frontend`. The Vite build command is `npm run build`, and the output directory is `dist`. The `frontend/vercel.json` rewrite forwards `/api/*` to the backend.

Replace the marked `REPLACE-WITH-BACKEND-PROJECT` hostname in `frontend/vercel.json` with the deployed backend hostname, then redeploy the frontend. There are no Sarvam secrets or backend environment variables in the frontend project.

For local development, the frontend sends requests to `/api` and the Vite development server proxy forwards them to the backend.

## Speech and payload size

Speech synthesis requests MP3 from Bulbul v4 Flash. Before returning, the backend caps encoded audio plus a small JSON allowance at 3.8 million bytes. Transcription uploads are capped at 4,000,000 bytes. The transcription path uses `imageio-ffmpeg` to decode browser WebM/Opus and MP4 recordings.

## Verification status

All 53 backend tests pass with SQLite and with an isolated PostgreSQL test instance. All six frontend tests and the Vite production build pass. A deployed Vercel function has not been exercised from this repository, so hosted runtime behavior still needs a deployment smoke test. The requested database-backed daily cap for chat and voice is not implemented, so this branch does not meet the stated public-deployment requirement.
