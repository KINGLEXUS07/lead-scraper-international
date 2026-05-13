import express from 'express';
import sqlite3 from 'sqlite3';
import { randomUUID } from 'node:crypto';

const app = express();
const port = process.env.PORT || 8787;
const apiKey = process.env.BLAFA_BRIDGE_KEY || '';
const dbPath = process.env.DB_PATH || '/data/canva_requests.sqlite';

app.use(express.json({ limit: '1mb' }));

function requireAuth(req, res, next) {
  if (!apiKey) return next();
  const got = req.get('x-blafa-key') || '';
  if (got !== apiKey) return res.status(401).json({ ok: false, error: 'unauthorized' });
  next();
}

const db = new sqlite3.Database(dbPath);
db.serialize(() => {
  db.run(`CREATE TABLE IF NOT EXISTS canva_requests (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    title TEXT,
    brief TEXT NOT NULL,
    format TEXT,
    style TEXT,
    cta TEXT,
    source TEXT,
    result_url TEXT,
    result_note TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
  )`);
});

function now() {
  return new Date().toISOString();
}

app.get('/health', (req, res) => {
  res.json({ ok: true, service: 'blafa-canva-bridge' });
});

app.post('/requests', requireAuth, (req, res) => {
  const body = req.body || {};
  const brief = String(body.brief || body.prompt || '').trim();
  if (brief.length < 10) return res.status(400).json({ ok: false, error: 'brief_required' });

  const id = randomUUID();
  const t = now();
  const data = {
    id,
    status: 'pending',
    title: body.title || 'Canva request',
    brief,
    format: body.format || body.design_type || 'instagram_post',
    style: body.style || 'professionnel, clair, moderne',
    cta: body.cta || '',
    source: body.source || 'n8n',
    result_url: null,
    result_note: null,
    error: null,
    created_at: t,
    updated_at: t,
  };

  db.run(`INSERT INTO canva_requests
    (id,status,title,brief,format,style,cta,source,result_url,result_note,error,created_at,updated_at)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)`,
    [data.id, data.status, data.title, data.brief, data.format, data.style, data.cta, data.source, data.result_url, data.result_note, data.error, data.created_at, data.updated_at],
    (err) => err ? res.status(500).json({ ok: false, error: err.message }) : res.json({ ok: true, request: data })
  );
});

app.get('/requests', requireAuth, (req, res) => {
  const status = req.query.status || 'pending';
  db.all('SELECT * FROM canva_requests WHERE status = ? ORDER BY created_at ASC LIMIT 50', [status], (err, rows) => {
    if (err) return res.status(500).json({ ok: false, error: err.message });
    res.json({ ok: true, requests: rows });
  });
});

app.get('/requests/:id', requireAuth, (req, res) => {
  db.get('SELECT * FROM canva_requests WHERE id = ?', [req.params.id], (err, row) => {
    if (err) return res.status(500).json({ ok: false, error: err.message });
    if (!row) return res.status(404).json({ ok: false, error: 'not_found' });
    res.json({ ok: true, request: row });
  });
});

app.post('/requests/:id/start', requireAuth, (req, res) => {
  db.run('UPDATE canva_requests SET status = ?, updated_at = ? WHERE id = ?', ['in_progress', now(), req.params.id], function updateStart(err) {
    if (err) return res.status(500).json({ ok: false, error: err.message });
    res.json({ ok: true, changed: this.changes });
  });
});

app.post('/requests/:id/complete', requireAuth, (req, res) => {
  const resultUrl = String(req.body?.result_url || '').trim();
  if (!resultUrl) return res.status(400).json({ ok: false, error: 'result_url_required' });
  db.run('UPDATE canva_requests SET status = ?, result_url = ?, result_note = ?, updated_at = ? WHERE id = ?',
    ['completed', resultUrl, req.body?.result_note || '', now(), req.params.id], function updateComplete(err) {
      if (err) return res.status(500).json({ ok: false, error: err.message });
      res.json({ ok: true, changed: this.changes });
    });
});

app.post('/requests/:id/fail', requireAuth, (req, res) => {
  db.run('UPDATE canva_requests SET status = ?, error = ?, updated_at = ? WHERE id = ?',
    ['failed', req.body?.error || 'failed', now(), req.params.id], function updateFail(err) {
      if (err) return res.status(500).json({ ok: false, error: err.message });
      res.json({ ok: true, changed: this.changes });
    });
});

app.listen(port, () => {
  console.log(`blafa-canva-bridge listening on ${port}`);
});
