import {spawn} from 'node:child_process';
import {existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
import {ensureApi} from './api-ready.mjs';

const frontend = fileURLToPath(new URL('../', import.meta.url));
const root = resolve(frontend, '..');
const target = process.env.ACTION_OS_API_URL || 'http://127.0.0.1:8000';
const python = process.platform === 'win32'
  ? resolve(root, '.venv/Scripts/python.exe') : resolve(root, '.venv/bin/python');
let api, vite, stopping = false;

async function probe() {
  try {
    const response = await fetch(target.replace(/\/$/, '') + '/api/health', {signal: AbortSignal.timeout(1200)});
    return response.ok && (await response.json()).status === 'ok';
  } catch { return false; }
}
function start() {
  console.log('Starting the local ACTION OS API with the project database.');
  const args = ['-m', 'uvicorn', 'app.main:app', '--app-dir', 'backend', '--host', '127.0.0.1', '--port', '8000'];
  if (existsSync(resolve(root, '.env'))) args.push('--env-file', '.env');
  const child = spawn(existsSync(python) ? python : process.platform === 'win32' ? 'python' : 'python3',
    args, {cwd: root, stdio: 'inherit'});
  child.on('error', error => { child.startError = error; console.error(error.message); });
  return child;
}
function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  vite?.kill();
  api?.kill();
  process.exitCode = code;
}
process.on('SIGINT', () => stop());
process.on('SIGTERM', () => stop());
try {
  api = await ensureApi({probe, start, wait: () => new Promise(resolve => setTimeout(resolve, 250)),
    customTarget: Boolean(process.env.ACTION_OS_API_URL)});
  if (stopping) api?.kill();
  else {
    api?.on('exit', code => { if (!stopping) { console.error('ACTION OS API stopped.'); stop(code || 1); } });
    vite = spawn(process.execPath, [resolve(frontend, 'node_modules/vite/bin/vite.js'), ...process.argv.slice(2)],
      {cwd: frontend, stdio: 'inherit'});
    vite.on('error', error => { console.error(error.message); stop(1); });
    vite.on('exit', code => stop(code || 0));
  }
} catch (error) {
  console.error(error.message);
  stop(1);
}
