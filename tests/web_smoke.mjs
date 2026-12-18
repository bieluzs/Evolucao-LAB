// Teste rapido da VERSAO WEB: sobe o servidor numa porta livre, confere as telas e o conteudo da nota.
// Rodar:  npm run test:web      (so faz requisicoes GET: nao grava nada em data/)
import { spawn } from 'node:child_process';
import net from 'node:net';
import assert from 'node:assert/strict';

const livre = () => new Promise((ok) => { const s = net.createServer().listen(0, () => { const p = s.address().port; s.close(() => ok(p)); }); });
const port = await livre();
const base = `http://127.0.0.1:${port}`;
const srv = spawn('npx', ['tsx', 'server.ts'], { env: { ...process.env, PORT: String(port) }, stdio: 'ignore', shell: process.platform === 'win32' });
const texto = (h) => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const get = async (u) => { const r = await fetch(base + u); return { status: r.status, html: await r.text() }; };

let falhas = 0;
const teste = async (nome, fn) => { try { await fn(); console.log('  ok  ', nome); } catch (e) { falhas += 1; console.log('  FALHOU', nome, '\n       ', e.message.split('\n')[0]); } };

try {
  for (let i = 0; i < 60; i += 1) { try { await fetch(base + '/'); break; } catch { await new Promise((r) => setTimeout(r, 500)); } }

  await teste('telas principais respondem 200', async () => {
    for (const u of ['/', '/dentistas', '/pacientes', '/servicos', '/financeiro', '/agenda', '/agenda?tab=telefones', '/tabelas',
      '/tabelas?editar_logo=1', '/pedido/novo', '/pedido/1', '/nota/1', '/nota/1?formato=a5', '/nota/1?formato=a4']) {
      assert.equal((await get(u)).status, 200, u);
    }
  });
  await teste('cidades sem repeticao nos filtros', async () => {
    for (const [u, id] of [['/dentistas', 'dent-f-cid'], ['/agenda?tab=telefones', 'con-f-cid']]) {
      const sel = (await get(u)).html.split(`<select id="${id}"`)[1].split('</select>')[0];
      const ops = [...sel.matchAll(/<option value="([^"]*)"/g)].map((m) => m[1]);
      assert.equal(ops.length, new Set(ops).size, `repetidas em ${u}`);
    }
  });
  await teste('nota: sem 1a/2a via e sem assinatura; com OBS:', async () => {
    const { html } = await get('/nota/1');
    for (const x of ['via-tag', 'RECEBIDO', '1ª VIA', '2ª VIA']) assert.ok(!html.includes(x), x);
    assert.ok(html.includes('OBS:'));
  });
  await teste('nota: crédito à esquerda, débito à direita; metal na coluna direita', async () => {
    const { html } = await get('/nota/1');
    assert.ok(html.indexOf('Crédito Anterior') < html.indexOf('Débito Anterior'));
    assert.ok(html.includes('fin-item fin-right'));
  });
  await teste('nota: total = serviço + metal + débito − crédito', async () => {
    const t = texto((await get('/nota/1?formato=2vias&grama=25&peca=2&debito=10&credito=5')).html);
    const servico = Number(/Valor do Serviço: R\$ ([\d.]+),(\d\d)/.exec(t).slice(1).join('.'));
    const total = Number(/VALOR TOTAL A PAGAR R\$ ([\d.]+),(\d\d)/.exec(t).slice(1).join('.'));
    assert.equal(total, servico + 50 + 10 - 5);
    assert.ok(t.includes('2g × R$ 25,00 = R$ 50,00'));
  });
  await teste('formulário de pedido sem botões removidos e com total ao vivo', async () => {
    const { html } = await get('/pedido/novo');
    for (const x of ['Calcular Total', 'Marcar Entregue', 'btn-chip', 'setObs']) assert.ok(!html.includes(x), x);
    assert.ok(html.includes('id="calcTotal"'));
  });
  await teste('logotipo: painel presente e /lab/logo 404 quando não há logo', async () => {
    assert.ok((await get('/tabelas')).html.includes('id="logoConfig"'));
    assert.equal((await get('/lab/logo')).status, 404);
  });
} finally {
  srv.kill();
}
console.log(falhas ? `\n${falhas} teste(s) falharam` : '\nTodos os testes da versão web passaram');
process.exit(falhas ? 1 : 0);
