const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { execFileSync } = require('node:child_process');

test('write-build-info emits commit, timestamp and version for a given out dir', () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'lumira-buildinfo-'));
  execFileSync(process.execPath, [path.join(__dirname, '..', 'scripts', 'write-build-info.cjs'), out], { stdio: 'pipe' });
  const info = JSON.parse(fs.readFileSync(path.join(out, 'build-info.json'), 'utf8'));
  assert.equal(typeof info.version, 'string');
  assert.ok(info.version.length > 0);
  assert.equal(typeof info.commit, 'string');
  assert.equal(typeof info.commitShort, 'string');
  assert.equal(info.commitShort.length, 7);
  assert.equal(typeof info.builtAt, 'string');
  assert.ok(!Number.isNaN(Date.parse(info.builtAt)));
  assert.equal(typeof info.dirty, 'boolean');
});

test('package build script writes build-info after vite build', () => {
  const pkg = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));
  assert.match(pkg.scripts.build, /write-build-info\.cjs/);
});

test('packaged files include the generated build identity', () => {
  const pkg = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));
  const patterns = pkg.build.files.flatMap(entry => typeof entry === 'string' ? [entry] : []);
  assert.ok(patterns.includes('dist/**/*'), 'dist bundle must be packaged so build-info.json ships');
});
