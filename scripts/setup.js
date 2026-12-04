const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { root, python } = require('./runtime');
function run(executable, args) {
  const child = spawnSync(executable, args, { cwd: root, stdio: 'inherit', windowsHide: true });
  if (child.error || child.status !== 0) throw child.error || new Error(`Falló ${executable}`);
}
try {
  const npmCli = process.env.npm_execpath;
  if (npmCli) run(process.execPath, [npmCli, 'ci']);
  else throw new Error('Ejecuta este instalador mediante npm run setup.');
  if (!fs.existsSync(path.join(root, '.venv'))) {
    run(process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3'), ['-m', 'venv', '.venv']);
  }
  run(python(), ['-m', 'pip', 'install', '-r', 'requirements.lock.txt']);
  console.log('Instalación lista. Usa npm run migrate o npm run init:demo, y después npm start.');
} catch (error) { console.error(error.message); process.exit(1); }
