// Exécute static/lunii_manager.js hors navigateur pour les tests Python
// (tests/test_lunii_manager_js.py). Usage : node lunii_manager_runner.mjs <js> <spec.json>
import fs from 'fs';
import path from 'path';
import vm from 'vm';
import nodeCrypto from 'crypto';

const [jsPath, specPath] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
const store = {};
const ctx = {
  window: {}, console, crypto: globalThis.crypto, TextDecoder, TextEncoder, Uint8Array, DataView,
  document: { getElementById: () => null, addEventListener: () => {} },
  localStorage: { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; } },
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(jsPath, 'utf8'), ctx);
const T = ctx.window.LuniiManager._internals;
const hex = (b) => Buffer.from(b).toString('hex');
const unhex = (h) => new Uint8Array(Buffer.from(h, 'hex'));
const out = { keys: {}, bt: [], converted: [], errors: {} };

for (const [name, mdFile] of Object.entries(spec.md || {})) {
  try {
    const k = T.v3Keys(new Uint8Array(fs.readFileSync(mdFile)));
    out.keys[name] = { key: hex(k.key), iv: hex(k.iv), bt: hex(k.bt) };
  } catch (e) { out.errors[name] = e.message; }
}
for (const { ri, uuid } of spec.bt || []) {
  out.bt.push(hex(T.v2GenerateBt(unhex(ri), T.v2ComputeSpecificKey(unhex(uuid)))));
}
if (spec.convert) {
  const { src, md, dst } = spec.convert;
  const keys = T.v3Keys(new Uint8Array(fs.readFileSync(md)));
  const form = T.detectPackForm(new Uint8Array(fs.readFileSync(path.join(src, 'ri'))));
  out.form = form;
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true })
    .flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
  for (const f of walk(src)) {
    const rel = path.relative(src, f).split(path.sep).join('/');
    if (rel === 'md' || rel === 'bt') continue;
    const data = await T.convertFileForV3(rel, new Uint8Array(fs.readFileSync(f)), form, keys);
    const target = path.join(dst, rel);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, data);
    out.converted.push(rel);
  }
}
// Déchiffrement de contrôle par OpenSSL (indépendant de WebCrypto), avec la
// clé et l'IV calculés par le test Python.
for (const { file, key, iv, dst } of spec.decrypt || []) {
  const data = fs.readFileSync(file);
  const n = Math.min(512, data.length - (data.length % 16));
  const d = nodeCrypto.createDecipheriv('aes-128-cbc', Buffer.from(key, 'hex'), Buffer.from(iv, 'hex'));
  d.setAutoPadding(false);
  fs.writeFileSync(dst, Buffer.concat([d.update(data.subarray(0, n)), d.final(), data.subarray(n)]));
}
process.stdout.write(JSON.stringify(out));
