const { spawn, execFile } = require('node:child_process');
const { randomBytes } = require('node:crypto');
const { root, python, loadEnv } = require('./runtime');
loadEnv();
process.env.SEMANTIC_TOKEN ||= randomBytes(32).toString('hex');
process.env.SEMANTIC_INSTANCE = randomBytes(16).toString('hex');
process.env.SEMANTIC_PORT ||= '8001';
process.env.SEMANTIC_URL = `http://127.0.0.1:${process.env.SEMANTIC_PORT}`;
const children = [];
let stopping = false;
let semanticReady = false;
let exitCode = 0;
function launch(command, args) {
  const child = spawn(command, args, { cwd: root, stdio: 'inherit', env: process.env, windowsHide: true });
  children.push(child);
  child.on('error', (error) => { console.error(error.message); stop(1); });
  child.on('exit', (code) => { if (!stopping) stop(code || 1); });
  return child;
}
function forceStop(child) {
  if (child.exitCode !== null || child.killed) return;
  if (process.platform === 'win32') execFile('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true }, () => {});
  else child.kill('SIGTERM');
}
async function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  exitCode = code;
  if (semanticReady) {
    await fetch(`${process.env.SEMANTIC_URL}/shutdown`, { method: 'POST', headers: { 'X-Sonora-Token': process.env.SEMANTIC_TOKEN },
      signal: AbortSignal.timeout(2000) }).catch(() => {});
  }
  for (const child of children.slice(1)) forceStop(child);
  const deadline = setTimeout(() => { for (const child of children) forceStop(child); process.exit(exitCode); }, 8000);
  deadline.unref();
  await Promise.all(children.map((child) => child.exitCode !== null ? Promise.resolve() : new Promise((resolve) => child.once('exit', resolve))));
  process.exit(exitCode);
}
for (const signal of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.on(signal, () => stop(0));
(async () => {
  launch(python(), ['-m', 'semantic.service.run']);
  const deadline = Date.now() + 90000;
  while (!stopping && Date.now() < deadline) {
    try {
      const response = await fetch(`${process.env.SEMANTIC_URL}/health`, { headers: { 'X-Sonora-Token': process.env.SEMANTIC_TOKEN },
        signal: AbortSignal.timeout(1000) });
      if (response.ok && (await response.json()).instance === process.env.SEMANTIC_INSTANCE) {
        semanticReady = true; launch(process.execPath, ['server.js']); return;
      }
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 300));
  }
  if (!stopping) { console.error('El servicio semántico no estuvo listo a tiempo.'); await stop(1); }
})().catch((error) => { console.error(error.message); stop(1); });
