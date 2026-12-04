# -*- coding: utf-8 -*-
"""
Evolucao Lab - Aplicativo Desktop Windows (Flask + SQLite + ReportLab)
======================================================================
- Salva e le o banco `evolucao.db` na mesma pasta do executavel (.exe).
- Faz backup automatico diario em `backups/evolucao-AAAA-MM-DD.db`.
- Abre como janela de aplicativo (Edge/Chrome --app) ou navegador padrao.
- Gera Notas de Servico tanto para impressao direta (HTML A5/A4) quanto
  em PDF oficial via ReportLab (`/nota/<id>/pdf`).
"""

from __future__ import annotations

import datetime as dt
import io
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file

# ---------------------------------------------------------------------------
# Caminhos: quando compilado pelo PyInstaller, `sys.executable` aponta para
# o `.exe` e `sys._MEIPASS` guarda os templates embutidos.
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    TEMPLATE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) / "templates"
else:
    APP_DIR = Path(__file__).resolve().parent
    TEMPLATE_DIR = APP_DIR / "templates"

DB_PATH = APP_DIR / "evolucao.db"
BACKUP_DIR = APP_DIR / "backups"

app = Flask(__name__, template_folder=str(TEMPLATE_DIR))


# ---------------------------------------------------------------------------
# Utilidades de banco e formatacao
# ---------------------------------------------------------------------------
def ensure_daily_backup() -> None:
    if not DB_PATH.exists():
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    today_file = BACKUP_DIR / f"evolucao-{dt.date.today().isoformat()}.db"
    if not today_file.exists():
        try:
            shutil.copy2(DB_PATH, today_file)
        except OSError:
            pass


def conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def rows(sql: str, params: tuple = ()) -> list[dict]:
    c = conn()
    try:
        return [dict(r) for r in c.execute(sql, params).fetchall()]
    finally:
        c.close()


def parse_valor(v) -> float:
    s = str(v or "").strip()
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


@app.template_filter("br")
def br_filter(d) -> str:
    if not d:
        return ""
    s = str(d)
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[0:4]}"
    return s


@app.template_filter("money")
def money_filter(v) -> str:
    n = float(v) if isinstance(v, (int, float)) else parse_valor(v)
    return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@app.template_filter("hora")
def hora_filter(v) -> str:
    try:
        n = float(v or 0)
    except (TypeError, ValueError):
        return ""
    if not n:
        return ""
    return f"{n:05.2f}".replace(".", ":")


@app.template_filter("intfmt")
def intfmt_filter(v) -> str:
    try:
        return f"{int(v or 0):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


# Query principal do Livro de Registro.
# IMPORTANTE: usa COALESCE(NULLIF(CAST(o.codser AS INT), 0), o.id) para nao perder
# pedidos que reaproveitam servicos de outro registro (ex.: #10913 -> #10911).
SEL_ORDER = """
SELECT
    o.id,
    o.datae,
    CAST(COALESCE(o.cdent, 0) AS INT) AS cdent,
    COALESCE(d.nome, '') AS dentista,
    CAST(COALESCE(o.cpac, 0) AS INT) AS cpac,
    COALESCE(p.paciente, '') AS paciente,
    CAST(COALESCE(NULLIF(o.codser, 0), o.id) AS INT) AS codser,
    COALESCE(s.desc1, '') AS desc1,
    COALESCE(s.desc2, '') AS desc2,
    TRIM(COALESCE(s.desc1, '') || ' ' || COALESCE(s.desc2, '')) AS servico,
    CAST(COALESCE(o.scor, 0) AS INT) AS scor,
    COALESCE(c4.cor, '') AS cor,
    CAST(COALESCE(o.canta, 0) AS INT) AS canta,
    COALESCE(c5.anta, '') AS antagonico,
    CAST(COALESCE(o.ccera, 0) AS INT) AS ccera,
    COALESCE(c6.cera, '') AS cera,
    CAST(COALESCE(o.cmetal, 0) AS INT) AS cmetal,
    COALESCE(c7.desc, '') AS metal,
    o.datas,
    COALESCE(o.valor, '') AS valor,
    COALESCE(o.obs, '') AS obs
FROM orders o
LEFT JOIN dentists d ON d.id = CAST(o.cdent AS INT)
LEFT JOIN patients p ON p.id = CAST(o.cpac AS INT)
LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(CAST(o.codser AS INT), 0), o.id)
LEFT JOIN colors c4 ON c4.id = CAST(o.scor AS INT)
LEFT JOIN antagonists c5 ON c5.id = CAST(o.canta AS INT)
LEFT JOIN waxes c6 ON c6.id = CAST(o.ccera AS INT)
LEFT JOIN metals c7 ON c7.id = CAST(o.cmetal AS INT)
"""


