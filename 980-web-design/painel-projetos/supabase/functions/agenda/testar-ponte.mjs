// Teste da ponte da agenda: a função real, com Supabase, Deno e o Apps Script falsos.
import fs from 'node:fs';
import path from 'node:path';
import url from 'node:url';
import os from 'node:os';
const aqui = path.dirname(url.fileURLToPath(import.meta.url));
const fonte = process.argv[2];
let src = fs.readFileSync(fonte, 'utf8').replace(/import \{ createClient \} from "jsr:[^"]+";/, 'const { createClient } = globalThis.__sb;').replace('class Erro extends Error { constructor(msg: string, public status = 400) { super(msg); } }', 'class Erro extends Error { status: number; constructor(msg: string, status = 400) { super(msg); this.status = status; } }');
const FN = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'agenda-ponte-')), 'fn.mts');   // fora do repo
fs.writeFileSync(FN, src);

const cred = {};
const SEG = 'a'.repeat(64), URLP = 'https://script.google.com/macros/s/ABC_123/exec';
const pedidos = [];
const pedidosGoogle = [];
// duas contas de mesmo primeiro nome no mesmo dia no índice das folhas de call
const indiceJson = JSON.stringify([
  { caminho: 'clientes/Ana Souza/00 - roteiros calls/2026-11-20 - call/C.pdf', chave: 'p/' + 'c'.repeat(40) + '.pdf', conta: 'Ana Souza', data: '2026-11-20', pasta: '2026-11-20 - call', nome: 'C.pdf', sha: '1' },
  { caminho: '30-comercial/assessoria-prospects/Ana Lima/00 - roteiros calls/2026-11-20 - call/P.pdf', chave: 'p/' + 'd'.repeat(40) + '.pdf', conta: 'Ana Lima', data: '2026-11-20', pasta: '2026-11-20 - call', nome: 'P.pdf', sha: '2' },
  { caminho: 'clientes/Bruno Dias Júnior/00 - roteiros calls/2026-11-20 - call/J.pdf', chave: 'p/' + 'e'.repeat(40) + '.pdf', conta: 'Bruno Dias Júnior', data: '2026-11-20', pasta: '2026-11-20 - call', nome: 'J.pdf', sha: '3' },
]);
let contaDaPonte = 'agenda@example.com';
const eventos = { e1: { id: 'e1', summary: 'Call Bruno', start: { dateTime: '2026-11-17T14:00:00-03:00' }, end: { dateTime: '2026-11-17T15:00:00-03:00' }, htmlLink: 'x' } };
globalThis.__sb = { createClient: () => ({
  rpc: async (n, a) => {
    if (n === 'agenda_cred') return { data: { ...cred } };
    if (n === 'agenda_cred_gravar') { Object.assign(cred, a.p); return { data: null }; }
    if (n === 'agenda_token_tipo') return { data: a.p_token === 'repo' ? 'repo' : null };
    if (n === 'financas_pode_ler') return { data: true };
    if (n === 'agenda_estado_usar') return { data: a.p_estado === 'st1' ? 'v@x' : null };
    return { data: null };
  },
  auth: { getUser: async () => ({ data: { user: { email: 'v@x' } } }) },
  storage: { from: () => ({ download: async (k) => (k === 'indice.json' ? { data: { text: async () => indiceJson } } : { data: null }) }) },
}) };
globalThis.Deno = { env: { get: () => 'x' }, serve: (h) => { globalThis.__h = h; } };
globalThis.fetch = async (u, init = {}) => {
  if (String(u).startsWith('https://oauth2.googleapis.com/token')) return new Response(JSON.stringify({ access_token: 'at', refresh_token: 'rt', expires_in: 3600 }));
  if (String(u).startsWith('https://www.googleapis.com/')) { pedidosGoogle.push(String(u)); return new Response(JSON.stringify(String(u).endsWith('/calendars/primary') ? { id: 'agenda@example.com', summary: 'Continuum' } : { summary: 'errado' })); }
  if (String(u) !== URLP) throw new Error('fetch inesperado ' + u);
  const b = JSON.parse(init.body); pedidos.push(b);
  const sai = (o) => new Response(JSON.stringify(o));
  if (b.segredo !== SEG) return sai({ erro: 'segredo' });
  if (b.caminho === '/calendars/primary') return sai({ status: 200, corpo: { id: contaDaPonte } });
  if (b.caminho === '/calendars/primary/events' && b.metodo === 'GET') return sai({ status: 200, corpo: { items: Object.values(eventos) } });
  if (b.caminho === '/calendars/primary/events' && b.metodo === 'POST') { const e = { id: 'e2', htmlLink: 'x', ...b.corpo, hangoutLink: b.corpo.conferenceData ? 'https://meet.google.com/abc-defg-hij' : undefined }; eventos.e2 = e; return sai({ status: 200, corpo: e }); }
  const m = b.caminho.match(/events\/(.+)$/);
  if (m && b.metodo === 'GET') return sai({ status: 200, corpo: eventos[m[1]] });
  if (m && b.metodo === 'PATCH') { Object.assign(eventos[m[1]], b.corpo); return sai({ status: 200, corpo: eventos[m[1]] }); }
  if (m && b.metodo === 'DELETE') { delete eventos[m[1]]; return sai({ status: 204, corpo: null }); }
  return sai({ erro: 'caminho' });
};
await import(url.pathToFileURL(FN).href);
const chamar = async (corpo, leitor = true) => {
  const r = await globalThis.__h(new Request('https://f/agenda', { method: 'POST', headers: leitor ? { 'x-sessao': 'jwt' } : { 'x-agenda-token': 'repo' }, body: JSON.stringify(corpo) }));
  return { st: r.status, j: await r.json() };
};
let falhas = 0;
const ok = (c, msg) => { console.log((c ? 'ok   ' : 'FALHA') + ' ' + msg); if (!c) falhas++; };

