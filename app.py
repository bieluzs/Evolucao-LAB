# EVOLUCAO - Laboratorio de Protese Dentaria  (versao Windows)
import os, sys, sqlite3, shutil, threading, subprocess, webbrowser, datetime as dt
from flask import Flask, request, redirect, render_template, abort
from jinja2 import DictLoader

if sys.stdout is None: sys.stdout = open(os.devnull, 'w')
if sys.stderr is None: sys.stderr = open(os.devnull, 'w')
import logging, socket
logging.getLogger('werkzeug').setLevel(logging.ERROR)
BASE = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__))
DB = os.environ.get('EVOLUCAO_DB', os.path.join(BASE, 'evolucao.db'))
PORT = 5173
app = Flask(__name__)

def conn():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c
def rows(sql, a=()):
    c = conn(); r = c.execute(sql, a).fetchall(); c.close(); return r

@app.template_filter('br')
def br(d):
    return f'{d[8:10]}/{d[5:7]}/{d[:4]}' if d else ''
@app.template_filter('money')
def money(v):
    try: return f'{float(str(v).replace(",", ".")):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    except ValueError: return '0,00'

SEL = '''SELECT o.id, o.datae, o.cdent, d.nome dentista, p.paciente, o.datas, o.valor, o.obs,
 trim(coalesce(s.desc1,'')||' '||coalesce(s.desc2,'')) servico
 FROM orders o LEFT JOIN dentists d ON d.id=o.cdent LEFT JOIN patients p ON p.id=o.cpac
 LEFT JOIN order_services s ON s.id=o.id '''

@app.route('/')
def lista():
    q = request.args.get('q', '').strip(); pg = max(int(request.args.get('p', 1)), 1)
    like = f'%{q}%'; num = int(q) if q.isdigit() else -1
    r = rows(SEL + '''WHERE ?='' OR o.id=? OR d.nome LIKE ? OR p.paciente LIKE ? OR s.desc1 LIKE ? OR s.desc2 LIKE ?
        ORDER BY o.id DESC LIMIT 51 OFFSET ?''', (q, num, like, like, like, like, (pg - 1) * 50))
    return render_template('lista.html', r=r[:50], q=q, pg=pg, mais=len(r) > 50)

def form(id=None):
    o = rows(SEL + 'WHERE o.id=?', (id,)) if id else []
    if id and not o: abort(404)
    return render_template('form.html', o=o[0] if o else None,
        dentistas=rows('SELECT id, nome FROM dentists ORDER BY nome'),
        hoje=dt.date.today().isoformat())

@app.route('/pedido/novo')
def novo(): return form()
@app.route('/pedido/<int:id>')
def editar(id): return form(id)

@app.post('/pedido/salvar')
def salvar():
    f = request.form; nome = f['paciente'].strip().upper(); c = conn()
    p = c.execute('SELECT id FROM patients WHERE paciente=?', (nome,)).fetchone()
    pid = p[0] if p else (c.execute('INSERT INTO patients(id,paciente) VALUES((SELECT coalesce(max(id),0)+1 FROM patients),?)', (nome,)).lastrowid if nome else 0)
    oid = int(f['id']) if f.get('id') else c.execute('SELECT coalesce(max(id),0)+1 FROM orders').fetchone()[0]
    vals = (f['datae'] or None, int(f['cdent'] or 0), pid, f['datas'] or None, f['valor'].strip(), f['obs'].strip())
    if f.get('id'):
        c.execute('UPDATE orders SET datae=?,cdent=?,cpac=?,datas=?,valor=?,obs=? WHERE id=?', vals + (oid,))
    else:
        c.execute('INSERT INTO orders(id,datae,cdent,cpac,datas,valor,obs) VALUES(?,?,?,?,?,?,?)', (oid,) + vals)
    c.execute('INSERT OR REPLACE INTO order_services(id,desc1,desc2) VALUES(?,?,?)', (oid, '', f['servico'].strip()))
    c.commit(); c.close()
    return redirect(f'/nota/{oid}')

@app.route('/nota/<int:id>')
def nota(id):
    o = rows(SEL + 'WHERE o.id=?', (id,))
    if not o: abort(404)
    return render_template('nota.html', o=o[0])