def enrich_order(o: dict) -> dict:
    obs_up = (o.get("obs") or "").strip().upper()
    o["pendente"] = (not o.get("datas")) or ("ANDAMENTO" in obs_up) or ("PENDENTE" in obs_up)
    return o


# ---------------------------------------------------------------------------
# Rotas: Livro de Registro e Pedidos
# ---------------------------------------------------------------------------
@app.route("/")
def lista():
    q = request.args.get("q", "").strip()
    cdent = request.args.get("dentista", type=int) or 0
    status = request.args.get("status", "todos")
    if status not in ("todos", "pendentes", "entregues"):
        status = "todos"
    pg = max(request.args.get("p", 1, type=int), 1)
    page_size = 40
    offset = (pg - 1) * page_size

    where = ["1=1"]
    params: list = []

    if cdent:
        where.append("CAST(o.cdent AS INT) = ?")
        params.append(cdent)

    if status == "pendentes":
        where.append("(o.datas IS NULL OR o.datas = '' OR UPPER(COALESCE(o.obs,'')) LIKE '%ANDAMENTO%' OR UPPER(COALESCE(o.obs,'')) LIKE '%PENDENTE%')")
    elif status == "entregues":
        where.append("(o.datas IS NOT NULL AND o.datas != '' AND UPPER(COALESCE(o.obs,'')) NOT LIKE '%ANDAMENTO%' AND UPPER(COALESCE(o.obs,'')) NOT LIKE '%PENDENTE%')")

    if q:
        like = f"%{q}%"
        num = int(q) if q.isdigit() else -1
        where.append(
            "(o.id = ? OR CAST(o.codser AS INT) = ? OR d.nome LIKE ? OR p.paciente LIKE ? "
            "OR s.desc1 LIKE ? OR s.desc2 LIKE ? OR c4.cor LIKE ? OR c7.desc LIKE ? OR o.obs LIKE ?)"
        )
        params.extend([num, num, like, like, like, like, like, like, like])

    where_sql = " WHERE " + " AND ".join(where)
    c = conn()
    try:
        total = c.execute(
            "SELECT COUNT(*) FROM orders o "
            "LEFT JOIN dentists d ON d.id = CAST(o.cdent AS INT) "
            "LEFT JOIN patients p ON p.id = CAST(o.cpac AS INT) "
            "LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(CAST(o.codser AS INT), 0), o.id) "
            "LEFT JOIN colors c4 ON c4.id = CAST(o.scor AS INT) "
            "LEFT JOIN metals c7 ON c7.id = CAST(o.cmetal AS INT) "
            + where_sql,
            tuple(params),
        ).fetchone()[0]

        items = [
            enrich_order(dict(r))
            for r in c.execute(
                SEL_ORDER + where_sql + " ORDER BY o.id DESC LIMIT ? OFFSET ?",
                tuple(params) + (page_size + 1, offset),
            ).fetchall()
        ]
        stats = {
            "totalPedidos": c.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "ultimoRegistro": c.execute("SELECT COALESCE(MAX(id), 0) FROM orders").fetchone()[0],
            "pendentesEntrega": c.execute("SELECT COUNT(*) FROM orders WHERE datas IS NULL OR datas = ''").fetchone()[0],
            "dentistasAtivos": c.execute("SELECT COUNT(*) FROM dentists").fetchone()[0],
            "pacientesTotal": c.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
        }
        dentistas = [dict(r) for r in c.execute("SELECT id, nome FROM dentists ORDER BY nome").fetchall()]
    finally:
        c.close()

    return render_template(
        "lista.html",
        nav="pedidos",
        breadcrumb="Livro de Registro",
        page_title="Livro de Registro — Evolução Lab",
        r=items[:page_size],
        mais=len(items) > page_size,
        total=total,
        q=q,
        cdent=cdent,
        status=status,
        pg=pg,
        stats=stats,
        dentistas=dentistas,
    )


def render_order_form(oid: int | None = None):
    o = None
    if oid is not None:
        res = rows(SEL_ORDER + " WHERE o.id = ?", (oid,))
        if not res:
            abort(404)
        o = enrich_order(res[0])

    return render_template(
        "form.html",
        nav="pedidos" if o else "novo",
        breadcrumb=f"Livro de Registro / Registro #{o['id']}" if o else "Livro de Registro / Novo Pedido",
        page_title=f"Registro nº {o['id']} — Evolução Lab" if o else "Novo Pedido — Evolução Lab",
        o=o,
        hoje=dt.date.today().isoformat(),
        dentistas=rows("SELECT id, nome FROM dentists ORDER BY nome"),
        cores=rows("SELECT id, cor FROM colors ORDER BY id"),
        antagonicos=rows("SELECT id, anta FROM antagonists ORDER BY id"),
        ceras=rows("SELECT id, cera FROM waxes ORDER BY id"),
        metais=rows("SELECT id, desc FROM metals ORDER BY id"),
    )