let r = await chamar({ acao: 'estado' });
ok(r.st === 200 && r.j.autorizado === false && r.j.modo === null, 'estado desconectado');
r = await chamar({ acao: 'listar' });
ok(r.st === 409, 'listar sem conexão = 409');
r = await chamar({ acao: 'conectar_ponte', url: 'https://exemplo.com/exec', segredo: SEG });
ok(r.st === 400, 'endereço errado recusado');
r = await chamar({ acao: 'conectar_ponte', url: URLP, segredo: 'b'.repeat(64) });
ok(r.st === 409 && /chave/.test(r.j.erro), 'chave errada = 409 ' + r.j.erro);
contaDaPonte = 'outra@example.com';
r = await chamar({ acao: 'conectar_ponte', url: URLP, segredo: SEG });
ok(r.st === 409 && /outra@example.com/.test(r.j.erro) && !cred.ponte_url, 'outra conta recusada e nada gravado');
contaDaPonte = 'agenda@example.com';
r = await chamar({ acao: 'conectar_ponte', url: URLP, segredo: SEG });
ok(r.st === 200 && cred.modo === 'ponte' && cred.ponte_segredo === SEG, 'conectar_ponte grava');
r = await chamar({ acao: 'estado' }, false);
ok(r.j.modo === 'ponte' && r.j.autorizado === true, 'estado pelo token do repo = ponte');
r = await chamar({ acao: 'listar', de: '2026-11-16', ate: '2026-11-22' }, false);
ok(r.st === 200 && r.j.eventos.length === 1 && r.j.eventos[0].inicio === '14:00' && r.j.modo === 'ponte', 'listar normaliza');
const ultimoGet = pedidos.filter((p) => p.caminho.endsWith('/events') && p.metodo === 'GET').pop();
ok(ultimoGet.query.singleEvents === 'true' && ultimoGet.query.timeMin.startsWith('2026-11-16'), 'query repassada');
r = await chamar({ acao: 'criar', titulo: 'Teste', dia: '2026-11-18', inicio: '10:00', fim: '11:00', com_meet: true });
const post = pedidos.filter((p) => p.metodo === 'POST').pop();
ok(r.st === 200 && post.query.conferenceDataVersion === '1' && post.corpo.reminders.overrides[0].minutes === 30 && r.j.evento.tipo_call === 'Meet', 'criar com Meet');
const n = pedidos.length;
r = await chamar({ acao: 'mover', id: 'e1', dia: '2026-11-19' });
ok(r.st === 200 && pedidos.length - n === 2 && r.j.evento.dia === '2026-11-19' && r.j.evento.inicio === '14:00', 'mover = GET + PATCH, hora mantida');
// o PDF certo no evento certo
eventos.r1 = { id: 'r1', summary: 'Call · Ana Lima', start: { dateTime: '2026-11-20T10:00:00-03:00' }, end: { dateTime: '2026-11-20T11:00:00-03:00' } };
eventos.r2 = { id: 'r2', summary: 'Call · Ana', start: { dateTime: '2026-11-20T15:00:00-03:00' }, end: { dateTime: '2026-11-20T16:00:00-03:00' } };
eventos.r3 = { id: 'r3', summary: 'Sessão com o Bruno', start: { dateTime: '2026-11-20T17:00:00-03:00' }, end: { dateTime: '2026-11-20T18:00:00-03:00' } };
r = await chamar({ acao: 'listar', de: '2026-11-16', ate: '2026-11-22' }, false);
const evR = (id) => r.j.eventos.find((e) => e.id === id);
ok(evR('r1').pdfs.length === 1 && evR('r1').pdfs[0].nome === 'P.pdf', '"Call · Ana Lima" recebe só a folha da Ana Lima');
ok(evR('r2').pdfs.length === 0, '"Call · Ana" não recebe nenhuma (duas Anas no dia)');
ok(evR('r3').pdfs.length === 1 && evR('r3').pdfs[0].nome === 'J.pdf', 'primeira palavra única no dia ainda casa (Bruno)');
delete eventos.r1; delete eventos.r2; delete eventos.r3;
// sem "de", a semana começa no dia de Brasília: às 23h30 de 16/11 em Brasília já é 17/11 em UTC
const DataReal = globalThis.Date, agoraFalso = DataReal.parse('2026-11-17T02:30:00Z');
globalThis.Date = class extends DataReal { constructor(...a) { super(...(a.length ? a : [agoraFalso])); } static now() { return agoraFalso; } };
r = await chamar({ acao: 'listar' }, false);
globalThis.Date = DataReal;
const hojeBSB = '2026-11-16';
const getSemDe = pedidos.filter((p) => p.caminho.endsWith('/events') && p.metodo === 'GET').pop();
ok(r.st === 200 && r.j.de === hojeBSB && getSemDe.query.timeMin.startsWith(hojeBSB), 'listar sem "de" começa hoje em Brasília (' + hojeBSB + ')');
r = await chamar({ acao: 'excluir', id: 'e2' });
ok(r.st === 200 && !eventos.e2, 'excluir (204)');
r = await chamar({ acao: 'desconectar' });
ok(r.st === 200 && !cred.ponte_url && cred.modo === null, 'desconectar');
r = await chamar({ acao: 'listar' });
ok(r.st === 409, 'depois de desconectar = 409');
// CORS: o padrão do template é aberto ("*"); feche pela origem do sistema na função
const op = await globalThis.__h(new Request('https://f/agenda', { method: 'OPTIONS' }));
ok(op.headers.get('access-control-allow-origin') === '*', 'CORS respondido no OPTIONS');
// OAuth descobre a conta pelo id de /calendars/primary
Object.assign(cred, { client_id: 'x.apps.googleusercontent.com', client_secret: 'segredo' });
r = await chamar({ acao: 'oauth_trocar', code: 'c', state: 'st1' });
ok(r.st === 200 && r.j.conta === 'agenda@example.com' && !r.j.outra_conta && cred.modo === 'oauth' && pedidosGoogle.at(-1).endsWith('/calendar/v3/calendars/primary'), 'oauth_trocar lê a conta em GET /calendars/primary');
console.log(falhas ? `${falhas} falha(s)` : 'tudo certo');
process.exit(falhas ? 1 : 0);
