// Teste la liste de « Ma Lunii » (static/lunii_manager.js) avec un faux DOM et un faux appareil.
// Usage : node lunii_list_runner.mjs <js>  → écrit un JSON de résultats sur stdout.
import fs from 'fs';
import vm from 'vm';

const handlers = {};
const stub = (id) => ({
  id, dataset: {}, classList: { add() {}, remove() {} },
  set innerHTML(v) { this._h = v; }, get innerHTML() { return this._h || ''; },
  addEventListener(t, f) { handlers[t] = f; },
  querySelector: () => null, querySelectorAll: () => [],
});
const els = {};
const ctx = {
  window: {}, console, crypto: globalThis.crypto, TextDecoder, TextEncoder, Uint8Array, DataView,
  document: { getElementById: (id) => (['lm-list', 'lm-toolbar'].includes(id) ? (els[id] ||= stub(id)) : null),
              addEventListener: () => {}, querySelectorAll: () => [],
              createElement: () => ({ set textContent(v) { this.innerHTML = String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;'); } }) },
  localStorage: { getItem: () => null, setItem: () => {} },
  confirm: () => true, alert: () => {}, setTimeout,
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
const L = ctx.window.LuniiManager._list;

const U = (n) => n.toString(16).padStart(2, '0').repeat(16).replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5');
const mk = (n) => ({ uuid: U(n), ref: U(n).slice(-8).toUpperCase(), title: 'P' + n, description: '', packType: 'x' });
const piStore = { bytes: new Uint8Array(0) };
const removedDirs = [];
const fileHandle = (name) => ({
  async getFile() { return { async arrayBuffer() { return piStore.bytes.buffer.slice(piStore.bytes.byteOffset, piStore.bytes.byteOffset + piStore.bytes.length); } }; },
  async createWritable() { const parts = []; return { async write(b) { parts.push(Uint8Array.from(b)); }, async close() { piStore.bytes = Uint8Array.from(parts.flatMap((p) => [...p])); } }; },
});
const device = {
  async getFileHandle(name) { if (name !== '.pi') throw new Error('absent'); return fileHandle(name); },
  async getDirectoryHandle(name) { if (name !== '.content') throw new Error('absent'); return { async removeEntry(r) { removedDirs.push(r); } }; },
};
const key = (k, extra = {}) => handlers.keydown({ key: k, preventDefault() {}, ...extra });
const click = (i, extra = {}) => handlers.click({ target: { closest: () => ({ dataset: { index: String(i) } }) }, ...extra });

const out = {};
// Les gestionnaires sont liés par renderUI : on le déclenche via un faux appareil connecté.
L.load([1, 2, 3, 4, 5].map(mk), device);
L.bind(); // renderUI le fait quand l'appareil est connecté
piStore.bytes = Uint8Array.from([1, 2, 3, 4, 5].flatMap((n) => [...Buffer.from(U(n).replace(/-/g, ''), 'hex')]));
out.bound = Object.keys(handlers);
const names = () => L.state().order.map((u) => 'P' + parseInt(u.slice(0, 2), 16));

click(2);                       // P3
key('ArrowUp', { altKey: true });
out.altUp = names();            // P1 P3 P2 P4 P5
key('Home');                    // curseur sur P1
key('ArrowDown', { shiftKey: true }); key('ArrowDown', { shiftKey: true }); // P1..P2 ... sélection de 3
out.rangeSel = L.state().selected.length;
key('Delete');
out.removedAfterDelete = L.state().removed.length;
key('z', { ctrlKey: true });
out.removedAfterUndo = L.state().removed.length;
key('Escape');
L.select(4, {});                // P5
L.drop([U(5)], 0, false);       // P5 en premier
out.afterDrop = names();
out.dirty = L.state().changes;
// Application : P2 retiré, ordre conservé
L.select(names().indexOf('P2'), {});
key('Delete');
await ctx.window.LuniiManager.apply();
out.removedDirs = removedDirs;
out.piHex = Buffer.from(piStore.bytes).toString('hex');
out.packsAfter = L.packs().map((u) => 'P' + parseInt(u.slice(0, 2), 16));
console.log(JSON.stringify(out));