@app.route("/pedido/novo")
def novo_pedido():
    return render_order_form(None)


@app.route("/pedido/<int:oid>")
def editar_pedido(oid: int):
    return render_order_form(oid)


@app.post("/pedido/salvar")
def salvar_pedido():
    f = request.form
    nome = (f.get("paciente") or "").strip().upper()
    c = conn()
    try:
        pid = 0
        if nome:
            p = c.execute("SELECT id FROM patients WHERE UPPER(paciente) = ?", (nome,)).fetchone()
            if p:
                pid = p[0]
            else:
                pid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM patients").fetchone()[0]
                c.execute("INSERT INTO patients(id, paciente) VALUES(?, ?)", (pid, nome))

        raw_id = (f.get("id") or "").strip()
        is_edit = raw_id.isdigit()
        oid = int(raw_id) if is_edit else c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders").fetchone()[0]

        desc1 = (f.get("desc1") or "").strip()
        desc2 = (f.get("desc2") or "").strip()
        if not desc1 and not desc2 and f.get("servico"):
            full = f.get("servico", "").strip()
            desc1, desc2 = (full[:50].strip(), full[50:].strip()) if len(full) > 50 else (full, "")

        cdent = int(f.get("cdent") or 0)
        scor = int(f.get("scor") or 0)
        canta = int(f.get("canta") or 0)
        ccera = int(f.get("ccera") or 0)
        cmetal = int(f.get("cmetal") or 0)
        datae = (f.get("datae") or "").strip() or None
        datas = (f.get("datas") or "").strip() or None
        valor = (f.get("valor") or "").strip()
        obs = (f.get("obs") or "").strip()

        if is_edit:
            c.execute(
                """
                UPDATE orders
                SET datae=?, cdent=?, cpac=?, codser=?, scor=?, canta=?, ccera=?, cmetal=?, datas=?, valor=?, obs=?
                WHERE id=?
                """,
                (datae, cdent, pid, oid, scor, canta, ccera, cmetal, datas, valor, obs, oid),
            )
        else:
            c.execute(
                """
                INSERT INTO orders(id, datae, cdent, ndent, cpac, npac, codser, desc1, desc2, scor, ncor, canta, nanta, ccera, ncera, cmetal, nmetal, datas, valor, obs)
                VALUES(?, ?, ?, '', ?, '', ?, '', '', ?, '', ?, '', ?, '', ?, '', ?, ?, ?)
                """,
                (oid, datae, cdent, pid, oid, scor, canta, ccera, cmetal, datas, valor, obs),
            )

        c.execute("INSERT OR REPLACE INTO order_services(id, desc1, desc2) VALUES(?, ?, ?)", (oid, desc1, desc2))
        c.commit()
    finally:
        c.close()

    if f.get("acao") == "lista":
        return redirect("/")
    return redirect(f"/nota/{oid}")


# ---------------------------------------------------------------------------
# Rotas: Nota de Servico (HTML + PDF ReportLab)
# ---------------------------------------------------------------------------
@app.route("/nota/<int:oid>")
def nota(oid: int):
    res = rows(SEL_ORDER + " WHERE o.id = ?", (oid,))
    if not res:
        abort(404)
    o = enrich_order(res[0])
    debito = parse_valor(request.args.get("debito", "0"))
    credito = parse_valor(request.args.get("credito", "0"))
    formato = "a4" if request.args.get("formato") == "a4" else "a5"
    mostrar_specs = request.args.get("specs") == "1"
    return render_template(
        "nota.html",
        o=o,
        debito=debito,
        credito=credito,
        val_serv=parse_valor(o.get("valor")),
        formato=formato,
        mostrar_specs=mostrar_specs,
    )


