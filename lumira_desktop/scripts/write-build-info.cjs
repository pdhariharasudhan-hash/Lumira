// Writes dist/build-info.json so the running app can prove which source
// commit and build produced the frontend bundle the user is looking at.
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const outDir = process.argv[2] ? path.resolve(process.argv[2]) : path.join(__dirname, '..', 'dist');
const pkg = require('../package.json');

function git(args) {
  try {
    return execFileSync('git', args, { cwd: path.join(__dirname, '..'), encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return '';
  }
}

const commit = git(['rev-parse', 'HEAD']) || 'unknown';
const dirty = git(['status', '--porcelain']) !== '';

const info = {
  version: pkg.version,
  commit,
  commitShort: commit.slice(0, 7),
  dirty,
  builtAt: new Date().toISOString(),
};

fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, 'build-info.json'), JSON.stringify(info, null, 2));
console.log('build-info:', JSON.stringify(info));
