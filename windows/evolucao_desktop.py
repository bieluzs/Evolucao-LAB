# -*- coding: utf-8 -*-
"""
Evolucao Lab - Aplicativo Desktop Windows (Flask + SQLite + ReportLab)
======================================================================
- Salva e le o banco `evolucao.db` na mesma pasta do executavel (.exe).
- Faz migracoes automaticas de colunas (peso_grama, peso_peca, ativo) sem apagar dados.
- Faz backup automatico diario em `backups/evolucao-AAAA-MM-DD.db`.
- Abre como janela de aplicativo (Edge/Chrome --app) ou navegador padrao.
- Gera Notas de Servico em 2 Vias na mesma folha A4 (padrao), A5 ou A4 inteira,
  tanto em HTML para impressao quanto em PDF oficial via ReportLab (`/nota/<id>/pdf`).
"""

from __future__ import annotations

import datetime as dt
import io
import os
import re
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

DEFAULT_ACTIVE_METAL_IDS = (1, 2, 3, 4, 6)


# ---------------------------------------------------------------------------
# Utilidades de banco, migracao e formatacao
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


def ensure_schema() -> None:
    """Garante colunas extras e filtro padrao de metais sem perder dados existentes."""
    if not DB_PATH.exists():
        return
    c = conn()
    try:
        c.execute(
            "CREATE TABLE IF NOT EXISTS evolucao_meta (chave TEXT PRIMARY KEY, valor TEXT)"
        )

        order_cols = {r[1] for r in c.execute("PRAGMA table_info(orders)").fetchall()}
        if "peso_grama" not in order_cols:
            c.execute("ALTER TABLE orders ADD COLUMN peso_grama TEXT DEFAULT ''")
        if "peso_peca" not in order_cols:
            c.execute("ALTER TABLE orders ADD COLUMN peso_peca TEXT DEFAULT ''")

        for tbl in ("colors", "metals", "e10_misc"):
            cols = {r[1] for r in c.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if "ativo" not in cols:
                c.execute(f"ALTER TABLE {tbl} ADD COLUMN ativo INTEGER DEFAULT 1")

        flag = c.execute(
            "SELECT valor FROM evolucao_meta WHERE chave = 'metals_default_filtered_v1'"
        ).fetchone()
        if not flag:
            placeholders = ",".join("?" for _ in DEFAULT_ACTIVE_METAL_IDS)
            c.execute(
                f"UPDATE metals SET ativo = CASE WHEN id IN ({placeholders}) THEN 1 ELSE 0 END",
                DEFAULT_ACTIVE_METAL_IDS,
            )
            c.execute(
                "INSERT OR REPLACE INTO evolucao_meta(chave, valor) VALUES('metals_default_filtered_v1', '1')"
            )

        c.commit()
    finally:
        c.close()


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


def normalize_antagonist_id(raw_id: int) -> int:
    return 1 if raw_id == 3 else raw_id


def normalize_wax_id(raw_id: int) -> int:
    return 2 if raw_id == 3 else raw_id


def dedupe_options(items: list[dict], key_field: str) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for item in items:
        label = str(item.get(key_field) or "").strip().upper()
        if not label or label in seen:
            continue
        seen.add(label)
        out.append(item)
    return out


# Query principal do Livro de Registro.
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
    COALESCE(o.obs, '') AS obs,
    COALESCE(o.peso_grama, '') AS pesoGrama,
    COALESCE(o.peso_peca, '') AS pesoPeca
FROM orders o
LEFT JOIN dentists d ON d.id = CAST(o.cdent AS INT)
LEFT JOIN patients p ON p.id = CAST(o.cpac AS INT)
LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(CAST(o.codser AS INT), 0), o.id)
LEFT JOIN colors c4 ON c4.id = CAST(o.scor AS INT)
LEFT JOIN antagonists c5 ON c5.id = (CASE WHEN CAST(o.canta AS INT) = 3 THEN 1 ELSE CAST(o.canta AS INT) END)
LEFT JOIN waxes c6 ON c6.id = (CASE WHEN CAST(o.ccera AS INT) = 3 THEN 2 ELSE CAST(o.ccera AS INT) END)
LEFT JOIN metals c7 ON c7.id = CAST(o.cmetal AS INT)
"""


def enrich_order(o: dict) -> dict:
    o["canta"] = normalize_antagonist_id(int(o.get("canta") or 0))
    o["ccera"] = normalize_wax_id(int(o.get("ccera") or 0))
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
    cpac = request.args.get("paciente_id", type=int) or 0
    scor = request.args.get("cor", type=int) or 0
    cmetal = request.args.get("metal", type=int) or 0
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()
    status = request.args.get("status", "todos")
    if status not in ("todos", "pendentes", "sem_entrega", "entregues"):
        status = "todos"
    ordem = request.args.get("ordem", "recentes")
    if ordem not in ("recentes", "antigos", "maior_valor", "menor_valor"):
        ordem = "recentes"

    pg = max(request.args.get("p", 1, type=int), 1)
    page_size = 40
    offset = (pg - 1) * page_size

    where = ["1=1"]
    params: list = []

    if cdent:
        where.append("CAST(o.cdent AS INT) = ?")
        params.append(cdent)
    if cpac:
        where.append("CAST(o.cpac AS INT) = ?")
        params.append(cpac)
    if scor:
        where.append("CAST(o.scor AS INT) = ?")
        params.append(scor)
    if cmetal:
        where.append("CAST(o.cmetal AS INT) = ?")
        params.append(cmetal)

    if status == "pendentes":
        where.append(
            "(o.datas IS NULL OR o.datas = '' OR UPPER(COALESCE(o.obs,'')) LIKE '%ANDAMENTO%' OR UPPER(COALESCE(o.obs,'')) LIKE '%PENDENTE%')"
        )
    elif status == "sem_entrega":
        where.append("(o.datas IS NULL OR o.datas = '')")
    elif status == "entregues":
        where.append(
            "(o.datas IS NOT NULL AND o.datas != '' AND UPPER(COALESCE(o.obs,'')) NOT LIKE '%ANDAMENTO%' AND UPPER(COALESCE(o.obs,'')) NOT LIKE '%PENDENTE%')"
        )

    if de:
        where.append("COALESCE(NULLIF(o.datas,''), o.datae, '') >= ?")
        params.append(de)
    if ate:
        where.append("(COALESCE(NULLIF(o.datas,''), o.datae, '') != '' AND COALESCE(NULLIF(o.datas,''), o.datae, '') <= ?)")
        params.append(ate)

    if q:
        like = f"%{q}%"
        num = int(q) if q.isdigit() else -1
        where.append(
            "(o.id = ? OR CAST(o.codser AS INT) = ? OR CAST(o.cpac AS INT) = ? OR CAST(o.cdent AS INT) = ? "
            "OR d.nome LIKE ? OR p.paciente LIKE ? "
            "OR s.desc1 LIKE ? OR s.desc2 LIKE ? OR c4.cor LIKE ? OR c7.desc LIKE ? OR o.obs LIKE ?)"
        )
        params.extend([num, num, num, num, like, like, like, like, like, like, like])

    where_sql = " WHERE " + " AND ".join(where)
    base_joins = (
        "FROM orders o "
        "LEFT JOIN dentists d ON d.id = CAST(o.cdent AS INT) "
        "LEFT JOIN patients p ON p.id = CAST(o.cpac AS INT) "
        "LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(CAST(o.codser AS INT), 0), o.id) "
        "LEFT JOIN colors c4 ON c4.id = CAST(o.scor AS INT) "
        "LEFT JOIN metals c7 ON c7.id = CAST(o.cmetal AS INT) "
    )

    c = conn()
    try:
        all_matched = [
            enrich_order(dict(r))
            for r in c.execute(SEL_ORDER + where_sql + " ORDER BY o.id DESC", tuple(params)).fetchall()
        ]
        total = len(all_matched)
        total_valor_filtrado = sum(parse_valor(x.get("valor")) for x in all_matched)

        if ordem == "antigos":
            all_matched.sort(key=lambda x: x["id"])
        elif ordem == "maior_valor":
            all_matched.sort(key=lambda x: (parse_valor(x.get("valor")), x["id"]), reverse=True)
        elif ordem == "menor_valor":
            all_matched.sort(key=lambda x: (parse_valor(x.get("valor")), -x["id"]))

        page_items = all_matched[offset : offset + page_size]
        mais = (offset + page_size) < total

        stats = {
            "totalPedidos": c.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "ultimoRegistro": c.execute("SELECT COALESCE(MAX(id), 0) FROM orders").fetchone()[0],
            "pendentesEntrega": c.execute("SELECT COUNT(*) FROM orders WHERE datas IS NULL OR datas = ''").fetchone()[0],
            "emAndamento": c.execute("SELECT COUNT(*) FROM orders WHERE UPPER(COALESCE(obs,'')) LIKE '%ANDAMENTO%'").fetchone()[0],
            "dentistasAtivos": c.execute("SELECT COUNT(*) FROM dentists").fetchone()[0],
            "pacientesTotal": c.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
        }
        dentistas = [dict(r) for r in c.execute("SELECT id, nome FROM dentists ORDER BY nome").fetchall()]
        cores = [dict(r) for r in c.execute("SELECT id, cor FROM colors WHERE COALESCE(ativo, 1) = 1 ORDER BY id").fetchall()]
        metais = [dict(r) for r in c.execute("SELECT id, desc FROM metals WHERE COALESCE(ativo, 1) = 1 ORDER BY id").fetchall()]
    finally:
        c.close()

    return render_template(
        "lista.html",
        nav="pedidos",
        breadcrumb="Livro de Registro",
        page_title="Livro de Registro — Evolução Lab",
        r=page_items,
        mais=mais,
        total=total,
        totalValorFiltrado=total_valor_filtrado,
        q=q,
        cdent=cdent,
        cpac=cpac,
        scor=scor,
        cmetal=cmetal,
        de=de,
        ate=ate,
        status=status,
        ordem=ordem,
        pg=pg,
        stats=stats,
        dentistas=dentistas,
        cores=cores,
        metais=metais,
    )


def render_order_form(oid: int | None = None, preset_cpac: int | None = None):
    o = None
    if oid is not None:
        res = rows(SEL_ORDER + " WHERE o.id = ?", (oid,))
        if not res:
            abort(404)
        o = enrich_order(res[0])

    preset_patient = None
    if not o and preset_cpac:
        p = rows("SELECT id, paciente FROM patients WHERE id = ?", (preset_cpac,))
        if p:
            preset_patient = p[0]

    antagonicos = dedupe_options(rows("SELECT id, anta FROM antagonists ORDER BY id"), "anta")
    ceras = dedupe_options(rows("SELECT id, cera FROM waxes ORDER BY id"), "cera")

    return render_template(
        "form.html",
        nav="pedidos" if o else "novo",
        breadcrumb=f"Livro de Registro / Registro #{o['id']}" if o else "Livro de Registro / Novo Pedido",
        page_title=f"Registro nº {o['id']} — Evolução Lab" if o else "Novo Pedido — Evolução Lab",
        o=o,
        presetPatient=preset_patient,
        hoje=dt.date.today().isoformat(),
        dentistas=rows("SELECT id, nome FROM dentists ORDER BY nome"),
        cores=rows("SELECT id, cor FROM colors WHERE COALESCE(ativo, 1) = 1 ORDER BY id"),
        antagonicos=antagonicos,
        ceras=ceras,
        metais=rows("SELECT id, desc FROM metals WHERE COALESCE(ativo, 1) = 1 ORDER BY id"),
    )


@app.route("/pedido/novo")
def novo_pedido():
    pac_id = request.args.get("paciente_id", type=int) or 0
    return render_order_form(None, pac_id or None)


@app.route("/pedido/<int:oid>")
def editar_pedido(oid: int):
    return render_order_form(oid)


@app.post("/pedido/salvar")
def salvar_pedido():
    f = request.form
    raw_cpac = (f.get("cpac") or "").strip()
    raw_pac_text = (f.get("paciente") or "").strip()

    c = conn()
    try:
        pid = 0
        if raw_pac_text.isdigit():
            p = c.execute("SELECT id FROM patients WHERE id = ?", (int(raw_pac_text),)).fetchone()
            if p:
                pid = p[0]
        elif raw_cpac.isdigit():
            p = c.execute("SELECT id, paciente FROM patients WHERE id = ?", (int(raw_cpac),)).fetchone()
            if p and (not raw_pac_text or raw_pac_text.upper() == (p["paciente"] or "").strip().upper()):
                pid = p[0]

        if pid == 0 and raw_pac_text:
            m = re.match(r"^(\d+)\s*[·\-–]\s*(.+)$", raw_pac_text)
            if m:
                p = c.execute("SELECT id FROM patients WHERE id = ?", (int(m.group(1)),)).fetchone()
                if p:
                    pid = p[0]

        if pid == 0 and raw_pac_text:
            upper_nome = raw_pac_text.upper()
            p = c.execute("SELECT id FROM patients WHERE UPPER(paciente) = ?", (upper_nome,)).fetchone()
            if p:
                pid = p[0]
            else:
                pid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM patients").fetchone()[0]
                c.execute("INSERT INTO patients(id, paciente) VALUES(?, ?)", (pid, upper_nome))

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
        canta = normalize_antagonist_id(int(f.get("canta") or 0))
        ccera = normalize_wax_id(int(f.get("ccera") or 0))
        cmetal = int(f.get("cmetal") or 0)
        datae = (f.get("datae") or "").strip() or None
        datas = (f.get("datas") or "").strip() or None
        valor = (f.get("valor") or "").strip()
        obs = (f.get("obs") or "").strip()
        peso_grama = (f.get("pesoGrama") or "").strip()
        peso_peca = (f.get("pesoPeca") or "").strip()

        if is_edit:
            c.execute(
                """
                UPDATE orders
                SET datae=?, cdent=?, cpac=?, codser=?, scor=?, canta=?, ccera=?, cmetal=?, datas=?, valor=?, obs=?, peso_grama=?, peso_peca=?
                WHERE id=?
                """,
                (datae, cdent, pid, oid, scor, canta, ccera, cmetal, datas, valor, obs, peso_grama, peso_peca, oid),
            )
        else:
            c.execute(
                """
                INSERT INTO orders(id, datae, cdent, ndent, cpac, npac, codser, desc1, desc2, scor, ncor, canta, nanta, ccera, ncera, cmetal, nmetal, datas, valor, obs, peso_grama, peso_peca)
                VALUES(?, ?, ?, '', ?, '', ?, '', '', ?, '', ?, '', ?, '', ?, '', ?, ?, ?, ?, ?)
                """,
                (oid, datae, cdent, pid, oid, scor, canta, ccera, cmetal, datas, valor, obs, peso_grama, peso_peca),
            )

        c.execute("INSERT OR REPLACE INTO order_services(id, desc1, desc2) VALUES(?, ?, ?)", (oid, desc1, desc2))
        c.commit()
    finally:
        c.close()

    if f.get("acao") == "lista":
        return redirect("/")
    return redirect(f"/nota/{oid}")


@app.post("/pedido/<int:oid>/entregar")
def entregar_pedido(oid: int):
    c = conn()
    try:
        cur = c.execute("SELECT obs FROM orders WHERE id = ?", (oid,)).fetchone()
        if cur:
            obs = (cur["obs"] or "").strip()
            new_obs = "OK" if not obs or obs.upper() == "EM ANDAMENTO" else obs
            c.execute("UPDATE orders SET datas = ?, obs = ? WHERE id = ?", (dt.date.today().isoformat(), new_obs, oid))
            c.commit()
    finally:
        c.close()
    return redirect(request.referrer or "/")


@app.post("/pedido/<int:oid>/excluir")
def excluir_pedido(oid: int):
    c = conn()
    try:
        c.execute("DELETE FROM orders WHERE id = ?", (oid,))
        c.commit()
    finally:
        c.close()
    return redirect("/")


# ---------------------------------------------------------------------------
# Rotas: Nota de Servico (HTML 2 Vias / A5 / A4 + PDF ReportLab)
# ---------------------------------------------------------------------------
@app.route("/nota/<int:oid>")
def nota(oid: int):
    res = rows(SEL_ORDER + " WHERE o.id = ?", (oid,))
    if not res:
        abort(404)
    o = enrich_order(res[0])
    debito = parse_valor(request.args.get("debito", "0"))
    credito = parse_valor(request.args.get("credito", "0"))
    raw_fmt = request.args.get("formato", "2vias")
    formato = raw_fmt if raw_fmt in ("2vias", "a5", "a4") else "2vias"
    mostrar_specs = request.args.get("specs") == "1"
    peso_grama = request.args.get("grama", o.get("pesoGrama") or "")
    peso_peca = request.args.get("peca", o.get("pesoPeca") or "")

    return render_template(
        "nota.html",
        o=o,
        debito=debito,
        credito=credito,
        val_serv=parse_valor(o.get("valor")),
        formato=formato,
        mostrar_specs=mostrar_specs,
        pesoGrama=peso_grama,
        pesoPeca=peso_peca,
    )


@app.post("/api/nota/<int:oid>/pesos")
def api_nota_pesos(oid: int):
    data = request.get_json(silent=True) or {}
    peso_grama = str(data.get("pesoGrama") or "").strip()
    peso_peca = str(data.get("pesoPeca") or "").strip()
    c = conn()
    try:
        c.execute(
            "UPDATE orders SET peso_grama = ?, peso_peca = ? WHERE id = ?",
            (peso_grama, peso_peca, oid),
        )
        c.commit()
    finally:
        c.close()
    return jsonify({"ok": True})


@app.route("/nota/<int:oid>/pdf")
def nota_pdf(oid: int):
    from reportlab.lib.pagesizes import A4, A5
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    res = rows(SEL_ORDER + " WHERE o.id = ?", (oid,))
    if not res:
        abort(404)
    o = enrich_order(res[0])

    debito = parse_valor(request.args.get("debito", "0"))
    credito = parse_valor(request.args.get("credito", "0"))
    peso_grama = (request.args.get("grama") or o.get("pesoGrama") or "").strip()
    peso_peca = (request.args.get("peca") or o.get("pesoPeca") or "").strip()
    mostrar_specs = request.args.get("specs") == "1"

    val_serv = parse_valor(o.get("valor"))
    total = val_serv + debito - credito
    formato = request.args.get("formato", "2vias")
    if formato not in ("2vias", "a5", "a4"):
        formato = "2vias"

    page_size = A5 if formato == "a5" else A4
    w, h = page_size

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=page_size)
    pdf.setTitle(f"Nota de Servicos No {oid}")

    def draw_via(bottom_y: float, box_h: float, via_label: str) -> None:
        margin_x = 12 * mm
        box_w = w - 2 * margin_x
        top_y = bottom_y + box_h
        compact = formato == "2vias"

        pdf.setLineWidth(1.1)
        pdf.rect(margin_x, bottom_y, box_w, box_h)

        # Tag da via
        if via_label:
            pdf.setFont("Helvetica-Bold", 7.5)
            pdf.drawRightString(w - margin_x - 3 * mm, top_y - 5.5 * mm, via_label)

        y = top_y - (7 * mm if compact else 9 * mm)
        pdf.setFont("Helvetica-Bold", 11.5 if compact else 13)
        pdf.drawCentredString(w / 2, y, "EVOLUÇÃO - Laboratório de Prótese Dentária")
        y -= 4 * mm
        pdf.setFont("Helvetica", 8)
        pdf.drawCentredString(w / 2, y, "Rua Franca, 110 - Centro - Andradas/MG")
        y -= 5 * mm
        pdf.setFont("Helvetica-Bold", 10 if compact else 11)
        pdf.drawCentredString(w / 2, y, f"NOTA DE SERVIÇOS - Nº {oid}")

        y -= 3 * mm
        pdf.setLineWidth(0.9)
        pdf.line(margin_x, y, w - margin_x, y)

        step = 5.6 * mm if compact else 7.4 * mm

        def draw_row(label: str, value: str) -> None:
            nonlocal y
            y -= step
            pdf.setFont("Helvetica-Bold", 8.2 if compact else 9)
            pdf.drawString(margin_x + 4 * mm, y, label)
            pdf.setFont("Helvetica", 8.8 if compact else 9.5)
            pdf.drawString(margin_x + 42 * mm, y, (value or "-")[:66])

        draw_row("DATA DE ENTRADA:", br_filter(o.get("datae")) or "-")
        draw_row("DENTISTA:", f"{o.get('cdent', '')}  {o.get('dentista', '')}".strip())
        draw_row("PACIENTE:", f"{o.get('cpac', '')}  {o.get('paciente', '')}".strip())

        serv_txt = f"{o.get('codser', '')}  {o.get('desc1') or o.get('servico', '')}".strip()
        if o.get("desc2"):
            serv_txt = f"{serv_txt} - {o['desc2']}"
        draw_row("SERVIÇOS:", serv_txt)

        # Linha dos pesos (Grama e Peca)
        y -= step
        pdf.setFont("Helvetica-Bold", 8.2 if compact else 9)
        pdf.drawString(margin_x + 4 * mm, y, "PESO DA GRAMA:")
        pdf.setFont("Helvetica", 8.8 if compact else 9.5)
        pdf.drawString(margin_x + 36 * mm, y, peso_grama or "_________")

        pdf.setFont("Helvetica-Bold", 8.2 if compact else 9)
        pdf.drawString(margin_x + 92 * mm, y, "PESO DA PEÇA:")
        pdf.setFont("Helvetica", 8.8 if compact else 9.5)
        pdf.drawString(margin_x + 120 * mm, y, peso_peca or "_________")

        if mostrar_specs:
            specs = [
                f"Cor: {o['cor']}" if o.get("cor") else "",
                f"Metal: {o['metal']}" if o.get("metal") else "",
                f"Antag.: {o['antagonico']}" if o.get("antagonico") else "",
                f"Cera: {o['cera']}" if o.get("cera") else "",
            ]
            specs_str = " | ".join([s for s in specs if s])
            if specs_str:
                draw_row("ESPECIFICAÇÕES:", specs_str)

        y -= 4.5 * mm
        pdf.line(margin_x, y, w - margin_x, y)

        y -= 5.5 * mm
        pdf.setFont("Helvetica-Bold", 8.5 if compact else 9)
        pdf.drawString(margin_x + 4 * mm, y, f"DATA ENTREGA: {br_filter(o.get('datas')) or '-'}")
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"VALOR DO SERVIÇO: R$ {money_filter(val_serv)}")

        y -= 5.2 * mm
        pdf.setFont("Helvetica", 8.5 if compact else 9)
        pdf.drawString(margin_x + 4 * mm, y, f"DÉBITO ANTERIOR: R$ {money_filter(debito)}")
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"CRÉDITO ANTERIOR: R$ {money_filter(credito)}")

        y -= 6.5 * mm
        pdf.setFont("Helvetica-Bold", 10 if compact else 11)
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"VALOR TOTAL A PAGAR: R$ {money_filter(total)}")

        y_sig = bottom_y + (7 * mm if compact else 11 * mm)
        pdf.setFont("Helvetica", 8 if compact else 8.5)
        pdf.line(margin_x + 4 * mm, y_sig + 3.5 * mm, w - margin_x - 44 * mm, y_sig + 3.5 * mm)
        pdf.drawString(margin_x + 4 * mm, y_sig, "RECEBIDO POR (ASS.):")
        pdf.drawRightString(w - margin_x - 4 * mm, y_sig, "EM: ____/____/______")

    if formato == "2vias":
        outer = 10 * mm
        gap = 12 * mm
        each_h = (h - 2 * outer - gap) / 2
        top_box_bottom = outer + each_h + gap
        draw_via(top_box_bottom, each_h, "1a VIA - DENTISTA")

        # Linha pontilhada de corte
        cut_y = outer + each_h + (gap / 2)
        pdf.saveState()
        pdf.setDash(4, 3)
        pdf.setLineWidth(0.7)
        pdf.line(outer, cut_y, w - outer, cut_y)
        pdf.restoreState()
        pdf.setFont("Helvetica", 7)
        pdf.drawCentredString(w / 2, cut_y + 1.5 * mm, "RECORTAR AQUI")

        draw_via(outer, each_h, "2a VIA - LABORATORIO")
    else:
        margin_y = 14 * mm
        draw_via(margin_y, h - 2 * margin_y, "")

    pdf.showPage()
    pdf.save()
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", download_name=f"nota_{oid}_{formato}.pdf")


# ---------------------------------------------------------------------------
# Rotas: Catalogo de Pecas e Servicos (E3)
# ---------------------------------------------------------------------------
@app.route("/servicos")
def servicos():
    q = request.args.get("q", "").strip()
    editar = request.args.get("editar", type=int) or 0
    edit_service = None
    if editar:
        res = rows("SELECT id, desc1, desc2 FROM order_services WHERE id = ?", (editar,))
        edit_service = res[0] if res else None

    pg = max(request.args.get("p", 1, type=int), 1)
    page_size = 50
    offset = (pg - 1) * page_size

    where = ""
    params: list = []
    if q:
        num = int(q) if q.isdigit() else -1
        like = f"%{q}%"
        where = " WHERE s.id = ? OR s.desc1 LIKE ? OR s.desc2 LIKE ?"
        params = [num, like, like]

    c = conn()
    try:
        total = c.execute("SELECT COUNT(*) FROM order_services s" + where, tuple(params)).fetchone()[0]
        items = [
            dict(r)
            for r in c.execute(
                "SELECT s.id, COALESCE(s.desc1,'') AS desc1, COALESCE(s.desc2,'') AS desc2, "
                "(SELECT COUNT(*) FROM orders o WHERE COALESCE(NULLIF(CAST(o.codser AS INT), 0), o.id) = s.id) AS usosCount "
                "FROM order_services s"
                + where
                + " ORDER BY s.id DESC LIMIT ? OFFSET ?",
                tuple(params) + (page_size, offset),
            ).fetchall()
        ]
    finally:
        c.close()

    return render_template(
        "servicos.html",
        nav="servicos",
        breadcrumb="Peças e Serviços",
        page_title="Peças e Serviços — Evolução Lab",
        q=q,
        pg=pg,
        rows=items,
        total=total,
        mais=(offset + page_size) < total,
        editService=edit_service,
    )


@app.post("/servicos/salvar")
def salvar_servico():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    desc1 = (f.get("desc1") or "").strip().upper()
    desc2 = (f.get("desc2") or "").strip().upper()
    c = conn()
    try:
        sid = int(raw_id) if raw_id.isdigit() else c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM order_services").fetchone()[0]
        c.execute("INSERT OR REPLACE INTO order_services(id, desc1, desc2) VALUES(?, ?, ?)", (sid, desc1, desc2))
        c.commit()
    finally:
        c.close()
    return redirect("/servicos")


# ---------------------------------------------------------------------------
# Rotas: Dentistas e Relatorio por Cliente
# ---------------------------------------------------------------------------
@app.route("/dentistas")
def dentistas():
    q = request.args.get("q", "").strip()
    cid = request.args.get("cid", "").strip()
    com_pendentes = request.args.get("pendentes") == "1"
    ordem = request.args.get("ordem", "nome")
    if ordem not in ("nome", "codigo", "pedidos", "faturamento"):
        ordem = "nome"

    editar = request.args.get("editar", type=int) or 0
    edit_dentist = None
    if editar:
        res = rows("SELECT * FROM dentists WHERE id = ?", (editar,))
        edit_dentist = res[0] if res else None

    cidades = [r["cid"] for r in rows("SELECT DISTINCT TRIM(cid) AS cid FROM dentists WHERE TRIM(COALESCE(cid,'')) != '' ORDER BY cid")]

    sql = """
    SELECT d.*,
           COUNT(o.id) AS totalPedidos,
           SUM(CASE WHEN o.id IS NOT NULL AND (o.datas IS NULL OR o.datas = '' OR UPPER(COALESCE(o.obs,'')) LIKE '%ANDAMENTO%' OR UPPER(COALESCE(o.obs,'')) LIKE '%PENDENTE%') THEN 1 ELSE 0 END) AS pendentesCount,
           MAX(COALESCE(NULLIF(o.datas,''), o.datae)) AS ultimoPedido
    FROM dentists d
    LEFT JOIN orders o ON CAST(o.cdent AS INT) = d.id
    WHERE 1=1
    """
    params: list = []
    if cid:
        sql += " AND UPPER(TRIM(COALESCE(d.cid,''))) = ?"
        params.append(cid.upper())
    if q:
        num = int(q) if q.isdigit() else -1
        like = f"%{q}%"
        sql += " AND (d.id = ? OR d.nome LIKE ? OR d.cid LIKE ? OR d.fone LIKE ? OR d.coml LIKE ?)"
        params.extend([num, like, like, like, like])
    sql += " GROUP BY d.id ORDER BY d.nome"

    items = rows(sql, tuple(params))
    totals_map: dict[int, float] = {}
    for o in rows("SELECT CAST(cdent AS INT) AS cdent, valor FROM orders"):
        totals_map[o["cdent"]] = totals_map.get(o["cdent"], 0.0) + parse_valor(o["valor"])
    for item in items:
        item["totalValor"] = totals_map.get(item["id"], 0.0)
        item["pendentesCount"] = int(item.get("pendentesCount") or 0)

    if com_pendentes:
        items = [x for x in items if x["pendentesCount"] > 0]

    if ordem == "codigo":
        items.sort(key=lambda x: x["id"])
    elif ordem == "pedidos":
        items.sort(key=lambda x: x["totalPedidos"], reverse=True)
    elif ordem == "faturamento":
        items.sort(key=lambda x: x["totalValor"], reverse=True)

    return render_template(
        "dentistas.html",
        nav="dentistas",
        breadcrumb="Dentistas e Clientes",
        page_title="Dentistas — Evolução Lab",
        q=q,
        cid=cid,
        comPendentes=com_pendentes,
        ordem=ordem,
        cidades=cidades,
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
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()

    sql = SEL_ORDER + " WHERE CAST(o.cdent AS INT) = ?"
    params: list = [did]
    if de:
        sql += " AND COALESCE(NULLIF(o.datas,''), o.datae, '') >= ?"
        params.append(de)
    if ate:
        sql += " AND (COALESCE(NULLIF(o.datas,''), o.datae, '') != '' AND COALESCE(NULLIF(o.datas,''), o.datae, '') <= ?)"
        params.append(ate)
    sql += " ORDER BY o.id DESC"

    orders = [enrich_order(x) for x in rows(sql, tuple(params))]
    total_valor = sum(parse_valor(o.get("valor")) for o in orders)
    return render_template(
        "dentista_relatorio.html",
        nav="dentistas",
        breadcrumb=f"Dentistas / {dentist['nome']}",
        page_title=f"Serviços · {dentist['nome']} — Evolução Lab",
        dentist=dentist,
        orders=orders,
        totalValor=total_valor,
        de=de,
        ate=ate,
    )


# ---------------------------------------------------------------------------
# Rotas: Pacientes
# ---------------------------------------------------------------------------
@app.route("/pacientes")
def pacientes():
    q = request.args.get("q", "").strip()
    filtro = request.args.get("f", "todos")
    if filtro not in ("todos", "com_pedidos", "sem_pedidos"):
        filtro = "todos"
    ordem = request.args.get("ordem", "codigo_desc")
    if ordem not in ("codigo_desc", "nome", "pedidos"):
        ordem = "codigo_desc"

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
        if q.isdigit():
            where = " WHERE (p.id = ? OR CAST(p.id AS TEXT) LIKE ? OR p.paciente LIKE ?)"
            params = [int(q), f"{q}%", f"%{q}%"]
        else:
            where = " WHERE p.paciente LIKE ?"
            params = [f"%{q}%"]

    having = ""
    if filtro == "com_pedidos":
        having = " HAVING COUNT(o.id) > 0"
    elif filtro == "sem_pedidos":
        having = " HAVING COUNT(o.id) = 0"

    order_sql = {
        "codigo_desc": " ORDER BY p.id DESC",
        "nome": " ORDER BY p.paciente ASC",
        "pedidos": " ORDER BY totalPedidos DESC, p.id DESC",
    }[ordem]

    base_sql = (
        "SELECT p.id, p.paciente, COUNT(o.id) AS totalPedidos, "
        "MAX(COALESCE(NULLIF(o.datas,''), o.datae)) AS ultimoPedido "
        "FROM patients p LEFT JOIN orders o ON CAST(o.cpac AS INT) = p.id"
        + where
        + " GROUP BY p.id"
        + having
    )

    c = conn()
    try:
        total = c.execute(f"SELECT COUNT(*) FROM ({base_sql})", tuple(params)).fetchone()[0]
        items = [
            dict(r)
            for r in c.execute(base_sql + order_sql + " LIMIT ? OFFSET ?", tuple(params) + (page_size, offset)).fetchall()
        ]
    finally:
        c.close()

    return render_template(
        "pacientes.html",
        nav="pacientes",
        breadcrumb="Pacientes",
        page_title="Pacientes — Evolução Lab",
        q=q,
        filtro=filtro,
        ordem=ordem,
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
# Rotas: Tabelas Tecnicas (Edicao, Filtro e Ativar/Ocultar)
# ---------------------------------------------------------------------------
@app.route("/tabelas")
def tabelas():
    q = request.args.get("q", "").strip().lower()
    all_colors = rows("SELECT id, cor, COALESCE(ativo, 1) AS ativo FROM colors ORDER BY id")
    if q:
        all_colors = [c for c in all_colors if q in (c["cor"] or "").lower() or str(c["id"]) == q]

    lookups = {
        "colors": all_colors,
        "metals": rows("SELECT id, desc, COALESCE(ativo, 1) AS ativo FROM metals ORDER BY id"),
        "paymentMethods": rows("SELECT id, desc, COALESCE(ativo, 1) AS ativo FROM e10_misc ORDER BY id"),
        "antagonists": rows("SELECT id, anta FROM antagonists ORDER BY id"),
        "waxes": rows("SELECT id, cera FROM waxes ORDER BY id"),
    }
    return render_template(
        "tabelas.html",
        nav="tabelas",
        breadcrumb="Tabelas Técnicas",
        page_title="Tabelas Técnicas — Evolução Lab",
        q=q,
        lookups=lookups,
    )


@app.post("/tabelas/salvar")
def salvar_tabela():
    tipo = request.form.get("tipo")
    raw_id = (request.form.get("id") or "").strip()
    nome = (request.form.get("nome") or "").strip().upper()
    ativo = 0 if request.form.get("ativo") == "0" else 1
    meta = {
        "cor": ("colors", "cor", True),
        "metal": ("metals", "desc", True),
        "forma": ("e10_misc", "desc", True),
        "anta": ("antagonists", "anta", False),
        "cera": ("waxes", "cera", False),
    }
    if nome and tipo in meta:
        table, col, has_ativo = meta[tipo]
        c = conn()
        try:
            if raw_id.isdigit():
                nid = int(raw_id)
                if has_ativo:
                    c.execute(f"UPDATE {table} SET {col} = ?, ativo = ? WHERE id = ?", (nome, ativo, nid))
                else:
                    c.execute(f"UPDATE {table} SET {col} = ? WHERE id = ?", (nome, nid))
            else:
                nid = c.execute(f"SELECT COALESCE(MAX(id), 0) + 1 FROM {table}").fetchone()[0]
                if has_ativo:
                    c.execute(f"INSERT INTO {table}(id, {col}, ativo) VALUES(?, ?, ?)", (nid, nome, ativo))
                else:
                    c.execute(f"INSERT INTO {table}(id, {col}) VALUES(?, ?)", (nid, nome))
            c.commit()
        finally:
            c.close()
    return redirect("/tabelas")


@app.post("/tabelas/alternar")
def alternar_tabela():
    tipo = request.form.get("tipo")
    tid = request.form.get("id", type=int) or 0
    tables = {"cor": "colors", "metal": "metals", "forma": "e10_misc"}
    if tid > 0 and tipo in tables:
        table = tables[tipo]
        c = conn()
        try:
            c.execute(f"UPDATE {table} SET ativo = CASE WHEN COALESCE(ativo, 1) = 1 THEN 0 ELSE 1 END WHERE id = ?", (tid,))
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
    q = request.args.get("q", "").strip()
    rec_filter = request.args.get("f", "todos")
    if rec_filter not in ("todos", "abertos", "pagos"):
        rec_filter = "todos"
    ccli = request.args.get("ccli", 0, type=int) or 0
    cfor = request.args.get("cfor", 0, type=int) or 0
    cod_filter = request.args.get("cod", 0, type=int) or 0
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()

    edit_rec_id = request.args.get("editar_rec", 0, type=int) or 0
    edit_caixa_id = request.args.get("editar_caixa", 0, type=int) or 0

    rec_where = ["1=1"]
    rec_params: list = []
    if rec_filter == "abertos":
        rec_where.append("(r.datapg IS NULL OR r.datapg = '')")
    elif rec_filter == "pagos":
        rec_where.append("(r.datapg IS NOT NULL AND r.datapg != '')")
    if ccli:
        rec_where.append("CAST(r.ccli AS INT) = ?")
        rec_params.append(ccli)
    if cfor:
        rec_where.append("CAST(r.cfor AS INT) = ?")
        rec_params.append(cfor)
    if q and tab == "receber":
        like = f"%{q}%"
        rec_where.append("(d.nome LIKE ? OR m.desc LIKE ? OR r.ref LIKE ?)")
        rec_params.extend([like, like, like])

    rec_sql = (
        "SELECT r.*, COALESCE(d.nome, '') AS cliente, COALESCE(m.desc, '') AS forma "
        "FROM receivables r "
        "LEFT JOIN dentists d ON d.id = CAST(r.ccli AS INT) "
        "LEFT JOIN e10_misc m ON m.id = CAST(r.cfor AS INT) "
        "WHERE " + " AND ".join(rec_where) + " ORDER BY r.id DESC"
    )
    receivables = rows(rec_sql, tuple(rec_params))

    led_where = ["1=1"]
    led_params: list = []
    if cod_filter:
        led_where.append("CAST(cod AS INT) = ?")
        led_params.append(cod_filter)
    if de:
        led_where.append("COALESCE(data, '') >= ?")
        led_params.append(de)
    if ate:
        led_where.append("(COALESCE(data, '') != '' AND COALESCE(data, '') <= ?)")
        led_params.append(ate)
    if q and tab == "caixa":
        like = f"%{q}%"
        led_where.append("(desc1 LIKE ? OR desc2 LIKE ?)")
        led_params.extend([like, like])

    entries = rows("SELECT * FROM ledger WHERE " + " AND ".join(led_where) + " ORDER BY id DESC", tuple(led_params))
    total_entradas = sum(float(x.get("valor") or 0) for x in entries if int(x.get("cod") or 1) == 1)
    total_saidas = sum(float(x.get("valor") or 0) for x in entries if int(x.get("cod") or 1) == 2)

    edit_rec = None
    if edit_rec_id:
        r = rows("SELECT * FROM receivables WHERE id = ?", (edit_rec_id,))
        edit_rec = r[0] if r else None

    edit_ledger = None
    if edit_caixa_id:
        l = rows("SELECT * FROM ledger WHERE id = ?", (edit_caixa_id,))
        edit_ledger = l[0] if l else None

    return render_template(
        "financeiro.html",
        nav="financeiro",
        breadcrumb="Financeiro / Livro Caixa" if tab == "caixa" else "Financeiro / Contas a Receber",
        page_title="Financeiro — Evolução Lab",
        tab=tab,
        q=q,
        recFilter=rec_filter,
        ccli=ccli,
        cfor=cfor,
        codFilter=cod_filter,
        de=de,
        ate=ate,
        hoje=dt.date.today().isoformat(),
        receivables=receivables,
        editReceivable=edit_rec,
        editLedger=edit_ledger,
        ledger={
            "entries": entries,
            "totalEntradas": total_entradas,
            "totalSaidas": total_saidas,
            "saldo": total_entradas - total_saidas,
        },
        dentistas=rows("SELECT id, nome FROM dentists ORDER BY nome"),
        formas=rows("SELECT id, desc FROM e10_misc WHERE COALESCE(ativo, 1) = 1 ORDER BY id"),
    )


@app.post("/financeiro/receber/salvar")
def salvar_receber():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    vv = parse_valor(f.get("valorv"))
    vj = parse_valor(f.get("valorj"))
    vt = vv + vj
    vd = parse_valor(f.get("valord"))
    vl = vt - vd
    vals = (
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
    )
    c = conn()
    try:
        if raw_id.isdigit():
            c.execute(
                "UPDATE receivables SET data=?,ccli=?,cfor=?,venc=?,valorv=?,valorj=?,valort=?,valord=?,valorl=?,datapg=?,ref=? WHERE id=?",
                vals + (int(raw_id),),
            )
        else:
            rid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM receivables").fetchone()[0]
            c.execute(
                "INSERT INTO receivables(id,data,ccli,ncli,cfor,nfor,venc,valorv,valorj,valort,valord,valorl,datapg,ref) "
                "VALUES(?,?,?,'',?,'',?,?,?,?,?,?,?,?)",
                (rid,) + vals,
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


@app.post("/financeiro/receber/<int:rid>/excluir")
def excluir_receber(rid: int):
    c = conn()
    try:
        c.execute("DELETE FROM receivables WHERE id = ?", (rid,))
        c.commit()
    finally:
        c.close()
    return redirect("/financeiro?tab=receber")


@app.post("/financeiro/caixa/salvar")
def salvar_caixa():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    vals = (
        (f.get("data") or "").strip() or dt.date.today().isoformat(),
        (f.get("desc1") or "").strip().upper(),
        (f.get("desc2") or "").strip().upper(),
        parse_valor(f.get("valor")),
        2 if int(f.get("cod") or 1) == 2 else 1,
    )
    c = conn()
    try:
        if raw_id.isdigit():
            c.execute(
                "UPDATE ledger SET data=?, desc1=?, desc2=?, valor=?, cod=? WHERE id=?",
                vals + (int(raw_id),),
            )
        else:
            lid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM ledger").fetchone()[0]
            c.execute("INSERT INTO ledger(id,data,desc1,desc2,valor,cod) VALUES(?,?,?,?,?,?)", (lid,) + vals)
        c.commit()
    finally:
        c.close()
    return redirect("/financeiro?tab=caixa")


@app.post("/financeiro/caixa/<int:lid>/excluir")
def excluir_caixa(lid: int):
    c = conn()
    try:
        c.execute("DELETE FROM ledger WHERE id = ?", (lid,))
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
    cid = request.args.get("cid", "").strip()
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()
    tab = request.args.get("tab", "agenda")
    if tab not in ("agenda", "telefones", "ceramica"):
        tab = "agenda"

    edit_agenda_id = request.args.get("editar_agenda", type=int) or 0
    edit_contact_id = request.args.get("editar", type=int) or 0
    edit_ceramic_id = request.args.get("editar_ceramica", type=int) or 0

    edit_agenda = rows("SELECT * FROM agenda WHERE id = ?", (edit_agenda_id,))[0] if edit_agenda_id and rows("SELECT * FROM agenda WHERE id = ?", (edit_agenda_id,)) else None
    edit_contact = rows("SELECT * FROM contacts WHERE id = ?", (edit_contact_id,))[0] if edit_contact_id and rows("SELECT * FROM contacts WHERE id = ?", (edit_contact_id,)) else None
    edit_ceramic = None
    if edit_ceramic_id:
        res_cer = rows(
            "SELECT e.*, COALESCE(p.paciente,'') AS paciente FROM e23_misc e LEFT JOIN patients p ON p.id = CAST(e.cpac AS INT) WHERE e.id = ?",
            (edit_ceramic_id,),
        )
        edit_ceramic = res_cer[0] if res_cer else None

    ag_where = ["1=1"]
    ag_params: list = []
    if de:
        ag_where.append("COALESCE(data, '') >= ?")
        ag_params.append(de)
    if ate:
        ag_where.append("(COALESCE(data, '') != '' AND COALESCE(data, '') <= ?)")
        ag_params.append(ate)
    if q and tab == "agenda":
        like = f"%{q}%"
        ag_where.append("(desc1 LIKE ? OR desc2 LIKE ? OR desc3 LIKE ?)")
        ag_params.extend([like, like, like])
    agenda_items = rows("SELECT * FROM agenda WHERE " + " AND ".join(ag_where) + " ORDER BY id DESC", tuple(ag_params))

    c_where = ["1=1"]
    c_params: list = []
    if cid:
        c_where.append("UPPER(TRIM(COALESCE(cid,''))) = ?")
        c_params.append(cid.upper())
    if q and tab == "telefones":
        like = f"%{q}%"
        c_where.append("(nome LIKE ? OR cid LIKE ? OR foner LIKE ? OR fonec LIKE ? OR fonece LIKE ? OR obs LIKE ?)")
        c_params.extend([like, like, like, like, like, like])
    contacts = rows("SELECT * FROM contacts WHERE " + " AND ".join(c_where) + " ORDER BY nome", tuple(c_params))

    cer_where = ["1=1"]
    cer_params: list = []
    if q and tab == "ceramica":
        like = f"%{q}%"
        cer_where.append("(CAST(e.reg AS TEXT) LIKE ? OR d.nome LIKE ? OR p.paciente LIKE ? OR c4.cor LIKE ? OR e.desc1 LIKE ? OR e.desc2 LIKE ?)")
        cer_params.extend([like, like, like, like, like, like])

    ceramics = rows(
        "SELECT e.*, COALESCE(d.nome,'') AS dentista, COALESCE(p.paciente,'') AS paciente, COALESCE(c4.cor,'') AS cor "
        "FROM e23_misc e "
        "LEFT JOIN dentists d ON d.id = CAST(e.cdent AS INT) "
        "LEFT JOIN patients p ON p.id = CAST(e.cpac AS INT) "
        "LEFT JOIN colors c4 ON c4.id = CAST(e.ccor AS INT) "
        "WHERE " + " AND ".join(cer_where) + " ORDER BY e.id DESC",
        tuple(cer_params),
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
        cid=cid,
        de=de,
        ate=ate,
        hoje=dt.date.today().isoformat(),
        agenda=agenda_items,
        editAgenda=edit_agenda,
        contacts=contacts,
        editContact=edit_contact,
        ceramics=ceramics,
        editCeramic=edit_ceramic,
        dentistas=rows("SELECT id, nome FROM dentists ORDER BY nome"),
        cores=rows("SELECT id, cor FROM colors WHERE COALESCE(ativo, 1) = 1 ORDER BY id"),
    )


@app.post("/agenda/salvar")
def salvar_agenda():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    hora_raw = (f.get("hora") or "0").replace(":", ".")
    try:
        hora = float(hora_raw)
    except ValueError:
        hora = 0.0
    vals = (
        (f.get("data") or "").strip() or dt.date.today().isoformat(),
        hora,
        (f.get("desc1") or "").strip().upper(),
        (f.get("desc2") or "").strip().upper(),
        (f.get("desc3") or "").strip().upper(),
    )
    c = conn()
    try:
        if raw_id.isdigit():
            c.execute("UPDATE agenda SET data=?,hora=?,desc1=?,desc2=?,desc3=? WHERE id=?", vals + (int(raw_id),))
        else:
            aid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM agenda").fetchone()[0]
            c.execute("INSERT INTO agenda(id,data,hora,desc1,desc2,desc3) VALUES(?,?,?,?,?,?)", (aid,) + vals)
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


@app.post("/agenda/contato/<int:cid>/excluir")
def excluir_contato(cid: int):
    c = conn()
    try:
        c.execute("DELETE FROM contacts WHERE id = ?", (cid,))
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=telefones")


@app.post("/agenda/ceramica/salvar")
def salvar_ceramica():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    pac_nome = (f.get("paciente") or "").strip().upper()
    c = conn()
    try:
        cpac = 0
        if pac_nome.isdigit():
            p = c.execute("SELECT id FROM patients WHERE id = ?", (int(pac_nome),)).fetchone()
            if p:
                cpac = p[0]
        elif pac_nome:
            p = c.execute("SELECT id FROM patients WHERE UPPER(paciente) = ?", (pac_nome,)).fetchone()
            if p:
                cpac = p[0]
        vals = (
            int(f.get("reg") or 0),
            int(f.get("cdent") or 0),
            cpac,
            int(f.get("ccor") or 0),
            (f.get("desc1") or "").strip().upper(),
            (f.get("desc2") or "").strip().upper(),
            (f.get("desc3") or "").strip().upper(),
            (f.get("desc4") or "").strip().upper(),
        )
        if raw_id.isdigit():
            c.execute(
                "UPDATE e23_misc SET reg=?,cdent=?,cpac=?,ccor=?,desc1=?,desc2=?,desc3=?,desc4=? WHERE id=?",
                vals + (int(raw_id),),
            )
        else:
            eid = c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM e23_misc").fetchone()[0]
            c.execute(
                "INSERT INTO e23_misc(id,reg,cdent,ndent,cpac,npac,ccor,ncor,desc1,desc2,desc3,desc4) "
                "VALUES(?,?,?,'',?,'',?,'',?,?,?,?)",
                (eid,) + vals,
            )
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=ceramica")


@app.post("/agenda/ceramica/<int:kid>/excluir")
def excluir_ceramica(kid: int):
    c = conn()
    try:
        c.execute("DELETE FROM e23_misc WHERE id = ?", (kid,))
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
    if not t:
        return jsonify({"r": []})
    is_digits = t.isdigit()
    if not is_digits and len(t) < 2:
        return jsonify({"r": []})

    if is_digits:
        items = rows(
            "SELECT id, paciente FROM patients "
            "WHERE id = ? OR CAST(id AS TEXT) LIKE ? OR UPPER(paciente) LIKE ? "
            "ORDER BY CASE WHEN id = ? THEN 0 WHEN CAST(id AS TEXT) LIKE ? THEN 1 ELSE 2 END, paciente LIMIT 20",
            (int(t), f"{t}%", f"%{t}%", int(t), f"{t}%"),
        )
    else:
        items = rows(
            "SELECT id, paciente FROM patients "
            "WHERE UPPER(paciente) LIKE ? "
            "ORDER BY CASE WHEN UPPER(paciente) LIKE ? THEN 0 ELSE 1 END, paciente LIMIT 20",
            (f"%{t}%", f"{t}%"),
        )
    return jsonify({"r": [{"id": x["id"], "paciente": x["paciente"]} for x in items]})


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
    ensure_schema()
    port = pick_port()
    url = f"http://127.0.0.1:{port}/"
    threading.Timer(0.8, lambda: open_app_window(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