@app.route("/nota/<int:oid>/pdf")
def nota_pdf(oid: int):
    from reportlab.lib.pagesizes import A4, A5
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    res = rows(SEL_ORDER + " WHERE o.id = ?", (oid,))
    if not res:
        abort(404)
    o = res[0]
    debito = parse_valor(request.args.get("debito", "0"))
    credito = parse_valor(request.args.get("credito", "0"))
    val_serv = parse_valor(o.get("valor"))
    total = val_serv + debito - credito
    formato = request.args.get("formato", "a5")
    page_size = A4 if formato == "a4" else A5
    w, h = page_size

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=page_size)
    pdf.setTitle(f"Nota de Servicos No {oid}")

    margin = 14 * mm
    y = h - margin

    pdf.setLineWidth(1.2)
    pdf.rect(margin, margin, w - 2 * margin, h - 2 * margin)

    y -= 9 * mm
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawCentredString(w / 2, y, "EVOLUCAO - Laboratorio de Protese Dentaria")
    y -= 4.5 * mm
    pdf.setFont("Helvetica", 8.5)
    pdf.drawCentredString(w / 2, y, "Rua Franca, 110 - Centro - Andradas/MG")
    y -= 6 * mm
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawCentredString(w / 2, y, f"NOTA DE SERVICOS - No {oid}")

    y -= 4 * mm
    pdf.line(margin, y, w - margin, y)

    def draw_line(label: str, value: str):
        nonlocal y
        y -= 7.5 * mm
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(margin + 5 * mm, y, label)
        pdf.setFont("Helvetica", 9.5)
        pdf.drawString(margin + 50 * mm, y, (value or "-")[:62])

    draw_line("DATA DE ENTRADA:", br_filter(o.get("datae")) or "-")
    draw_line("DENTISTA:", f"{o.get('cdent', '')}  {o.get('dentista', '')}".strip())
    draw_line("PACIENTE:", f"{o.get('cpac', '')}  {o.get('paciente', '')}".strip())
    draw_line("SERVICOS:", f"{o.get('codser', '')}  {o.get('desc1') or o.get('servico', '')}".strip())
    if o.get("desc2"):
        y -= 5 * mm
        pdf.setFont("Helvetica", 9.5)
        pdf.drawString(margin + 50 * mm, y, o["desc2"][:62])

    y -= 6 * mm
    pdf.line(margin, y, w - margin, y)

    y -= 7 * mm
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(margin + 5 * mm, y, f"DATA ENTREGA: {br_filter(o.get('datas')) or '-'}")
    pdf.drawRightString(w - margin - 5 * mm, y, f"VALOR DO SERVICO: R$ {money_filter(val_serv)}")

    y -= 6 * mm
    pdf.setFont("Helvetica", 9)
    pdf.drawString(margin + 5 * mm, y, f"DEBITO ANTERIOR: R$ {money_filter(debito)}")
    pdf.drawRightString(w - margin - 5 * mm, y, f"CREDITO ANTERIOR: R$ {money_filter(credito)}")

    y -= 8 * mm
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawRightString(w - margin - 5 * mm, y, f"VALOR TOTAL A PAGAR: R$ {money_filter(total)}")

    y_sig = margin + 12 * mm
    pdf.setFont("Helvetica", 8.5)
    pdf.line(margin + 5 * mm, y_sig + 4 * mm, w - margin - 45 * mm, y_sig + 4 * mm)
    pdf.drawString(margin + 5 * mm, y_sig, "RECEBIDO POR (ASS.):")
    pdf.drawRightString(w - margin - 5 * mm, y_sig, "EM: ____/____/______")

    pdf.showPage()
    pdf.save()
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", download_name=f"nota_{oid}.pdf")


# ---------------------------------------------------------------------------
# Rotas: Dentistas e Relatorio por Cliente
# ---------------------------------------------------------------------------
@app.route("/dentistas")
def dentistas():
    q = request.args.get("q", "").strip()
    editar = request.args.get("editar", type=int) or 0
    edit_dentist = None
    if editar:
        res = rows("SELECT * FROM dentists WHERE id = ?", (editar,))
        edit_dentist = res[0] if res else None

    sql = """
    SELECT d.*,
           COUNT(o.id) AS totalPedidos,
           MAX(COALESCE(NULLIF(o.datas,''), o.datae)) AS ultimoPedido
    FROM dentists d
    LEFT JOIN orders o ON CAST(o.cdent AS INT) = d.id
    """
    params: list = []
    if q:
        num = int(q) if q.isdigit() else -1
        like = f"%{q}%"
        sql += " WHERE d.id = ? OR d.nome LIKE ? OR d.cid LIKE ? OR d.fone LIKE ? OR d.coml LIKE ?"
        params.extend([num, like, like, like, like])
    sql += " GROUP BY d.id ORDER BY d.nome"

    items = rows(sql, tuple(params))
    # Calcula totalValor em Python para lidar com formatos "1200", "1.200,00" etc.
    totals_map: dict[int, float] = {}
    for o in rows("SELECT CAST(cdent AS INT) AS cdent, valor FROM orders"):
        totals_map[o["cdent"]] = totals_map.get(o["cdent"], 0.0) + parse_valor(o["valor"])
    for item in items:
        item["totalValor"] = totals_map.get(item["id"], 0.0)

    return render_template(
        "dentistas.html",
        nav="dentistas",
        breadcrumb="Dentistas e Clientes",
        page_title="Dentistas — Evolução Lab",
        q=q,
        dentistas=items,
        editDentist=edit_dentist,
    )


