// Dev-server only: stores click-to-comment notes in ../feedback/notes.json (repo root, git-ignored).
// GET  /__feedback          -> all notes
// POST /__feedback          -> add a note  { route, selector, label, snippet, text, viewport }
// POST /__feedback/delete   -> { id }      remove a note (only while still open)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FILE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../feedback/notes.json');

const load = () => { try { return JSON.parse(fs.readFileSync(FILE, 'utf8')); } catch { return []; } };
const save = (notes) => {
  fs.mkdirSync(path.dirname(FILE), { recursive: true });
  const tmp = FILE + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(notes, null, 2) + '\n');
  fs.renameSync(tmp, FILE);
};
const body = (req) => new Promise((ok, fail) => {
  let s = '';
  req.on('data', (c) => { s += c; if (s.length > 100_000) fail(new Error('too large')); });
  req.on('end', () => { try { ok(JSON.parse(s || '{}')); } catch (e) { fail(e); } });
});
const str = (v, n) => String(v ?? '').slice(0, n);

export default function feedback() {
  return {
    name: 'spike-feedback',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/__feedback', async (req, res) => {
        const send = (code, data) => { res.statusCode = code; res.setHeader('content-type', 'application/json'); res.end(JSON.stringify(data)); };
        try {
          if (req.method === 'GET') return send(200, load());
          if (req.method !== 'POST') return send(405, { error: 'method' });
          const b = await body(req);
          const notes = load();
          if (req.url === '/delete') {
            const keep = notes.filter((n) => !(n.id === b.id && n.status === 'open'));
            save(keep);
            return send(200, { removed: notes.length - keep.length });
          }
          if (!str(b.text, 4000).trim()) return send(400, { error: 'empty note' });
          const n = {
            id: Math.max(0, ...notes.map((x) => x.id)) + 1,
            created: new Date().toISOString(),
            status: 'open',
            route: str(b.route, 300), selector: str(b.selector, 600), label: str(b.label, 200),
            snippet: str(b.snippet, 300), viewport: str(b.viewport, 20), text: str(b.text, 4000).trim(),
          };
          notes.push(n);
          save(notes);
          send(200, n);
        } catch (e) { send(400, { error: e.message }); }
      });
    },
  };
}
