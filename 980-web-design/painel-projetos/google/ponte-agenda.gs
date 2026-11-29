/** Ponte da agenda do painel do sistema. Roda como o dono da agenda. Não editar no Google: a fonte é o repositório. */
var CAMINHO = /^\/calendars\/primary(\/events(\/[A-Za-z0-9_@.%\-]+)?)?$/;
var METODOS = ['GET', 'POST', 'PATCH', 'DELETE'];

function instalar() {
  var p = PropertiesService.getScriptProperties();
  var s = p.getProperty('SEGREDO');
  if (!s) { s = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''); p.setProperty('SEGREDO', s); }
  Logger.log('Agenda: ' + Calendar.Calendars.get('primary').id);
  Logger.log('Chave da ponte: ' + s);
}
function trocarChave() { PropertiesService.getScriptProperties().deleteProperty('SEGREDO'); instalar(); }

function doPost(e) {
  var b;
  try { b = JSON.parse(e.postData.contents); } catch (x) { return sai({ erro: 'corpo' }); }
  var seg = PropertiesService.getScriptProperties().getProperty('SEGREDO');
  if (!seg || !iguais(String(b.segredo || ''), seg)) return sai({ erro: 'segredo' });
  var metodo = String(b.metodo || 'GET').toUpperCase(), caminho = String(b.caminho || '');
  if (METODOS.indexOf(metodo) < 0 || !CAMINHO.test(caminho)) return sai({ erro: 'caminho' });
  var q = b.query || {};
  var qs = Object.keys(q).map(function (k) { return encodeURIComponent(k) + '=' + encodeURIComponent(q[k]); }).join('&');
  var op = { method: metodo.toLowerCase(), muteHttpExceptions: true, headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() } };
  if (b.corpo != null && (metodo === 'POST' || metodo === 'PATCH')) { op.contentType = 'application/json'; op.payload = JSON.stringify(b.corpo); }
  var r = UrlFetchApp.fetch('https://www.googleapis.com/calendar/v3' + caminho + (qs ? '?' + qs : ''), op);
  var t = r.getContentText(), corpo = null;
  try { corpo = t ? JSON.parse(t) : null; } catch (x) { corpo = { bruto: t.slice(0, 500) }; }
  return sai({ status: r.getResponseCode(), corpo: corpo });
}
function doGet() { return sai({ ok: true, ponte: 'agenda' }); }
function sai(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function iguais(a, b) { if (a.length !== b.length) return false; var d = 0; for (var i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; }