@app.post("/dentistas/salvar")
def salvar_dentista():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    c = conn()
    try:
        did = int(raw_id) if raw_id.isdigit() else c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM dentists").fetchone()[0]
        vals = (
            (f.get("data1") or "").strip(),
            (f.get("data2") or "").strip(),
            (f.get("nome") or "").strip().upper(),
            (f.get("end") or "").strip().upper(),
            (f.get("bairro") or "").strip().upper(),
            (f.get("cep1") or "").strip(),
            (f.get("cep2") or "").strip(),
            (f.get("cid") or "").strip().upper(),
            (f.get("uf") or "").strip().upper(),
            (f.get("fone") or "").strip(),
            (f.get("coml") or "").strip(),
            (f.get("endcob") or "").strip().upper(),
        )
        if raw_id.isdigit():
            c.execute(
                "UPDATE dentists SET data1=?,data2=?,nome=?,end=?,bairro=?,cep1=?,cep2=?,cid=?,uf=?,fone=?,coml=?,endcob=? WHERE id=?",
                vals + (did,),
            )
        else:
            c.execute(
                "INSERT INTO dentists(id,data1,data2,nome,end,bairro,cep1,cep2,cid,uf,fone,coml,endcob) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (did,) + vals,
            )
        c.commit()
    finally:
        c.close()
    return redirect("/dentistas")


@app.route("/dentistas/<int:did>/relatorio")
def dentista_relatorio(did: int):
    res = rows("SELECT * FROM dentists WHERE id = ?", (did,))
    if not res:
        abort(404)
    dentist = res[0]
    orders = [enrich_order(x) for x in rows(SEL_ORDER + " WHERE CAST(o.cdent AS INT) = ? ORDER BY o.id DESC", (did,))]
    total_valor = sum(parse_valor(o.get("valor")) for o in orders)
    return render_template(
        "dentista_relatorio.html",
        nav="dentistas",
        breadcrumb=f"Dentistas / {dentist['nome']}",
        page_title=f"Serviços · {dentist['nome']} — Evolução Lab",
        dentist=dentist,
        orders=orders,
        totalValor=total_valor,
    )


# ---------------------------------------------------------------------------
# Rotas: Pacientes
# ---------------------------------------------------------------------------
@app.route("/pacientes")
def pacientes():
    q = request.args.get("q", "").strip()
    editar = request.args.get("editar", type=int) or 0
    edit_patient = None
    if editar:
        res = rows("SELECT id, paciente FROM patients WHERE id = ?", (editar,))
        edit_patient = res[0] if res else None

    pg = max(request.args.get("p", 1, type=int), 1)
    page_size = 50
    offset = (pg - 1) * page_size

    where = ""
    params: list = []
    if q:
        num = int(q) if q.isdigit() else -1
        where = " WHERE p.id = ? OR p.paciente LIKE ?"
        params = [num, f"%{q}%"]

    c = conn()
    try:
        total = c.execute("SELECT COUNT(*) FROM patients p" + where, tuple(params)).fetchone()[0]
        items = [
            dict(r)
            for r in c.execute(
                "SELECT p.id, p.paciente, COUNT(o.id) AS totalPedidos, "
                "MAX(COALESCE(NULLIF(o.datas,''), o.datae)) AS ultimoPedido "
                "FROM patients p LEFT JOIN orders o ON CAST(o.cpac AS INT) = p.id "
                + where
                + " GROUP BY p.id ORDER BY p.id DESC LIMIT ? OFFSET ?",
                tuple(params) + (page_size, offset),
            ).fetchall()
        ]
    finally:
        c.close()

    return render_template(
        "pacientes.html",
        nav="pacientes",
        breadcrumb="Pacientes",
        page_title="Pacientes — Evolução Lab",
        q=q,
        pg=pg,
        rows=items,
        total=total,
        mais=(offset + page_size) < total,
        editPatient=edit_patient,
    )


