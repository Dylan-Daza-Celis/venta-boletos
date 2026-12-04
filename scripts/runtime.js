const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');

function loadEnv() {
  const filename = path.join(root, '.env');
  if (!fs.existsSync(filename)) return;
  for (const line of fs.readFileSync(filename, 'utf8').split(/\r?\n/)) {
    const match = /^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$/.exec(line);
    if (match && process.env[match[1]] === undefined) {
      process.env[match[1]] = match[2].replace(/^(['"])(.*)\1$/, '$2');
    }
  }
}

function python() {
  const executable = path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
  if (!fs.existsSync(executable)) throw new Error('Falta el entorno virtual. Ejecuta npm run setup.');
  return executable;
}

module.exports = { root, python, loadEnv };