@app.route('/api/pacientes')
def api_pac():
    t = request.args.get('q', '').upper()
    if len(t) < 2: return {'r': []}
    return {'r': [x[0] for x in rows('SELECT paciente FROM patients WHERE paciente LIKE ? ORDER BY paciente LIMIT 15', (t + '%',))]}

@app.post('/sair')
def sair():
    threading.Timer(0.3, lambda: os._exit(0)).start(); return 'Programa encerrado. Pode fechar esta janela.'

CSS = '''<style>:root{--c:#0f766e;--bg:#f4f6f8;--t:#1f2933}*{box-sizing:border-box}body{margin:0;font:15px/1.4 "Segoe UI",sans-serif;background:var(--bg);color:var(--t)}
header{background:var(--c);color:#fff;padding:10px 24px;display:flex;align-items:center;gap:16px}header b{font-size:19px;flex:1}header a,header button{color:#fff;background:#ffffff26;border:0;padding:8px 14px;border-radius:6px;text-decoration:none;font:inherit;cursor:pointer}
main{max-width:1100px;margin:20px auto;padding:0 16px}input,select,textarea{font:inherit;padding:9px;border:1px solid #c5ccd3;border-radius:6px;width:100%}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:8px;overflow:hidden}th{background:#e3e9ee;text-align:left}td,th{padding:8px 10px;border-bottom:1px solid #e8ecef}tr:hover td{background:#f0faf8}
.btn{background:var(--c);color:#fff;border:0;padding:10px 18px;border-radius:6px;font:inherit;cursor:pointer;text-decoration:none;display:inline-block}.card{background:#fff;padding:20px;border-radius:8px}
label{display:block;font-weight:600;margin:12px 0 4px}.g{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}</style>'''
BASE_T = '''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Evolução</title>''' + CSS + '''
<header><b>EVOLUÇÃO · Laboratório de Prótese Dentária</b><a href="/">Livro de registro</a><a href="/pedido/novo">+ Novo pedido</a>
<form method=post action=/sair style=margin:0><button>Sair</button></form></header><main>{% block m %}{% endblock %}</main>'''
LISTA = '''{% extends "base.html" %}{% block m %}<form><input name=q value="{{q}}" placeholder="Buscar por nº do registro, dentista, paciente ou serviço…" autofocus></form><br>
<table><tr><th>Nº<th>Entrada<th>Dentista<th>Paciente<th>Serviço<th>Entrega<th>Valor<th></tr>
{% for x in r %}<tr><td>{{x.id}}<td>{{x.datae|br}}<td>{{x.dentista}}<td>{{x.paciente}}<td>{{x.servico[:60]}}<td>{{x.datas|br}}<td>{{x.valor}}
<td><a href="/pedido/{{x.id}}">Abrir</a> · <a href="/nota/{{x.id}}">Nota</a></tr>{% else %}<tr><td colspan=8>Nada encontrado.</tr>{% endfor %}</table><p>
{% if pg>1 %}<a href="?q={{q}}&p={{pg-1}}">← Mais novos</a> {% endif %}Página {{pg}} {% if mais %}<a href="?q={{q}}&p={{pg+1}}">Mais antigos →</a>{% endif %}</p>{% endblock %}'''
FORM = '''{% extends "base.html" %}{% block m %}<form method=post action=/pedido/salvar class=card><h2>{% if o %}Registro nº {{o.id}}{% else %}Novo pedido{% endif %}</h2>
<input type=hidden name=id value="{{o.id if o}}"><div class=g>
<div><label>Data de entrada</label><input type=date name=datae value="{{o.datae if o else hoje}}"></div>
<div><label>Data de entrega</label><input type=date name=datas value="{{o.datas if o and o.datas}}"></div>
<div><label>Dentista</label><select name=cdent required><option value="">—</option>{% for d in dentistas %}<option value="{{d.id|int}}" {{'selected' if o and o.cdent==d.id}}>{{d.nome}}</option>{% endfor %}</select></div>
<div><label>Paciente</label><input name=paciente list=pl autocomplete=off value="{{o.paciente if o and o.paciente}}" required><datalist id=pl></datalist></div></div>
<label>Serviços</label><textarea name=servico rows=3>{{o.servico if o}}</textarea><div class=g>
<div><label>Valor (R$)</label><input name=valor value="{{o.valor if o}}"></div><div><label>Observação</label><input name=obs value="{{o.obs if o}}"></div></div><br>
<button class=btn>Salvar e ver nota</button></form>
<script>const i=document.querySelector('[name=paciente]'),l=document.getElementById('pl');i.oninput=async()=>{if(i.value.length<2)return;
const r=await (await fetch('/api/pacientes?q='+encodeURIComponent(i.value))).json();l.innerHTML=r.r.map(n=>'<option value="'+n.replace(/"/g,'&quot;')+'">').join('')}</script>{% endblock %}'''
NOTA = '''<!doctype html><meta charset=utf-8><title>Nota {{o.id}}</title>''' + CSS + '''<style>@page{size:A4;margin:18mm}.nota{max-width:720px;margin:24px auto;background:#fff;padding:36px 44px;border:2px solid #1f2933}
.nota h1{margin:0;text-align:center;font-size:22px;letter-spacing:1px}.nota h2{text-align:center;margin:4px 0 18px;font-size:16px;border-bottom:2px solid #1f2933;padding-bottom:12px}
.l{display:flex;gap:12px;padding:7px 0;border-bottom:1px dotted #9aa5b1}.l span:first-child{width:200px;font-weight:700}.tot{font-size:18px;font-weight:700;border-top:2px solid #1f2933;margin-top:10px}
.ass{margin-top:44px;display:flex;justify-content:space-between}.ass div{border-top:1px solid #000;padding-top:4px;width:62%}.bar{text-align:center;margin:16px}
@media print{body{background:#fff}.bar{display:none}.nota{border:2px solid #000;margin:0;max-width:none}}</style>
<div class=bar><button class=btn onclick=print()>Imprimir</button> <a class=btn href="/pedido/{{o.id}}">Editar</a> <a class=btn href="/">Voltar</a></div>
<div class=nota><h1>EVOLUÇÃO</h1><h2>Laboratório de Prótese Dentária<br>NOTA DE SERVIÇOS Nº {{o.id}}</h2>
<div class=l><span>Data de entrada</span><span>{{o.datae|br}}</span></div>
<div class=l><span>Dentista</span><span>{{o.cdent|int}} · {{o.dentista}}</span></div>
<div class=l><span>Paciente</span><span>{{o.paciente}}</span></div>
<div class=l><span>Serviços</span><span>{{o.servico}}</span></div>
<div class=l><span>Data de entrega</span><span>{{o.datas|br}}</span></div>
<div class=l><span>Valor do serviço</span><span>R$ {{o.valor|money}}</span></div>
<div class=l><span>Débito anterior</span><span>R$ 0,00</span></div><div class=l><span>Crédito anterior</span><span>R$ 0,00</span></div>
<div class="l tot"><span>VALOR TOTAL A PAGAR</span><span>R$ {{o.valor|money}}</span></div>
<div class=ass><div>Recebido por (ass.)</div><span>Em: ____/____/______</span></div></div>'''
app.jinja_loader = DictLoader({'base.html': BASE_T, 'lista.html': LISTA, 'form.html': FORM, 'nota.html': NOTA})

def backup():
    os.makedirs(os.path.join(BASE, 'backups'), exist_ok=True)
    f = os.path.join(BASE, 'backups', f'evolucao-{dt.date.today()}.db')
    if not os.path.exists(f): shutil.copy(DB, f)

def abrir():
    webbrowser.open(f'http://127.0.0.1:{PORT}')

def ja_aberto():
    with socket.socket() as k: return k.connect_ex(('127.0.0.1', PORT)) == 0

if __name__ == '__main__':
    if ja_aberto(): abrir(); sys.exit()
    if not os.path.exists(DB): print('ERRO: nao achei evolucao.db em', DB); input('Enter para fechar'); sys.exit(1)
    backup(); threading.Timer(1.2, abrir).start(); app.run('127.0.0.1', PORT)