@app.post("/pacientes/salvar")
def salvar_paciente():
    f = request.form
    nome = (f.get("paciente") or "").strip().upper()
    raw_id = (f.get("id") or "").strip()
    if nome:
        c = conn()
        try:
            if raw_id.isdigit():
                c.execute("UPDATE patients SET paciente = ? WHERE id = ?", (nome, int(raw_id)))
            else:
                pid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM patients").fetchone()[0]
                c.execute("INSERT INTO patients(id, paciente) VALUES(?, ?)", (pid, nome))
            c.commit()
        finally:
            c.close()
    return redirect("/pacientes")


# ---------------------------------------------------------------------------
# Rotas: Tabelas Tecnicas
# ---------------------------------------------------------------------------
@app.route("/tabelas")
def tabelas():
    lookups = {
        "colors": rows("SELECT id, cor FROM colors ORDER BY id"),
        "metals": rows("SELECT id, desc FROM metals ORDER BY id"),
        "paymentMethods": rows("SELECT id, desc FROM e10_misc ORDER BY id"),
        "antagonists": rows("SELECT id, anta FROM antagonists ORDER BY id"),
        "waxes": rows("SELECT id, cera FROM waxes ORDER BY id"),
    }
    return render_template(
        "tabelas.html",
        nav="tabelas",
        breadcrumb="Tabelas Técnicas",
        page_title="Tabelas Técnicas — Evolução Lab",
        lookups=lookups,
    )


@app.post("/tabelas/adicionar")
def adicionar_tabela():
    tipo = request.form.get("tipo")
    nome = (request.form.get("nome") or "").strip().upper()
    if nome and tipo in ("cor", "metal", "forma"):
        table, col = {
            "cor": ("colors", "cor"),
            "metal": ("metals", "desc"),
            "forma": ("e10_misc", "desc"),
        }[tipo]
        c = conn()
        try:
            nid = c.execute(f"SELECT COALESCE(MAX(id), 0) + 1 FROM {table}").fetchone()[0]
            c.execute(f"INSERT INTO {table}(id, {col}) VALUES(?, ?)", (nid, nome))
            c.commit()
        finally:
            c.close()
    return redirect("/tabelas")


# ---------------------------------------------------------------------------
# Rotas: Financeiro (Contas a Receber + Livro Caixa)
# ---------------------------------------------------------------------------
@app.route("/financeiro")
def financeiro():
    tab = "caixa" if request.args.get("tab") == "caixa" else "receber"
    rec_filter = request.args.get("f", "todos")
    if rec_filter not in ("todos", "abertos", "pagos"):
        rec_filter = "todos"
    cod_filter = request.args.get("cod", 0, type=int) or 0

    rec_sql = """
    SELECT r.*, COALESCE(d.nome, '') AS cliente, COALESCE(m.desc, '') AS forma
    FROM receivables r
    LEFT JOIN dentists d ON d.id = CAST(r.ccli AS INT)
    LEFT JOIN e10_misc m ON m.id = CAST(r.cfor AS INT)
    """
    if rec_filter == "abertos":
        rec_sql += " WHERE r.datapg IS NULL OR r.datapg = ''"
    elif rec_filter == "pagos":
        rec_sql += " WHERE r.datapg IS NOT NULL AND r.datapg != ''"
    rec_sql += " ORDER BY r.id DESC"
    receivables = rows(rec_sql)

    all_ledger = rows("SELECT * FROM ledger ORDER BY id DESC")
    total_entradas = sum(float(x.get("valor") or 0) for x in all_ledger if int(x.get("cod") or 1) == 1)
    total_saidas = sum(float(x.get("valor") or 0) for x in all_ledger if int(x.get("cod") or 1) == 2)
    entries = [x for x in all_ledger if not cod_filter or int(x.get("cod") or 1) == cod_filter]

    return render_template(
        "financeiro.html",
        nav="financeiro",
        breadcrumb="Financeiro / Livro Caixa" if tab == "caixa" else "Financeiro / Contas a Receber",
        page_title="Financeiro — Evolução Lab",
        tab=tab,
        recFilter=rec_filter,
        codFilter=cod_filter,
        hoje=dt.date.today().isoformat(),
        receivables=receivables,
        ledger={
            "entries": entries,
            "totalEntradas": total_entradas,
            "totalSaidas": total_saidas,
            "saldo": total_entradas - total_saidas,
        },
        dentistas=rows("SELECT id, nome FROM dentists ORDER BY nome"),
        formas=rows("SELECT id, desc FROM e10_misc ORDER BY id"),
    )


