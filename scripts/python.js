const { spawn } = require('node:child_process');
const { root, python, loadEnv } = require('./runtime');
loadEnv();
try {
  const child = spawn(python(), process.argv.slice(2), { cwd: root, stdio: 'inherit', windowsHide: true });
  child.on('exit', (code) => process.exit(code ?? 1));
  child.on('error', (error) => { console.error(error.message); process.exit(1); });
} catch (error) { console.error(error.message); process.exit(1); }
