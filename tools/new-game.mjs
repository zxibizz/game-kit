#!/usr/bin/env node
// A new game from the template: node tools/new-game.mjs <dir> --app <id> --title "<Name>" [--desc "<one line>"]
// <id> is short and lowercase (pipes, snake): it names the storage keys, the caches, the image and the subdomain.
// The game gets the template (its own from then on), the kit's copy (tools/kit-sync.mjs) and placeholder icons;
// every language starts with the English words, to be translated.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const KIT = path.resolve(fileURLToPath(new URL('..', import.meta.url)));
const LANGS = { de: 'German', es: 'Spanish', fr: 'French', it: 'Italian', ja: 'Japanese', ko: 'Korean', nl: 'Dutch', pl: 'Polish', pt: 'Portuguese (Brazil)', ru: 'Russian', tr: 'Turkish', zh: 'Chinese (Simplified)' };

function args() {
  const a = process.argv.slice(2), o = { dir: null };
  for (let i = 0; i < a.length; i++) {
    if (a[i].startsWith('--')) o[a[i].slice(2)] = a[++i];
    else o.dir = a[i];
  }
  return o;
}

// ---------- a tiny PNG writer for the placeholder icons ----------
const CRC = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc32 = (buf) => { let c = -1; for (const b of buf) c = CRC[(c ^ b) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type), data]), crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}
export function png(size, pixel) {   // pixel(x, y) → [r, g, b, a] at the centre of the pixel, in 0..1 units
  const raw = Buffer.alloc((size * 4 + 1) * size);
  for (let y = 0; y < size; y++) {
    raw[y * (size * 4 + 1)] = 0;
    for (let x = 0; x < size; x++) {
      const p = pixel((x + 0.5) / size, (y + 0.5) / size), o = y * (size * 4 + 1) + 1 + x * 4;
      for (let k = 0; k < 4; k++) raw[o + k] = Math.round(Math.max(0, Math.min(1, p[k])) * 255);
    }
  }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4); ihdr[8] = 8; ihdr[9] = 6;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}
// the placeholder: a yellow disc on the background colour, full bleed (the icons are maskable)
function placeholder(size) {
  return png(size, (x, y) => {
    const d = Math.hypot(x - 0.5, y - 0.5), e = Math.max(0, Math.min(1, (0.25 - d) * size + 0.5));
    return [0.106 + e * (1 - 0.106), 0.133 + e * (0.82 - 0.133), 0.2 + e * (0.247 - 0.2), 1];
  });
}

function copyTree(src, dst, map) {
  fs.mkdirSync(dst, { recursive: true });
  for (const e of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, e.name), d = path.join(dst, e.name);
    if (e.isDirectory()) copyTree(s, d, map);
    else if (/\.(js|mjs|html|css|md|json|webmanifest|yml|yaml|txt)$|^\.gitignore$|Dockerfile$/.test(e.name)) fs.writeFileSync(d, map(fs.readFileSync(s, 'utf8')));
    else fs.copyFileSync(s, d);
  }
}

export async function newGame({ dir, app, title, desc }) {
  if (!dir || !app || !title) throw new Error('usage: node tools/new-game.mjs <dir> --app <id> --title "<Name>" [--desc "<one line>"]');
  if (!/^[a-z][a-z0-9-]{1,20}$/.test(app)) throw new Error(`--app: short, lowercase latin letters, digits and "-": ${app}`);
  // the title and the description go into HTML, JS and JSON as they are
  for (const [k, val] of [['title', title], ['desc', desc || '']]) if (/["\\<>&`$]/.test(val)) throw new Error(`--${k}: no quotes, backslashes, <, >, &, \` or $: ${val}`);
  desc = desc || `${title}: no ads, works offline`;
  const dst = path.resolve(dir);
  if (fs.existsSync(dst) && fs.readdirSync(dst).filter((f) => f !== '.git').length) throw new Error(`${dst} is not empty`);
  const map = (s) => s.replaceAll('__APP__', app).replaceAll('__TITLE__', title).replaceAll('__DESC__', desc);
  copyTree(path.join(KIT, 'template'), dst, map);
  // every language starts with the English words
  const en = fs.readFileSync(path.join(dst, 'public/lang/en.js'), 'utf8').replace(/^\/\/.*\n\/\/.*\n/, '');
  const man = JSON.parse(fs.readFileSync(path.join(dst, 'public/manifest.webmanifest'), 'utf8'));
  for (const [code, name] of Object.entries(LANGS)) {
    fs.writeFileSync(path.join(dst, `public/lang/${code}.js`), `// ${name}: the game's words (English for now: translate them).\n${en}`);
    fs.writeFileSync(path.join(dst, `public/manifest.${code}.webmanifest`), JSON.stringify({ ...man, lang: code }, null, 2) + '\n');
  }
  fs.mkdirSync(path.join(dst, 'public/icons'), { recursive: true });
  for (const [f, s] of [['favicon-64.png', 64], ['apple-touch-icon.png', 180], ['icon-192.png', 192], ['icon-512.png', 512]]) fs.writeFileSync(path.join(dst, 'public/icons', f), placeholder(s));
  const { sync } = await import(path.join(KIT, 'shared/tools/kit-sync.mjs'));
  sync(KIT, dst);
  const { release } = await import(path.join(dst, 'tools/release.mjs'));
  return release(dst, null);
}

if (process.argv[1] && import.meta.url === new URL(`file://${path.resolve(process.argv[1])}`).href) {
  try {
    const o = args(), v = await newGame(o);
    console.log(`${o.dir}: ${o.title} (${o.app}) ${v.sw}, ${v.assets.length} files offline`);
    console.log('next: cd there, git init, node --test test/*.test.js, npm start; translate public/lang/*.js and the manifests');
  } catch (e) { console.error(e.message); process.exit(1); }
}