@app.post("/financeiro/receber/salvar")
def salvar_receber():
    f = request.form
    vv = parse_valor(f.get("valorv"))
    vj = parse_valor(f.get("valorj"))
    vt = vv + vj
    vd = parse_valor(f.get("valord"))
    vl = vt - vd
    c = conn()
    try:
        rid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM receivables").fetchone()[0]
        c.execute(
            "INSERT INTO receivables(id,data,ccli,ncli,cfor,nfor,venc,valorv,valorj,valort,valord,valorl,datapg,ref) "
            "VALUES(?,?,?,'',?,'',?,?,?,?,?,?,?,?)",
            (
                rid,
                (f.get("data") or "").strip() or dt.date.today().isoformat(),
                int(f.get("ccli") or 0),
                int(f.get("cfor") or 0),
                (f.get("venc") or "").strip() or None,
                f"{vv:.2f}",
                f"{vj:.2f}",
                f"{vt:.2f}",
                f"{vd:.2f}",
                f"{vl:.2f}",
                (f.get("datapg") or "").strip() or None,
                (f.get("ref") or "").strip().upper(),
            ),
        )
        c.commit()
    finally:
        c.close()
    return redirect("/financeiro?tab=receber")


@app.post("/financeiro/receber/<int:rid>/baixar")
def baixar_receber(rid: int):
    c = conn()
    try:
        c.execute("UPDATE receivables SET datapg = ? WHERE id = ?", (dt.date.today().isoformat(), rid))
        c.commit()
    finally:
        c.close()
    return redirect("/financeiro?tab=receber")


@app.post("/financeiro/caixa/salvar")
def salvar_caixa():
    f = request.form
    c = conn()
    try:
        lid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM ledger").fetchone()[0]
        c.execute(
            "INSERT INTO ledger(id,data,desc1,desc2,valor,cod) VALUES(?,?,?,?,?,?)",
            (
                lid,
                (f.get("data") or "").strip() or dt.date.today().isoformat(),
                (f.get("desc1") or "").strip().upper(),
                (f.get("desc2") or "").strip().upper(),
                parse_valor(f.get("valor")),
                2 if int(f.get("cod") or 1) == 2 else 1,
            ),
        )
        c.commit()
    finally:
        c.close()
    return redirect("/financeiro?tab=caixa")


# ---------------------------------------------------------------------------
# Rotas: Agenda, Telefones e Queima de Ceramica
# ---------------------------------------------------------------------------
@app.route("/agenda")
def agenda():
    q = request.args.get("q", "").strip()
    tab = request.args.get("tab", "agenda")
    if tab not in ("agenda", "telefones", "ceramica"):
        tab = "agenda"
    editar = request.args.get("editar", type=int) or 0
    edit_contact = None
    if editar:
        res = rows("SELECT * FROM contacts WHERE id = ?", (editar,))
        edit_contact = res[0] if res else None

    contacts_sql = "SELECT * FROM contacts"
    c_params: list = []
    if q:
        like = f"%{q}%"
        contacts_sql += " WHERE nome LIKE ? OR cid LIKE ? OR foner LIKE ? OR fonec LIKE ? OR fonece LIKE ? OR obs LIKE ?"
        c_params = [like, like, like, like, like, like]
    contacts_sql += " ORDER BY nome"

    ceramics = rows(
        """
        SELECT e.*, COALESCE(d.nome,'') AS dentista, COALESCE(p.paciente,'') AS paciente, COALESCE(c4.cor,'') AS cor
        FROM e23_misc e
        LEFT JOIN dentists d ON d.id = CAST(e.cdent AS INT)
        LEFT JOIN patients p ON p.id = CAST(e.cpac AS INT)
        LEFT JOIN colors c4 ON c4.id = CAST(e.ccor AS INT)
        ORDER BY e.id DESC
        """
    )

    return render_template(
        "agenda.html",
        nav="agenda",
        breadcrumb={
            "agenda": "Agenda e Fones / Compromissos",
            "telefones": "Agenda e Fones / Telefones",
            "ceramica": "Agenda e Fones / Queima de Cerâmica",
        }[tab],
        page_title="Agenda e Telefones — Evolução Lab",
        tab=tab,
        q=q,
        hoje=dt.date.today().isoformat(),
        agenda=rows("SELECT * FROM agenda ORDER BY id DESC"),
        contacts=rows(contacts_sql, tuple(c_params)),
        editContact=edit_contact,
        ceramics=ceramics,
        dentistas=rows("SELECT id, nome FROM dentists ORDER BY nome"),
        cores=rows("SELECT id, cor FROM colors ORDER BY id"),
    )


