// game-kit's own checks: a game made from the template passes its tests (the kit's shared checks among them),
// and the tools do what they say.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { newGame } from '../tools/new-game.mjs';

const KIT = path.resolve(fileURLToPath(new URL('..', import.meta.url)));
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'kit-test-'));
const says = (re) => (e) => re.test(String(e.stdout) + String(e.stderr));   // a failed run: what it printed
// (without NODE_TEST_CONTEXT: under it a nested `node --test` reports to this runner and always exits 0)
const env = { ...process.env }; delete env.NODE_TEST_CONTEXT;
const node = (cwd, ...args) => execFileSync(process.execPath, args, { cwd, env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });

test('a new game from the template passes its own tests', async () => {
  const dir = path.join(tmp(), 'demo');
  const v = await newGame({ dir, app: 'demo', title: 'Demo' });
  assert.equal(v.sw, '0.1.0');
  assert.ok(v.assets.includes('kit/sw-core.js') && v.assets.includes('lang/ru.js') && v.assets.includes('icons/icon-512.png'));
  assert.ok(!fs.readFileSync(path.join(dir, 'public/client.js'), 'utf8').includes('__APP__'));
  node(dir, '--test', 'test/kit.test.js');   // throws on a failure
  fs.rmSync(path.dirname(dir), { recursive: true, force: true });
});

test('a game that edits its copy of the kit, or forgets a file in sw.js, fails its tests', async () => {
  const dir = path.join(tmp(), 'demo');
  await newGame({ dir, app: 'demo', title: 'Demo' });
  fs.appendFileSync(path.join(dir, 'public/kit/shell.js'), '\n// a local fix\n');
  assert.throws(() => node(dir, '--test', 'test/kit.test.js'), says(/differs from game-kit/));
  node(dir, 'tools/kit-sync.mjs', KIT);   // the sync puts it back
  fs.writeFileSync(path.join(dir, 'public/extra.js'), 'export {};\n');
  assert.throws(() => node(dir, '--test', 'test/kit.test.js'), says(/stale: node tools\/release\.mjs --assets/));
  node(dir, 'tools/release.mjs', '--assets');
  node(dir, '--test', 'test/kit.test.js');
  fs.rmSync(path.dirname(dir), { recursive: true, force: true });
});

test('kit-sync drops a file the new kit no longer has; new-game refuses a title that would break the files', async () => {
  const dir = path.join(tmp(), 'demo');
  await newGame({ dir, app: 'demo', title: 'Demo' });
  const lock = JSON.parse(fs.readFileSync(path.join(dir, 'kit.lock.json'), 'utf8'));
  lock.files['tools/old-tool.mjs'] = 'x';
  fs.writeFileSync(path.join(dir, 'kit.lock.json'), JSON.stringify(lock));
  fs.writeFileSync(path.join(dir, 'tools/old-tool.mjs'), '// from an old kit\n');
  node(dir, 'tools/kit-sync.mjs', KIT);
  assert.ok(!fs.existsSync(path.join(dir, 'tools/old-tool.mjs')));
  await assert.rejects(newGame({ dir: path.join(tmp(), 'x'), app: 'xy', title: 'The "X"' }), /no quotes/);
  fs.rmSync(path.dirname(dir), { recursive: true, force: true });
});

test('release writes the version in all three places', async () => {
  const dir = path.join(tmp(), 'demo');
  await newGame({ dir, app: 'demo', title: 'Demo' });
  node(dir, 'tools/release.mjs', '1.2.3');
  assert.match(fs.readFileSync(path.join(dir, 'public/version.js'), 'utf8'), /VERSION = '1\.2\.3'/);
  assert.match(fs.readFileSync(path.join(dir, 'public/sw.js'), 'utf8'), /VERSION = '1\.2\.3'/);
  assert.equal(JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8')).version, '1.2.3');
  assert.throws(() => node(dir, 'tools/release.mjs', '1.2'), says(/not a version/));
  node(dir, '--test', 'test/kit.test.js');
  fs.rmSync(path.dirname(dir), { recursive: true, force: true });
});

test('the kit\'s words: the same keys in every language, no empty ones', async () => {
  const { KIT_LANGS } = await import('../kit/i18n.js');
  const ref = Object.keys(KIT_LANGS.en).sort();
  assert.equal(Object.keys(KIT_LANGS).length, 13);
  for (const [code, d] of Object.entries(KIT_LANGS)) {
    assert.deepEqual(Object.keys(d).sort(), ref, code);
    for (const v of Object.values(d)) assert.ok(typeof v === 'string' && v.trim(), code);
  }
});

test('code, comments and docs of the kit are in English', () => {
  const walk = (d) => fs.readdirSync(path.join(KIT, d), { withFileTypes: true })
    .flatMap((e) => { const rel = `${d}/${e.name}`; return e.isDirectory() ? walk(rel) : [rel]; });
  const files = [...['kit', 'shared', 'template', 'tools', 'deploy', 'e2e', 'test'].flatMap(walk), 'README.md'];
  for (const f of files) {
    if (f.endsWith('/ru.js')) continue;
    assert.ok(!/[\u0400-\u04FF]/.test(fs.readFileSync(path.join(KIT, f), 'utf8')), `${f} has Cyrillic`);
  }
});