@app.post("/agenda/salvar")
def salvar_agenda():
    f = request.form
    hora_raw = (f.get("hora") or "0").replace(":", ".")
    try:
        hora = float(hora_raw)
    except ValueError:
        hora = 0.0
    c = conn()
    try:
        aid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM agenda").fetchone()[0]
        c.execute(
            "INSERT INTO agenda(id,data,hora,desc1,desc2,desc3) VALUES(?,?,?,?,?,?)",
            (
                aid,
                (f.get("data") or "").strip() or dt.date.today().isoformat(),
                hora,
                (f.get("desc1") or "").strip().upper(),
                (f.get("desc2") or "").strip().upper(),
                (f.get("desc3") or "").strip().upper(),
            ),
        )
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=agenda")


@app.post("/agenda/<int:aid>/excluir")
def excluir_agenda(aid: int):
    c = conn()
    try:
        c.execute("DELETE FROM agenda WHERE id = ?", (aid,))
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=agenda")


@app.post("/agenda/contato/salvar")
def salvar_contato():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    c = conn()
    try:
        cid = int(raw_id) if raw_id.isdigit() else c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM contacts").fetchone()[0]
        vals = (
            (f.get("nome") or "").strip().upper(),
            (f.get("end") or "").strip().upper(),
            (f.get("bairro") or "").strip().upper(),
            (f.get("cep1") or "").strip(),
            (f.get("cep2") or "").strip(),
            (f.get("cid") or "").strip().upper(),
            (f.get("uf") or "").strip().upper(),
            (f.get("foner") or "").strip(),
            (f.get("fonec") or "").strip(),
            (f.get("fonece") or "").strip(),
            (f.get("fonerc") or "").strip(),
            (f.get("obs") or "").strip().upper(),
        )
        if raw_id.isdigit():
            c.execute(
                "UPDATE contacts SET nome=?,end=?,bairro=?,cep1=?,cep2=?,cid=?,uf=?,foner=?,fonec=?,fonece=?,fonerc=?,obs=? WHERE id=?",
                vals + (cid,),
            )
        else:
            c.execute(
                "INSERT INTO contacts(id,nome,end,bairro,cep1,cep2,cid,uf,foner,fonec,fonece,fonerc,obs) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (cid,) + vals,
            )
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=telefones")


@app.post("/agenda/ceramica/salvar")
def salvar_ceramica():
    f = request.form
    pac_nome = (f.get("paciente") or "").strip().upper()
    c = conn()
    try:
        cpac = 0
        if pac_nome:
            p = c.execute("SELECT id FROM patients WHERE UPPER(paciente) = ?", (pac_nome,)).fetchone()
            if p:
                cpac = p[0]
        eid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM e23_misc").fetchone()[0]
        c.execute(
            "INSERT INTO e23_misc(id,reg,cdent,ndent,npac,cpac,ccor,ncor,desc1,desc2,desc3,desc4) "
            "VALUES(?,?,?,'','',?,?,'',?,?,?,?)",
            (
                eid,
                int(f.get("reg") or 0),
                int(f.get("cdent") or 0),
                cpac,
                int(f.get("ccor") or 0),
                (f.get("desc1") or "").strip().upper(),
                (f.get("desc2") or "").strip().upper(),
                (f.get("desc3") or "").strip().upper(),
                (f.get("desc4") or "").strip().upper(),
            ),
        )
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=ceramica")


# ---------------------------------------------------------------------------
# API e Encerramento
# ---------------------------------------------------------------------------
@app.route("/api/pacientes")
def api_pacientes():
    t = request.args.get("q", "").strip().upper()
    if len(t) < 2:
        return jsonify({"r": []})
    items = rows(
        "SELECT paciente FROM patients WHERE UPPER(paciente) LIKE ? ORDER BY paciente LIMIT 15",
        (f"%{t}%",),
    )
    return jsonify({"r": [x["paciente"] for x in items]})


@app.post("/sair")
def sair():
    threading.Timer(0.4, lambda: os._exit(0)).start()
    return render_template(
        "sair.html",
        nav="",
        breadcrumb="Sessão Encerrada",
        page_title="Programa encerrado — Evolução Lab",
    )


def pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", 5055)) != 0:
            return 5055
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def open_app_window(url: str) -> None:
    if sys.platform.startswith("win"):
        for browser in (
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        ):
            if os.path.exists(browser):
                try:
                    subprocess.Popen([browser, f"--app={url}"])
                    return
                except OSError:
                    pass
    webbrowser.open(url)


if __name__ == "__main__":
    ensure_daily_backup()
    port = pick_port()
    url = f"http://127.0.0.1:{port}/"
    threading.Timer(0.8, lambda: open_app_window(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
