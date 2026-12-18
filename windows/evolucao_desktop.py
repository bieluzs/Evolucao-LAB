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
from decimal import ROUND_HALF_UP, Decimal
import os
import re
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import unicodedata
import webbrowser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file

import consolidacao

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
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # upload do logotipo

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

        # Junta duplicados e padroniza cidades (uma unica vez por banco).
        # Faz uma copia de seguranca antes e, se algo falhar, desfaz tudo.
        already = c.execute(
            "SELECT 1 FROM evolucao_meta WHERE chave = ?", (consolidacao.META_FLAG,)
        ).fetchone()
        if not already:
            c.commit()
            try:
                BACKUP_DIR.mkdir(parents=True, exist_ok=True)
                shutil.copy2(DB_PATH, BACKUP_DIR / "evolucao-antes-da-consolidacao.db")
            except OSError:
                pass
            try:
                consolidacao.consolidar_uma_vez(c)
                c.commit()
            except Exception:
                c.rollback()

        # Observacao agora e so texto livre: limpa os "status" antigos (OK,
        # EM ANDAMENTO...) uma unica vez, com copia de seguranca antes.
        obs_ja_limpa = c.execute(
            "SELECT 1 FROM evolucao_meta WHERE chave = ?", (consolidacao.META_OBS_FLAG,)
        ).fetchone()
        if not obs_ja_limpa:
            c.commit()
            try:
                BACKUP_DIR.mkdir(parents=True, exist_ok=True)
                shutil.copy2(DB_PATH, BACKUP_DIR / "evolucao-antes-da-limpeza-obs.db")
            except OSError:
                pass
            try:
                consolidacao.limpar_obs_status_uma_vez(c)
                c.commit()
            except Exception:
                c.rollback()

        # Garante data de entrega nos pedidos sem data. NUNCA mexe na observacao.
        c.execute("""
            UPDATE orders
            SET datas = COALESCE(NULLIF(datas,''), NULLIF(datae,''), '2026-01-01')
            WHERE datas IS NULL OR datas = ''
        """)
        # Remover pacientes sem pedidos
        c.execute("""
            DELETE FROM patients
            WHERE id NOT IN (
                SELECT DISTINCT CAST(cpac AS INT)
                FROM orders
                WHERE cpac IS NOT NULL AND cpac != ''
            )
        """)

        c.commit()
    finally:
        c.close()


def rows(sql: str, params: tuple = ()) -> list[dict]:
    c = conn()
    try:
        return [dict(r) for r in c.execute(sql, params).fetchall()]
    finally:
        c.close()


# --------------------------------------------------------------------------
# Logotipo do laboratorio (PNG guardado dentro do proprio evolucao.db)
# --------------------------------------------------------------------------
LOGO_MAX_BYTES = 2 * 1024 * 1024      # tamanho maximo do arquivo enviado
LOGO_MAX_PIXELS = 25_000_000          # protege contra PNG "bomba"
LOGO_MAX_SIDE = 700                   # maior lado, em pixels (maior que isso e reduzido)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _ensure_assets_table(c: sqlite3.Connection) -> None:
    c.execute(
        "CREATE TABLE IF NOT EXISTS evolucao_assets "
        "(nome TEXT PRIMARY KEY, tipo TEXT, dados BLOB, atualizado TEXT)"
    )


def get_logo_versao() -> str:
    """Identificador da versao atual do logo ('' se nao houver). Usado na URL
    para o navegador nunca mostrar um logo antigo guardado em cache."""
    if not DB_PATH.exists():
        return ""
    c = conn()
    try:
        _ensure_assets_table(c)
        r = c.execute("SELECT atualizado FROM evolucao_assets WHERE nome = 'logo'").fetchone()
        return (r["atualizado"] or "") if r else ""
    finally:
        c.close()


def get_logo_bytes() -> bytes | None:
    if not DB_PATH.exists():
        return None
    c = conn()
    try:
        _ensure_assets_table(c)
        r = c.execute("SELECT dados FROM evolucao_assets WHERE nome = 'logo'").fetchone()
        return bytes(r["dados"]) if r and r["dados"] else None
    finally:
        c.close()


def save_logo_bytes(png: bytes) -> None:
    c = conn()
    try:
        _ensure_assets_table(c)
        c.execute(
            "INSERT OR REPLACE INTO evolucao_assets(nome, tipo, dados, atualizado) VALUES('logo', 'image/png', ?, ?)",
            (sqlite3.Binary(png), str(time.time_ns())),
        )
        c.commit()
    finally:
        c.close()


def delete_logo() -> None:
    c = conn()
    try:
        _ensure_assets_table(c)
        c.execute("DELETE FROM evolucao_assets WHERE nome = 'logo'")
        c.commit()
    finally:
        c.close()


def png_estrutura_ok(raw: bytes) -> bool:
    """Confere o PNG inteiro: blocos completos, CRC de cada um, IHDR primeiro, IDAT e IEND."""
    import zlib
    pos, primeiro, tem_idat = 8, True, False
    while pos + 12 <= len(raw):
        (tam,) = struct.unpack(">I", raw[pos:pos + 4])
        fim = pos + 12 + tam
        if fim > len(raw):
            return False
        tipo = raw[pos + 4:pos + 8]
        if primeiro and tipo != b"IHDR":
            return False
        primeiro = False
        (crc,) = struct.unpack(">I", raw[pos + 8 + tam:pos + 12 + tam])
        if zlib.crc32(raw[pos + 4:pos + 8 + tam]) & 0xFFFFFFFF != crc:
            return False
        if tipo == b"IDAT":
            tem_idat = True
        if tipo == b"IEND":
            return tem_idat
        pos = fim
    return False


def prepare_logo_png(raw: bytes) -> bytes:
    """Valida o arquivo enviado e, se der, reduz imagens muito grandes.
    Levanta ValueError("vazio" | "grande" | "nao_png" | "invalido")."""
    if not raw:
        raise ValueError("vazio")
    if len(raw) > LOGO_MAX_BYTES:
        raise ValueError("grande")
    if not raw.startswith(PNG_SIGNATURE) or len(raw) < 33:
        raise ValueError("nao_png")
    width, height = struct.unpack(">II", raw[16:24])
    if width < 1 or height < 1 or width * height > LOGO_MAX_PIXELS:
        raise ValueError("invalido")
    if not png_estrutura_ok(raw):
        raise ValueError("invalido")
    try:
        from PIL import Image
    except ImportError:          # sem Pillow: guarda o PNG como veio
        return raw
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
        if img.mode not in ("RGB", "RGBA", "L", "LA"):
            img = img.convert("RGBA")
        if max(img.size) > LOGO_MAX_SIDE:
            img.thumbnail((LOGO_MAX_SIDE, LOGO_MAX_SIDE), Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="PNG", optimize=True)
        return out.getvalue()
    except Exception:
        raise ValueError("invalido")


DEFAULT_LAB_CONFIG = {
    "nome": "EVOLUÇÃO — Laboratório de Prótese Dentária",
    "endereco": "Rua Franca, 110 · Centro",
    "cidadeUf": "Andradas/MG",
    "telefone": "",
}


def get_lab_config() -> dict:
    meta: dict[str, str] = {}
    if DB_PATH.exists():
        c = conn()
        try:
            c.execute("CREATE TABLE IF NOT EXISTS evolucao_meta (chave TEXT PRIMARY KEY, valor TEXT)")
            for r in c.execute("SELECT chave, valor FROM evolucao_meta WHERE chave LIKE 'lab_%'").fetchall():
                meta[r["chave"]] = r["valor"] or ""
        finally:
            c.close()

    configured = meta.get("lab_configured") == "1"
    nome = (meta.get("lab_nome") or "").strip() or DEFAULT_LAB_CONFIG["nome"]
    endereco = (meta.get("lab_endereco") or "").strip() if configured else DEFAULT_LAB_CONFIG["endereco"]
    cidade_uf = (meta.get("lab_cidade") or "").strip() if configured else DEFAULT_LAB_CONFIG["cidadeUf"]
    telefone = (meta.get("lab_telefone") or "").strip() if configured else DEFAULT_LAB_CONFIG["telefone"]

    resumo_parts = [p for p in (endereco, cidade_uf) if p]
    completa_parts = [p for p in (endereco, cidade_uf, telefone) if p]
    logo_versao = get_logo_versao()
    return {
        "temLogo": bool(logo_versao),
        "logoUrl": f"/lab/logo?v={logo_versao}" if logo_versao else "",
        "nome": nome,
        "endereco": endereco,
        "cidadeUf": cidade_uf,
        "telefone": telefone,
        "linhaResumo": " · ".join(resumo_parts) or "Endereço não configurado",
        "linhaCompleta": " · ".join(completa_parts),
    }


def save_lab_config(nome: str, endereco: str, cidade_uf: str, telefone: str) -> None:
    nome_clean = (nome or "").strip() or DEFAULT_LAB_CONFIG["nome"]
    end_clean = (endereco or "").strip()
    cid_clean = (cidade_uf or "").strip()
    tel_clean = (telefone or "").strip()
    c = conn()
    try:
        c.execute("CREATE TABLE IF NOT EXISTS evolucao_meta (chave TEXT PRIMARY KEY, valor TEXT)")
        for k, v in (
            ("lab_configured", "1"),
            ("lab_nome", nome_clean),
            ("lab_endereco", end_clean),
            ("lab_cidade", cid_clean),
            ("lab_telefone", tel_clean),
        ):
            c.execute("INSERT OR REPLACE INTO evolucao_meta(chave, valor) VALUES(?, ?)", (k, v))
        c.commit()
    finally:
        c.close()


@app.context_processor
def inject_lab_config() -> dict:
    return {"lab": get_lab_config()}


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


def parse_num_solto(v) -> float:
    """Le numeros digitados a mao: '2', '0,8', '2g', 'R$ 25,00'."""
    return parse_valor(re.sub(r"[^\d,.\-]", "", str(v or "")))


def calc_metal(preco_grama, peso_peca) -> dict:
    """Valor do metal = peso da peca (g) x preco da grama (R$).

    Ex.: peca de 2 g a R$ 25,00 a grama => R$ 50,00.
    So calcula quando os dois campos estao preenchidos (> 0).
    """
    preco = parse_num_solto(preco_grama)
    peso = parse_num_solto(peso_peca)
    ok = preco > 0 and peso > 0
    valor = 0.0
    if ok:
        valor = float((Decimal(str(peso)) * Decimal(str(preco))).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return {"preco": preco, "peso": peso, "valor": valor, "ok": ok}


@app.template_filter("peso")
def peso_filter(v) -> str:
    n = float(v or 0)
    return f"{n:.3f}".rstrip("0").rstrip(".").replace(".", ",")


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


NOTICE_MAP = {
    "salvo": "Registro salvo com sucesso.",
    "atualizado": "Alterações gravadas com sucesso.",
    "excluido": "Registro excluído.",
    "entregue": "Pedido marcado como entregue hoje.",
    "baixado": "Recebimento baixado como pago.",
    "alternado": "Status atualizado na tabela técnica.",
    "logo_salvo": "Logotipo atualizado. Ele já aparece no canto superior esquerdo das notas.",
    "logo_removido": "Logotipo removido das notas.",
    "logo_sem_arquivo": "Escolha um arquivo .png antes de enviar.",
    "logo_nao_png": "Esse arquivo não é um PNG. Envie uma imagem no formato .png.",
    "logo_grande": "A imagem é grande demais (limite de 2 MB). Reduza o arquivo e envie de novo.",
    "logo_invalido": "Não consegui abrir essa imagem. Exporte o PNG de novo e tente outra vez.",
}


def get_notice() -> str:
    return NOTICE_MAP.get(request.args.get("ok", ""), "")


def safe_referer(fallback: str) -> str:
    ref = request.referrer or ""
    if not ref:
        return fallback
    parsed = urlsplit(ref)
    if not parsed.path.startswith("/"):
        return fallback
    return parsed.path + (f"?{parsed.query}" if parsed.query else "")


def append_ok_param(target: str, ok_key: str) -> str:
    if not target.startswith("/"):
        return f"/?ok={ok_key}"
    parsed = urlsplit(target)
    qs = dict(parse_qsl(parsed.query, keep_blank_values=True))
    qs["ok"] = ok_key
    return urlunsplit(("", "", parsed.path, urlencode(qs), ""))


def city_options(table: str) -> tuple[list[str], dict[str, list[str]]]:
    """Cidades unicas (sem repetir por acento/maiuscula/espaco/UF colada) e as
    grafias cruas do banco que pertencem a cada uma."""
    variants: dict[str, set[str]] = {}
    for r in rows(f"SELECT DISTINCT TRIM(COALESCE(cid,'')) AS cid FROM {table}"):
        raw = r["cid"]
        if not raw:
            continue
        canon = consolidacao.canon_city(raw, "")[0]
        variants.setdefault(canon, set()).add(raw.upper())
    cities = sorted(variants, key=lambda x: x)
    return cities, {k: sorted(v) for k, v in variants.items()}


def city_filter_values(table: str, selected: str) -> list[str]:
    """Todas as grafias do banco equivalentes a cidade escolhida no filtro."""
    _, variants = city_options(table)
    canon = consolidacao.canon_city(selected, "")[0]
    return variants.get(canon) or [selected.upper()]


TRANSIENT_PARAMS = {
    "ok",
    "editar",
    "editar_rec",
    "editar_caixa",
    "editar_agenda",
    "editar_ceramica",
    "editar_lab",
}


def with_query(base_path: str, overrides: dict | None = None, remove_keys: list[str] | tuple[str, ...] = ()) -> str:
    overrides = overrides or {}
    remove_set = set(remove_keys or ())
    reset_page = "p" not in overrides
    params: dict[str, str] = {}

    for k, raw in request.args.items():
        if k in TRANSIENT_PARAMS or k in remove_set:
            continue
        if reset_page and k == "p":
            continue
        if raw != "":
            params[k] = raw

    if "sort" in overrides or "dir" in overrides:
        params.pop("ordem", None)

    for k, raw in overrides.items():
        if raw is None or raw == "" or raw is False:
            params.pop(k, None)
        elif raw is True:
            params[k] = "1"
        else:
            params[k] = str(raw)

    qs = urlencode(params)
    return f"{base_path}?{qs}" if qs else base_path


def sort_url(base_path: str, col: str, active_sort: str, active_dir: str, default_dir: str = "asc") -> str:
    next_dir = ("desc" if active_dir == "asc" else "asc") if active_sort == col else default_dir
    return with_query(base_path, {"sort": col, "dir": next_dir})


def aria_sort(col: str, active_sort: str, active_dir: str) -> str:
    if col != active_sort:
        return "none"
    return "ascending" if active_dir == "asc" else "descending"


def sort_glyph(col: str, active_sort: str, active_dir: str) -> str:
    if col != active_sort:
        return "↕"
    return "↑" if active_dir == "asc" else "↓"


app.jinja_env.globals.update(
    with_query=with_query,
    sort_url=sort_url,
    aria_sort=aria_sort,
    sort_glyph=sort_glyph,
)


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def natural_text_key(val) -> tuple:
    s = strip_accents(str(val or "").strip()).casefold()
    if not s:
        return ()
    parts = re.split(r"(\d+)", s)
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts if p)


def resolve_sort(
    allowed: tuple[str, ...],
    default_sort: str,
    default_dir: str,
    legacy_map: dict[str, tuple[str, str]] | None = None,
) -> tuple[str, str]:
    raw_sort = request.args.get("sort", "").strip()
    raw_dir = request.args.get("dir", "").strip()
    if raw_sort in allowed:
        return raw_sort, (raw_dir if raw_dir in ("asc", "desc") else default_dir)
    raw_ordem = request.args.get("ordem", "").strip()
    if legacy_map and raw_ordem in legacy_map:
        return legacy_map[raw_ordem]
    return default_sort, (raw_dir if raw_dir in ("asc", "desc") else default_dir)


def sort_records(items: list[dict], direction: str, kind: str, extractor) -> None:
    """Ordena registros em duas vias mantendo valores vazios/nulos sempre ao final."""
    reverse = direction == "desc"
    if kind == "num":
        items.sort(key=lambda x: (float(extractor(x) or 0), -int(x.get("id") or 0) if reverse else int(x.get("id") or 0)), reverse=reverse)
        return

    non_empty = []
    empty = []
    for item in items:
        v = extractor(item)
        if v is None or str(v).strip() == "":
            empty.append(item)
        else:
            non_empty.append(item)

    if kind == "date":
        non_empty.sort(key=lambda x: (str(extractor(x)).strip(), -int(x.get("id") or 0) if reverse else int(x.get("id") or 0)), reverse=reverse)
    else:
        non_empty.sort(key=lambda x: (natural_text_key(extractor(x)), -int(x.get("id") or 0) if reverse else int(x.get("id") or 0)), reverse=reverse)

    empty.sort(key=lambda x: int(x.get("id") or 0), reverse=True)
    items[:] = non_empty + empty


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
    sort, direction = resolve_sort(
        ("id", "datae", "dentista", "paciente", "servico", "datas", "valor", "obs"),
        "id",
        "desc",
        {
            "recentes": ("id", "desc"),
            "antigos": ("id", "asc"),
            "maior_valor": ("valor", "desc"),
            "menor_valor": ("valor", "asc"),
        },
    )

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

    c = conn()
    try:
        all_matched = [
            enrich_order(dict(r))
            for r in c.execute(SEL_ORDER + where_sql + " ORDER BY o.id DESC", tuple(params)).fetchall()
        ]
        total = len(all_matched)
        total_valor_filtrado = sum(parse_valor(x.get("valor")) for x in all_matched)

        if sort == "id":
            if direction == "asc":
                all_matched.reverse()
        elif sort == "datae":
            sort_records(all_matched, direction, "date", lambda x: x.get("datae"))
        elif sort == "datas":
            sort_records(all_matched, direction, "date", lambda x: x.get("datas"))
        elif sort == "valor":
            sort_records(all_matched, direction, "num", lambda x: parse_valor(x.get("valor")))
        elif sort == "dentista":
            sort_records(all_matched, direction, "text", lambda x: x.get("dentista"))
        elif sort == "paciente":
            sort_records(all_matched, direction, "text", lambda x: x.get("paciente"))
        elif sort == "servico":
            sort_records(all_matched, direction, "text", lambda x: x.get("servico"))
        elif sort == "obs":
            all_matched.sort(
                key=lambda x: (0 if x.get("pendente") else 1, natural_text_key(x.get("obs")), -int(x["id"])),
                reverse=(direction == "desc"),
            )

        page_items = all_matched[offset : offset + page_size]
        mais = (offset + page_size) < total

        pendentes_entrega = c.execute("SELECT COUNT(*) FROM orders WHERE datas IS NULL OR datas = ''").fetchone()[0]
        total_pendentes = c.execute(
            "SELECT COUNT(*) FROM orders WHERE datas IS NULL OR datas = '' OR UPPER(COALESCE(obs,'')) LIKE '%ANDAMENTO%' OR UPPER(COALESCE(obs,'')) LIKE '%PENDENTE%'"
        ).fetchone()[0]
        total_pedidos_all = c.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        faturamento_total = sum(
            parse_valor(x[0]) for x in c.execute("SELECT valor FROM orders").fetchall()
        )
        stats = {
            "totalPedidos": total_pedidos_all,
            "ultimoRegistro": c.execute("SELECT COALESCE(MAX(id), 0) FROM orders").fetchone()[0],
            "pendentesEntrega": pendentes_entrega,
            "totalPendentes": total_pendentes,
            "totalEntregues": max(total_pedidos_all - total_pendentes, 0),
            "faturamentoTotal": faturamento_total,
            "emAndamento": c.execute("SELECT COUNT(*) FROM orders WHERE UPPER(COALESCE(obs,'')) LIKE '%ANDAMENTO%'").fetchone()[0],
            "dentistasAtivos": c.execute("SELECT COUNT(*) FROM dentists").fetchone()[0],
            "pacientesTotal": c.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
        }
        dentistas = [dict(r) for r in c.execute("SELECT id, nome FROM dentists ORDER BY nome").fetchall()]
        cores = [dict(r) for r in c.execute("SELECT id, cor FROM colors WHERE COALESCE(ativo, 1) = 1 ORDER BY id").fetchall()]
        metais = [dict(r) for r in c.execute("SELECT id, desc FROM metals WHERE COALESCE(ativo, 1) = 1 ORDER BY id").fetchall()]
        filter_patient = dict(c.execute("SELECT id, paciente FROM patients WHERE id = ?", (cpac,)).fetchone() or {}) if cpac else None
        filter_dentist = dict(c.execute("SELECT id, nome FROM dentists WHERE id = ?", (cdent,)).fetchone() or {}) if cdent else None
        filter_color = dict(c.execute("SELECT id, cor FROM colors WHERE id = ?", (scor,)).fetchone() or {}) if scor else None
        filter_metal = dict(c.execute("SELECT id, desc FROM metals WHERE id = ?", (cmetal,)).fetchone() or {}) if cmetal else None
    finally:
        c.close()

    return render_template(
        "lista.html",
        nav="pedidos",
        breadcrumb="Livro de Registro",
        page_title="Livro de Registro — Evolução Lab",
        notice=get_notice(),
        r=page_items,
        mais=mais,
        total=total,
        totalValorFiltrado=total_valor_filtrado,
        q=q,
        cdent=cdent,
        cpac=cpac,
        filterPatient=filter_patient or None,
        filterDentist=filter_dentist or None,
        filterColor=filter_color or None,
        filterMetal=filter_metal or None,
        scor=scor,
        cmetal=cmetal,
        de=de,
        ate=ate,
        status=status,
        sort=sort,
        dir=direction,
        pg=pg,
        stats=stats,
        dentistas=dentistas,
        cores=cores,
        metais=metais,
    )


def render_order_form(
    oid: int | None = None,
    preset_cpac: int | None = None,
    preset_svc_id: int | None = None,
    preset_dent_id: int | None = None,
):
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

    preset_service = None
    if not o and preset_svc_id:
        s = rows("SELECT id, COALESCE(desc1,'') AS desc1, COALESCE(desc2,'') AS desc2 FROM order_services WHERE id = ?", (preset_svc_id,))
        if s:
            preset_service = s[0]

    preset_dentist = None
    if not o and preset_dent_id:
        d = rows("SELECT id, nome FROM dentists WHERE id = ?", (preset_dent_id,))
        if d:
            preset_dentist = d[0]

    antagonicos = dedupe_options(rows("SELECT id, anta FROM antagonists ORDER BY id"), "anta")
    ceras = dedupe_options(rows("SELECT id, cera FROM waxes ORDER BY id"), "cera")

    next_order_id = 1
    if not o:
        c_tmp = conn()
        try:
            r = c_tmp.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders").fetchone()
            if r:
                next_order_id = r[0]
        finally:
            c_tmp.close()

    return render_template(
        "form.html",
        nav="pedidos" if o else "novo",
        breadcrumb=f"Livro de Registro / Registro #{o['id']}" if o else f"Livro de Registro / Novo Pedido #{next_order_id}",
        page_title=f"Registro nº {o['id']} — Evolução Lab" if o else f"Novo Pedido nº {next_order_id} — Evolução Lab",
        notice="",
        o=o,
        nextOrderId=next_order_id,
        presetPatient=preset_patient,
        presetService=preset_service,
        presetDentist=preset_dentist,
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
    svc_id = request.args.get("servico_id", type=int) or 0
    dent_id = request.args.get("dentista_id", type=int) or 0
    return render_order_form(None, pac_id or None, svc_id or None, dent_id or None)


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
        return redirect("/?ok=salvo")
    return redirect(f"/nota/{oid}")


@app.post("/pedido/<int:oid>/entregar")
def entregar_pedido(oid: int):
    c = conn()
    try:
        cur = c.execute("SELECT obs FROM orders WHERE id = ?", (oid,)).fetchone()
        if cur:
            c.execute("UPDATE orders SET datas = ? WHERE id = ?", (dt.date.today().isoformat(), oid))
            c.commit()
    finally:
        c.close()
    return redirect(append_ok_param(safe_referer("/"), "entregue"))


@app.post("/pedido/<int:oid>/excluir")
def excluir_pedido(oid: int):
    c = conn()
    try:
        c.execute("DELETE FROM orders WHERE id = ?", (oid,))
        c.commit()
    finally:
        c.close()
    return redirect("/?ok=excluido")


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
    metal = calc_metal(peso_grama, peso_peca)

    return render_template(
        "nota.html",
        o=o,
        debito=debito,
        credito=credito,
        metal=metal,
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
    from reportlab.lib.utils import ImageReader, simpleSplit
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
    metal = calc_metal(peso_grama, peso_peca)
    total = val_serv + metal["valor"] + debito - credito
    formato = request.args.get("formato", "2vias")
    if formato not in ("2vias", "a5", "a4"):
        formato = "2vias"

    lab = get_lab_config()
    page_size = A5 if formato == "a5" else A4
    w, h = page_size

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=page_size)
    pdf.setTitle(f"Nota de Servicos No {oid}")

    # Logotipo (opcional). Se der qualquer problema com a imagem, a nota sai sem ele.
    logo_reader = None
    logo_png = get_logo_bytes()
    if logo_png:
        try:
            logo_reader = ImageReader(io.BytesIO(logo_png))
            logo_reader.getSize()
        except Exception:
            logo_reader = None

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

        # Logotipo no canto superior esquerdo, antes do nome do laboratorio
        title_max_w = box_w - 8 * mm
        if logo_reader is not None:
            max_lw, max_lh = (24 * mm, 15 * mm) if compact else (30 * mm, 19 * mm)
            iw, ih = logo_reader.getSize()
            scale = min(max_lw / iw, max_lh / ih)
            dw, dh = iw * scale, ih * scale
            pdf.drawImage(logo_reader, margin_x + 4 * mm, top_y - 3 * mm - dh,
                          width=dw, height=dh, mask="auto")
            title_max_w = box_w - 2 * (max_lw + 8 * mm)   # texto continua centralizado, sem encostar no logo

        y = top_y - (7 * mm if compact else 9 * mm)
        fs_title = 11.5 if compact else 13
        while fs_title > 8 and pdf.stringWidth(lab["nome"], "Helvetica-Bold", fs_title) > title_max_w:
            fs_title -= 0.5
        pdf.setFont("Helvetica-Bold", fs_title)
        pdf.drawCentredString(w / 2, y, lab["nome"])
        if lab["linhaCompleta"]:
            y -= 4 * mm
            pdf.setFont("Helvetica", 8)
            pdf.drawCentredString(w / 2, y, lab["linhaCompleta"])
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
        pdf.drawString(margin_x + 4 * mm, y, "PREÇO DA GRAMA (R$):")
        pdf.setFont("Helvetica", 8.8 if compact else 9.5)
        grama_disp = f"R$ {peso_grama}" if peso_grama and not peso_grama.startswith("R$") else (peso_grama or "_________")
        pdf.drawString(margin_x + 45 * mm, y, grama_disp)

        pdf.setFont("Helvetica-Bold", 8.2 if compact else 9)
        pdf.drawString(margin_x + 95 * mm, y, "PESO DA PEÇA:")
        pdf.setFont("Helvetica", 8.8 if compact else 9.5)
        peca_disp = f"{peso_peca}g" if peso_peca and not peso_peca.endswith("g") else (peso_peca or "_________")
        pdf.drawString(margin_x + 124 * mm, y, peca_disp)

        if metal["ok"]:
            calc_txt = f"{peso_filter(metal['peso'])}g x R$ {money_filter(metal['preco'])} = R$ {money_filter(metal['valor'])}"
        else:
            calc_txt = "_________"
        draw_row("CÁLCULO DO METAL:", calc_txt)

        specs = [
            f"Cor: {o.get('cor') or '—'}",
            f"Metal: {o.get('metal') or '—'}",
            f"Antag.: {o['antagonico']}" if o.get("antagonico") else "",
            f"Cera: {o['cera']}" if o.get("cera") else "",
        ]
        specs_str = " | ".join([s for s in specs if s])
        draw_row("ESPECIFICAÇÕES:", specs_str)

        y -= 4.5 * mm
        pdf.line(margin_x, y, w - margin_x, y)

        y -= 5.5 * mm
        pdf.setFont("Helvetica-Bold", 8.5 if compact else 9)
        pdf.drawString(margin_x + 4 * mm, y, f"DATA ENTREGA: {br_filter(o.get('datas')) or '-'}")
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"VALOR DO SERVIÇO: R$ {money_filter(val_serv)}")

        # Valor do metal: lado direito, logo abaixo do valor do servico
        y -= 5.2 * mm
        pdf.setFont("Helvetica-Bold", 8.5 if compact else 9)
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"VALOR DO METAL: R$ {money_filter(metal['valor'])}")

        # Credito (esquerda) e debito (direita) na mesma linha
        y -= 5.2 * mm
        pdf.setFont("Helvetica", 8.5 if compact else 9)
        pdf.drawString(margin_x + 4 * mm, y, f"CRÉDITO ANTERIOR: R$ {money_filter(credito)}")
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"DÉBITO ANTERIOR: R$ {money_filter(debito)}")

        y -= 6.5 * mm
        pdf.setFont("Helvetica-Bold", 10 if compact else 11)
        pdf.drawRightString(w - margin_x - 4 * mm, y, f"VALOR TOTAL A PAGAR: R$ {money_filter(total)}")

        # OBS: texto escrito no campo Observacao do pedido (no lugar da assinatura)
        y -= 9 * mm
        obs_txt = " ".join(str(o.get("obs") or "").split())
        fs_obs = 8.8 if compact else 9.5
        line_h = 4.4 * mm if compact else 5 * mm
        text_x = margin_x + 14 * mm
        max_w = (w - margin_x - 4 * mm) - text_x
        pdf.setFont("Helvetica-Bold", 8.5 if compact else 9)
        pdf.drawString(margin_x + 4 * mm, y, "OBS:")
        pdf.setFont("Helvetica", fs_obs)
        obs_lines = simpleSplit(obs_txt, "Helvetica", fs_obs, max_w) if obs_txt else []
        max_lines = max(1, int((y - (bottom_y + 3 * mm)) / line_h) + 1)
        if len(obs_lines) > max_lines:
            obs_lines = obs_lines[:max_lines]
            obs_lines[-1] = obs_lines[-1].rstrip()[:-3] + "..."
        for i, ln in enumerate(obs_lines):
            pdf.drawString(text_x, y - i * line_h, ln)

    if formato == "2vias":
        outer = 10 * mm
        gap = 12 * mm
        each_h = (h - 2 * outer - gap) / 2
        top_box_bottom = outer + each_h + gap
        draw_via(top_box_bottom, each_h, "")

        # Linha pontilhada de corte
        cut_y = outer + each_h + (gap / 2)
        pdf.saveState()
        pdf.setDash(4, 3)
        pdf.setLineWidth(0.7)
        pdf.line(outer, cut_y, w - outer, cut_y)
        pdf.restoreState()
        pdf.setFont("Helvetica", 7)
        pdf.drawCentredString(w / 2, cut_y + 1.5 * mm, "RECORTAR AQUI")

        draw_via(outer, each_h, "")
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
    filtro = request.args.get("f", "todos")
    if filtro not in ("todos", "usados", "sem_uso"):
        filtro = "todos"
    sort, direction = resolve_sort(
        ("id", "desc1", "desc2", "usos", "valor"),
        "id",
        "desc",
        {
            "codigo_desc": ("id", "desc"),
            "usos": ("usos", "desc"),
            "valor": ("valor", "desc"),
            "nome": ("desc1", "asc"),
        },
    )
    editar = request.args.get("editar", type=int) or 0
    edit_service = None
    if editar:
        res = rows("SELECT id, desc1, desc2 FROM order_services WHERE id = ?", (editar,))
        edit_service = res[0] if res else None

    pg = max(request.args.get("p", 1, type=int), 1)
    page_size = 50
    offset = (pg - 1) * page_size

    c = conn()
    try:
        total_catalogo = c.execute("SELECT COUNT(*) FROM order_services").fetchone()[0]
        usage_map: dict[int, tuple[int, float]] = {}
        for o in c.execute("SELECT COALESCE(NULLIF(CAST(codser AS INT), 0), id) AS sid, valor FROM orders").fetchall():
            sid = int(o["sid"] or 0)
            prev_cnt, prev_val = usage_map.get(sid, (0, 0.0))
            usage_map[sid] = (prev_cnt + 1, prev_val + parse_valor(o["valor"]))

        all_services = [
            dict(r)
            for r in c.execute("SELECT id, COALESCE(desc1,'') AS desc1, COALESCE(desc2,'') AS desc2 FROM order_services").fetchall()
        ]
    finally:
        c.close()

    q_lower = q.lower()
    matched = []
    for s in all_services:
        cnt, val = usage_map.get(s["id"], (0, 0.0))
        s["usosCount"] = cnt
        s["totalValor"] = val
        if filtro == "usados" and cnt == 0:
            continue
        if filtro == "sem_uso" and cnt > 0:
            continue
        if q_lower:
            if not (str(s["id"]) == q or q_lower in s["desc1"].lower() or q_lower in s["desc2"].lower()):
                continue
        matched.append(s)

    if sort == "desc1":
        sort_records(matched, direction, "text", lambda x: x.get("desc1"))
    elif sort == "desc2":
        sort_records(matched, direction, "text", lambda x: x.get("desc2"))
    elif sort == "usos":
        sort_records(matched, direction, "num", lambda x: x.get("usosCount") or 0)
    elif sort == "valor":
        sort_records(matched, direction, "num", lambda x: x.get("totalValor") or 0)
    else:
        sort_records(matched, direction, "num", lambda x: x.get("id") or 0)

    summary = {
        "totalCatalogo": total_catalogo,
        "comPedidos": sum(1 for x in matched if x["usosCount"] > 0),
        "totalUsos": sum(x["usosCount"] for x in matched),
        "totalValor": sum(x["totalValor"] for x in matched),
    }
    total = len(matched)
    items = matched[offset : offset + page_size]

    return render_template(
        "servicos.html",
        nav="servicos",
        breadcrumb="Peças e Serviços",
        page_title="Peças e Serviços — Evolução Lab",
        notice=get_notice(),
        q=q,
        filtro=filtro,
        sort=sort,
        dir=direction,
        pg=pg,
        rows=items,
        total=total,
        mais=(offset + page_size) < total,
        summary=summary,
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
    return redirect("/servicos?ok=salvo")


@app.post("/servicos/<int:sid>/excluir")
def excluir_servico(sid: int):
    c = conn()
    try:
        c.execute("DELETE FROM order_services WHERE id = ?", (sid,))
        c.commit()
    finally:
        c.close()
    return redirect(append_ok_param(safe_referer("/servicos"), "excluido"))


# ---------------------------------------------------------------------------
# Rotas: Dentistas e Relatorio por Cliente
# ---------------------------------------------------------------------------
@app.route("/dentistas")
def dentistas():
    q = request.args.get("q", "").strip()
    cid = request.args.get("cid", "").strip()
    raw_status = request.args.get("status", "")
    if raw_status in ("pendentes", "sem_pendentes"):
        status = raw_status
    elif request.args.get("pendentes") == "1":
        status = "pendentes"
    else:
        status = "todos"

    sort, direction = resolve_sort(
        ("id", "nome", "cidade", "pedidos", "pendentes", "ultimo", "faturamento"),
        "nome",
        "asc",
        {
            "nome": ("nome", "asc"),
            "codigo": ("id", "asc"),
            "pedidos": ("pedidos", "desc"),
            "faturamento": ("faturamento", "desc"),
        },
    )

    editar = request.args.get("editar", type=int) or 0
    edit_dentist = None
    if editar:
        res = rows("SELECT * FROM dentists WHERE id = ?", (editar,))
        edit_dentist = res[0] if res else None

    cidades, _ = city_options("dentists")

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
        _vals = city_filter_values("dentists", cid)
        sql += " AND UPPER(TRIM(COALESCE(d.cid,''))) IN (" + ",".join("?" for _ in _vals) + ")"
        params.extend(_vals)
    if q:
        num = int(q) if q.isdigit() else -1
        like = f"%{q}%"
        sql += " AND (d.id = ? OR d.nome LIKE ? OR d.cid LIKE ? OR d.fone LIKE ? OR d.coml LIKE ?)"
        params.extend([num, like, like, like, like])
    sql += " GROUP BY d.id ORDER BY d.nome"

    items = rows(sql, tuple(params))
    totals_map: dict[int, float] = {}
    total_faturado_geral = 0.0
    for o in rows("SELECT CAST(cdent AS INT) AS cdent, valor FROM orders"):
        val = parse_valor(o["valor"])
        totals_map[o["cdent"]] = totals_map.get(o["cdent"], 0.0) + val
        total_faturado_geral += val
    for item in items:
        item["totalValor"] = totals_map.get(item["id"], 0.0)
        item["pendentesCount"] = int(item.get("pendentesCount") or 0)

    if status == "pendentes":
        items = [x for x in items if x["pendentesCount"] > 0]
    elif status == "sem_pendentes":
        items = [x for x in items if x["pendentesCount"] == 0]

    if sort == "id":
        sort_records(items, direction, "num", lambda x: x.get("id") or 0)
    elif sort == "cidade":
        sort_records(items, direction, "text", lambda x: x.get("cid"))
    elif sort == "pedidos":
        sort_records(items, direction, "num", lambda x: x.get("totalPedidos") or 0)
    elif sort == "pendentes":
        sort_records(items, direction, "num", lambda x: x.get("pendentesCount") or 0)
    elif sort == "ultimo":
        sort_records(items, direction, "date", lambda x: x.get("ultimoPedido"))
    elif sort == "faturamento":
        sort_records(items, direction, "num", lambda x: x.get("totalValor") or 0)
    else:
        sort_records(items, direction, "text", lambda x: x.get("nome"))

    total_dentistas = rows("SELECT COUNT(*) AS cnt FROM dentists")[0]["cnt"]
    summary = {
        "totalDentistas": total_dentistas,
        "dentistasComPendentes": sum(1 for x in items if x["pendentesCount"] > 0),
        "totalPedidos": sum(int(x.get("totalPedidos") or 0) for x in items),
        "totalPendentes": sum(x["pendentesCount"] for x in items),
        "totalFaturado": sum(x["totalValor"] for x in items),
        "totalFaturadoGeral": total_faturado_geral,
    }

    return render_template(
        "dentistas.html",
        nav="dentistas",
        breadcrumb="Dentistas e Clientes",
        page_title="Dentistas — Evolução Lab",
        notice=get_notice(),
        q=q,
        cid=cid,
        status=status,
        sort=sort,
        dir=direction,
        cidades=cidades,
        dentistas=items,
        summary=summary,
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
            consolidacao.canon_city(f.get("cid"), f.get("uf"))[0],
            consolidacao.canon_city(f.get("cid"), f.get("uf"))[1],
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
    return redirect("/dentistas?ok=salvo")


@app.route("/dentistas/<int:did>/relatorio")
def dentista_relatorio(did: int):
    res = rows("SELECT * FROM dentists WHERE id = ?", (did,))
    if not res:
        abort(404)
    dentist = res[0]
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "todos")
    if status not in ("todos", "pendentes", "entregues"):
        status = "todos"
    sort, direction = resolve_sort(
        ("id", "datae", "paciente", "servico", "datas", "valor", "obs"),
        "id",
        "desc",
    )

    sql = SEL_ORDER + " WHERE CAST(o.cdent AS INT) = ?"
    params: list = [did]
    if de:
        sql += " AND COALESCE(NULLIF(o.datas,''), o.datae, '') >= ?"
        params.append(de)
    if ate:
        sql += " AND (COALESCE(NULLIF(o.datas,''), o.datae, '') != '' AND COALESCE(NULLIF(o.datas,''), o.datae, '') <= ?)"
        params.append(ate)
    if status == "pendentes":
        sql += " AND (o.datas IS NULL OR o.datas = '' OR UPPER(COALESCE(o.obs,'')) LIKE '%ANDAMENTO%' OR UPPER(COALESCE(o.obs,'')) LIKE '%PENDENTE%')"
    elif status == "entregues":
        sql += " AND (o.datas IS NOT NULL AND o.datas != '' AND UPPER(COALESCE(o.obs,'')) NOT LIKE '%ANDAMENTO%' AND UPPER(COALESCE(o.obs,'')) NOT LIKE '%PENDENTE%')"
    if q:
        like = f"%{q}%"
        num = int(q) if q.isdigit() else -1
        sql += " AND (o.id = ? OR CAST(o.cpac AS INT) = ? OR p.paciente LIKE ? OR s.desc1 LIKE ? OR s.desc2 LIKE ? OR o.obs LIKE ?)"
        params.extend([num, num, like, like, like, like])
    sql += " ORDER BY o.id DESC"

    orders = [enrich_order(x) for x in rows(sql, tuple(params))]
    if sort == "id":
        if direction == "asc":
            orders.reverse()
    elif sort == "datae":
        sort_records(orders, direction, "date", lambda x: x.get("datae"))
    elif sort == "datas":
        sort_records(orders, direction, "date", lambda x: x.get("datas"))
    elif sort == "valor":
        sort_records(orders, direction, "num", lambda x: parse_valor(x.get("valor")))
    elif sort == "paciente":
        sort_records(orders, direction, "text", lambda x: x.get("paciente"))
    elif sort == "servico":
        sort_records(orders, direction, "text", lambda x: x.get("servico"))
    elif sort == "obs":
        orders.sort(
            key=lambda x: (0 if x.get("pendente") else 1, natural_text_key(x.get("obs")), -int(x["id"])),
            reverse=(direction == "desc"),
        )

    total_valor = sum(parse_valor(o.get("valor")) for o in orders)
    pendentes_valor = sum(parse_valor(o.get("valor")) for o in orders if o["pendente"])
    entregues_valor = sum(parse_valor(o.get("valor")) for o in orders if not o["pendente"])
    pendentes_count = sum(1 for o in orders if o["pendente"])
    entregues_count = len(orders) - pendentes_count
    summary = {
        "totalOrders": len(orders),
        "pendentesCount": pendentes_count,
        "pendentesValor": pendentes_valor,
        "entreguesCount": entregues_count,
        "entreguesValor": entregues_valor,
    }
    return render_template(
        "dentista_relatorio.html",
        nav="dentistas",
        breadcrumb=f"Dentistas / {dentist['nome']}",
        page_title=f"Serviços · {dentist['nome']} — Evolução Lab",
        notice=get_notice(),
        dentist=dentist,
        orders=orders,
        totalValor=total_valor,
        summary=summary,
        de=de,
        ate=ate,
        q=q,
        status=status,
        sort=sort,
        dir=direction,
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
    sort, direction = resolve_sort(
        ("id", "paciente", "pedidos", "valor", "ultimo"),
        "id",
        "desc",
        {
            "codigo_desc": ("id", "desc"),
            "nome": ("paciente", "asc"),
            "pedidos": ("pedidos", "desc"),
            "valor": ("valor", "desc"),
        },
    )

    editar = request.args.get("editar", type=int) or 0
    edit_patient = None
    if editar:
        res = rows("SELECT id, paciente FROM patients WHERE id = ?", (editar,))
        edit_patient = res[0] if res else None

    pg = max(request.args.get("p", 1, type=int), 1)
    page_size = 50
    offset = (pg - 1) * page_size

    c = conn()
    try:
        total_cadastro = c.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        agg: dict[int, tuple[int, float, str | None]] = {}
        for o in c.execute("SELECT CAST(cpac AS INT) AS cpac, valor, datas, datae FROM orders").fetchall():
            pid = int(o["cpac"] or 0)
            if pid <= 0:
                continue
            prev_cnt, prev_val, prev_last = agg.get(pid, (0, 0.0, None))
            d_cand = (o["datas"] or o["datae"] or "").strip() or None
            next_last = prev_last
            if d_cand and (not prev_last or d_cand > prev_last):
                next_last = d_cand
            agg[pid] = (prev_cnt + 1, prev_val + parse_valor(o["valor"]), next_last)

        all_patients = [dict(r) for r in c.execute("SELECT id, paciente FROM patients").fetchall()]
    finally:
        c.close()

    q_lower = q.lower()
    matched = []
    for p in all_patients:
        cnt, val, ultimo = agg.get(p["id"], (0, 0.0, None))
        p["totalPedidos"] = cnt
        p["totalValor"] = val
        p["ultimoPedido"] = ultimo
        if filtro == "com_pedidos" and cnt == 0:
            continue
        if filtro == "sem_pedidos" and cnt > 0:
            continue
        if q_lower:
            if q.isdigit():
                if not (p["id"] == int(q) or str(p["id"]).startswith(q) or q_lower in (p["paciente"] or "").lower()):
                    continue
            elif q_lower not in (p["paciente"] or "").lower():
                continue
        matched.append(p)

    if sort == "paciente":
        sort_records(matched, direction, "text", lambda x: x.get("paciente"))
    elif sort == "pedidos":
        sort_records(matched, direction, "num", lambda x: x.get("totalPedidos") or 0)
    elif sort == "valor":
        sort_records(matched, direction, "num", lambda x: x.get("totalValor") or 0)
    elif sort == "ultimo":
        sort_records(matched, direction, "date", lambda x: x.get("ultimoPedido"))
    else:
        sort_records(matched, direction, "num", lambda x: x.get("id") or 0)

    summary = {
        "totalCadastro": total_cadastro,
        "comPedidos": sum(1 for x in matched if x["totalPedidos"] > 0),
        "semPedidos": sum(1 for x in matched if x["totalPedidos"] == 0),
        "totalPedidos": sum(x["totalPedidos"] for x in matched),
        "totalFaturado": sum(x["totalValor"] for x in matched),
    }
    total = len(matched)
    items = matched[offset : offset + page_size]

    return render_template(
        "pacientes.html",
        nav="pacientes",
        breadcrumb="Pacientes",
        page_title="Pacientes — Evolução Lab",
        notice=get_notice(),
        q=q,
        filtro=filtro,
        sort=sort,
        dir=direction,
        pg=pg,
        rows=items,
        total=total,
        mais=(offset + page_size) < total,
        summary=summary,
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
    return redirect("/pacientes?ok=salvo")


@app.post("/pacientes/<int:pid>/excluir")
def excluir_paciente(pid: int):
    c = conn()
    try:
        c.execute("DELETE FROM patients WHERE id = ?", (pid,))
        c.commit()
    finally:
        c.close()
    return redirect(append_ok_param(safe_referer("/pacientes"), "excluido"))


# ---------------------------------------------------------------------------
# Rotas: Tabelas Tecnicas (Edicao, Filtro e Ativar/Ocultar)
# ---------------------------------------------------------------------------
@app.route("/tabelas")
def tabelas():
    q = request.args.get("q", "").strip()
    q_lower = q.lower()
    status = request.args.get("status", "todos")
    if status not in ("todos", "ativos", "ocultos"):
        status = "todos"
    secao = request.args.get("secao", "todas")
    if secao not in ("todas", "cor", "metal", "forma", "anta", "cera"):
        secao = "todas"
    sort, direction = resolve_sort(("id", "nome", "ativo"), "id", "asc")

    all_colors = rows("SELECT id, cor, COALESCE(ativo, 1) AS ativo FROM colors ORDER BY id")
    all_metals = rows("SELECT id, desc, COALESCE(ativo, 1) AS ativo FROM metals ORDER BY id")
    all_forms = rows("SELECT id, desc, COALESCE(ativo, 1) AS ativo FROM e10_misc ORDER BY id")
    all_antagonists = dedupe_options(rows("SELECT id, anta FROM antagonists ORDER BY id"), "anta")
    all_waxes = dedupe_options(rows("SELECT id, cera FROM waxes ORDER BY id"), "cera")

    def match_status(ativo_val) -> bool:
        b = bool(ativo_val)
        return True if status == "todos" else (b if status == "ativos" else not b)

    def sort_lookup_list(items: list[dict], name_field: str, has_ativo: bool = True) -> list[dict]:
        if sort == "nome":
            sort_records(items, direction, "text", lambda x: x.get(name_field))
        elif sort == "ativo" and has_ativo:
            items.sort(
                key=lambda x: (0 if bool(x.get("ativo", 1)) else 1, int(x.get("id") or 0)),
                reverse=(direction == "desc"),
            )
        else:
            sort_records(items, direction, "num", lambda x: x.get("id") or 0)
        return items

    lookups = {
        "colors": sort_lookup_list([c for c in all_colors if match_status(c["ativo"]) and (not q_lower or q_lower in (c["cor"] or "").lower() or str(c["id"]) == q_lower)], "cor"),
        "metals": sort_lookup_list([m for m in all_metals if match_status(m["ativo"]) and (not q_lower or q_lower in (m["desc"] or "").lower() or str(m["id"]) == q_lower)], "desc"),
        "paymentMethods": sort_lookup_list([f for f in all_forms if match_status(f["ativo"]) and (not q_lower or q_lower in (f["desc"] or "").lower() or str(f["id"]) == q_lower)], "desc"),
        "antagonists": sort_lookup_list([a for a in all_antagonists if status != "ocultos" and (not q_lower or q_lower in (a["anta"] or "").lower() or str(a["id"]) == q_lower)], "anta", False),
        "waxes": sort_lookup_list([w for w in all_waxes if status != "ocultos" and (not q_lower or q_lower in (w["cera"] or "").lower() or str(w["id"]) == q_lower)], "cera", False),
    }
    tab_summary = {
        "totalCores": len(all_colors),
        "coresAtivas": sum(1 for c in all_colors if c["ativo"]),
        "totalMetais": len(all_metals),
        "metaisAtivos": sum(1 for m in all_metals if m["ativo"]),
        "totalFormas": len(all_forms),
        "formasAtivas": sum(1 for f in all_forms if f["ativo"]),
        "totalAnta": len(all_antagonists),
        "totalCera": len(all_waxes),
        "totalOcultos": sum(1 for c in all_colors if not c["ativo"])
        + sum(1 for m in all_metals if not m["ativo"])
        + sum(1 for f in all_forms if not f["ativo"]),
    }
    return render_template(
        "tabelas.html",
        nav="tabelas",
        breadcrumb="Tabelas Técnicas",
        page_title="Tabelas Técnicas — Evolução Lab",
        notice=get_notice(),
        q=q,
        status=status,
        secao=secao,
        sort=sort,
        dir=direction,
        editarLab=request.args.get("editar_lab") == "1",
        editarLogo=request.args.get("editar_logo") == "1",
        tabSummary=tab_summary,
        lookups=lookups,
    )


@app.post("/lab/salvar")
def salvar_lab():
    save_lab_config(
        request.form.get("nome", ""),
        request.form.get("endereco", ""),
        request.form.get("cidadeUf", ""),
        request.form.get("telefone", ""),
    )
    target = safe_referer("/tabelas")
    parsed = urlsplit(target)
    qs = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k != "editar_lab"]
    qs_dict = dict(qs)
    qs_dict["ok"] = "salvo"
    return redirect(urlunsplit(("", "", parsed.path, urlencode(qs_dict), "")))


def redirect_tabelas(codigo: str, abrir_logo: bool = True):
    parsed = urlsplit(safe_referer("/tabelas"))
    qs = {k: v for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k not in ("ok", "editar_logo")}
    qs["ok"] = codigo
    if abrir_logo:
        qs["editar_logo"] = "1"
    return redirect(urlunsplit(("", "", parsed.path, urlencode(qs), "")))


@app.get("/lab/logo")
def servir_logo():
    png = get_logo_bytes()
    if not png:
        abort(404)
    resp = send_file(io.BytesIO(png), mimetype="image/png")
    # a URL leva ?v=<versao>; ao trocar o logo a URL muda, entao pode guardar em cache
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@app.post("/lab/logo")
def enviar_logo():
    arquivo = request.files.get("logo")
    if not arquivo or not arquivo.filename:
        return redirect_tabelas("logo_sem_arquivo")
    try:
        png = prepare_logo_png(arquivo.read(LOGO_MAX_BYTES + 1))
    except ValueError as erro:
        codigos = {"vazio": "logo_sem_arquivo", "grande": "logo_grande", "nao_png": "logo_nao_png"}
        return redirect_tabelas(codigos.get(str(erro), "logo_invalido"))
    save_logo_bytes(png)
    return redirect_tabelas("logo_salvo")


@app.post("/lab/logo/remover")
def remover_logo():
    delete_logo()
    return redirect_tabelas("logo_removido", abrir_logo=False)


@app.errorhandler(413)
def arquivo_grande_demais(_erro):
    return redirect_tabelas("logo_grande")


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
    return redirect(append_ok_param(safe_referer("/tabelas"), "salvo"))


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
    return redirect(append_ok_param(safe_referer("/tabelas"), "alternado"))


# ---------------------------------------------------------------------------
# Rotas: Financeiro (Contas a Receber + Livro Caixa)
# ---------------------------------------------------------------------------
@app.route("/financeiro")
def financeiro():
    tab = "caixa" if request.args.get("tab") == "caixa" else "receber"
    q = request.args.get("q", "").strip()
    rec_filter = request.args.get("f", "todos")
    if rec_filter not in ("todos", "abertos", "pagos", "vencidos"):
        rec_filter = "todos"
    ccli = request.args.get("ccli", 0, type=int) or 0
    cfor = request.args.get("cfor", 0, type=int) or 0
    cod_filter = request.args.get("cod", 0, type=int) or 0
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()
    hoje = dt.date.today().isoformat()

    rec_sort, rec_dir = resolve_sort(
        ("id", "venc", "cliente", "forma", "ref", "valor", "status"),
        "id",
        "desc",
        {
            "recentes": ("id", "desc"),
            "vencimento": ("venc", "asc"),
            "maior_valor": ("valor", "desc"),
        },
    )
    led_sort, led_dir = resolve_sort(
        ("id", "data", "cod", "desc1", "valor"),
        "id",
        "desc",
        {
            "recentes": ("id", "desc"),
            "data": ("data", "desc"),
            "maior_valor": ("valor", "desc"),
        },
    )

    edit_rec_id = request.args.get("editar_rec", 0, type=int) or 0
    edit_caixa_id = request.args.get("editar_caixa", 0, type=int) or 0

    rec_where = ["1=1"]
    rec_params: list = []
    if rec_filter == "abertos":
        rec_where.append("(r.datapg IS NULL OR r.datapg = '')")
    elif rec_filter == "pagos":
        rec_where.append("(r.datapg IS NOT NULL AND r.datapg != '')")
    elif rec_filter == "vencidos":
        rec_where.append("((r.datapg IS NULL OR r.datapg = '') AND COALESCE(r.venc,'') != '' AND r.venc < ?)")
        rec_params.append(hoje)

    if ccli and tab == "receber":
        rec_where.append("CAST(r.ccli AS INT) = ?")
        rec_params.append(ccli)
    if cfor and tab == "receber":
        rec_where.append("CAST(r.cfor AS INT) = ?")
        rec_params.append(cfor)
    if de and tab == "receber":
        rec_where.append("COALESCE(NULLIF(r.venc,''), r.data, '') >= ?")
        rec_params.append(de)
    if ate and tab == "receber":
        rec_where.append("(COALESCE(NULLIF(r.venc,''), r.data, '') != '' AND COALESCE(NULLIF(r.venc,''), r.data, '') <= ?)")
        rec_params.append(ate)
    if q and tab == "receber":
        like = f"%{q}%"
        num = int(q) if q.isdigit() else -1
        rec_where.append("(r.id = ? OR d.nome LIKE ? OR m.desc LIKE ? OR r.ref LIKE ?)")
        rec_params.extend([num, like, like, like])

    rec_sql = (
        "SELECT r.*, COALESCE(d.nome, '') AS cliente, COALESCE(m.desc, '') AS forma "
        "FROM receivables r "
        "LEFT JOIN dentists d ON d.id = CAST(r.ccli AS INT) "
        "LEFT JOIN e10_misc m ON m.id = CAST(r.cfor AS INT) "
        "WHERE " + " AND ".join(rec_where) + " ORDER BY r.id DESC"
    )
    receivables = rows(rec_sql, tuple(rec_params))

    def rec_status_rank(r: dict) -> int:
        if r.get("datapg"):
            return 2
        if r.get("venc") and str(r.get("venc")) < hoje:
            return 0
        return 1

    if rec_sort == "venc":
        sort_records(receivables, rec_dir, "date", lambda x: x.get("venc"))
    elif rec_sort == "cliente":
        sort_records(receivables, rec_dir, "text", lambda x: x.get("cliente"))
    elif rec_sort == "forma":
        sort_records(receivables, rec_dir, "text", lambda x: x.get("forma"))
    elif rec_sort == "ref":
        sort_records(receivables, rec_dir, "text", lambda x: x.get("ref"))
    elif rec_sort == "valor":
        sort_records(receivables, rec_dir, "num", lambda x: parse_valor(x.get("valorl") or x.get("valorv")))
    elif rec_sort == "status":
        receivables.sort(
            key=lambda x: (rec_status_rank(x), str(x.get("datapg") or x.get("venc") or ""), -int(x["id"])),
            reverse=(rec_dir == "desc"),
        )
    elif rec_dir == "asc":
        receivables.reverse()

    total_aberto = 0.0
    count_aberto = 0
    total_pago = 0.0
    count_pago = 0
    total_vencido = 0.0
    count_vencido = 0
    for r in receivables:
        val = parse_valor(r.get("valorl") or r.get("valorv"))
        if r.get("datapg"):
            total_pago += val
            count_pago += 1
        else:
            total_aberto += val
            count_aberto += 1
            if r.get("venc") and str(r.get("venc")) < hoje:
                total_vencido += val
                count_vencido += 1

    led_where = ["1=1"]
    led_params: list = []
    if cod_filter and tab == "caixa":
        led_where.append("CAST(cod AS INT) = ?")
        led_params.append(cod_filter)
    if de and tab == "caixa":
        led_where.append("COALESCE(data, '') >= ?")
        led_params.append(de)
    if ate and tab == "caixa":
        led_where.append("(COALESCE(data, '') != '' AND COALESCE(data, '') <= ?)")
        led_params.append(ate)
    if q and tab == "caixa":
        like = f"%{q}%"
        led_where.append("(CAST(id AS TEXT) LIKE ? OR desc1 LIKE ? OR desc2 LIKE ?)")
        led_params.extend([like, like, like])

    entries = rows("SELECT * FROM ledger WHERE " + " AND ".join(led_where) + " ORDER BY id DESC", tuple(led_params))
    if led_sort == "data":
        sort_records(entries, led_dir, "date", lambda x: x.get("data"))
    elif led_sort == "cod":
        sort_records(entries, led_dir, "num", lambda x: int(x.get("cod") or 1))
    elif led_sort == "desc1":
        sort_records(entries, led_dir, "text", lambda x: x.get("desc1"))
    elif led_sort == "valor":
        sort_records(entries, led_dir, "num", lambda x: float(x.get("valor") or 0))
    elif led_dir == "asc":
        entries.reverse()

    total_entradas = sum(float(x.get("valor") or 0) for x in entries if int(x.get("cod") or 1) == 1)
    total_saidas = sum(float(x.get("valor") or 0) for x in entries if int(x.get("cod") or 1) == 2)
    count_entradas = sum(1 for x in entries if int(x.get("cod") or 1) == 1)
    count_saidas = sum(1 for x in entries if int(x.get("cod") or 1) == 2)

    edit_rec = None
    if edit_rec_id:
        r = rows("SELECT * FROM receivables WHERE id = ?", (edit_rec_id,))
        edit_rec = r[0] if r else None

    edit_ledger = None
    if edit_caixa_id:
        l = rows("SELECT * FROM ledger WHERE id = ?", (edit_caixa_id,))
        edit_ledger = l[0] if l else None

    filter_cli_dentist = None
    if ccli:
        fc = rows("SELECT id, nome FROM dentists WHERE id = ?", (ccli,))
        filter_cli_dentist = fc[0] if fc else None

    filter_forma = None
    if cfor:
        ff = rows("SELECT id, desc FROM e10_misc WHERE id = ?", (cfor,))
        filter_forma = ff[0] if ff else None

    active_sort = led_sort if tab == "caixa" else rec_sort
    active_dir = led_dir if tab == "caixa" else rec_dir

    return render_template(
        "financeiro.html",
        nav="financeiro",
        breadcrumb="Financeiro / Livro Caixa" if tab == "caixa" else "Financeiro / Contas a Receber",
        page_title="Financeiro e Livro Caixa — Evolução Lab",
        notice=get_notice(),
        tab=tab,
        q=q,
        recFilter=rec_filter,
        ccli=ccli,
        cfor=cfor,
        filterCliDentist=filter_cli_dentist,
        filterForma=filter_forma,
        codFilter=cod_filter,
        de=de,
        ate=ate,
        sort=active_sort,
        dir=active_dir,
        hoje=hoje,
        receivables=receivables,
        recTotals={
            "totalGeral": total_aberto + total_pago,
            "totalAberto": total_aberto,
            "countAberto": count_aberto,
            "totalPago": total_pago,
            "countPago": count_pago,
            "totalVencido": total_vencido,
            "countVencido": count_vencido,
        },
        editReceivable=edit_rec,
        editLedger=edit_ledger,
        ledger={
            "entries": entries,
            "totalEntradas": total_entradas,
            "totalSaidas": total_saidas,
            "countEntradas": count_entradas,
            "countSaidas": count_saidas,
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
    return redirect("/financeiro?tab=receber&ok=salvo")


@app.post("/financeiro/receber/<int:rid>/baixar")
def baixar_receber(rid: int):
    c = conn()
    try:
        c.execute("UPDATE receivables SET datapg = ? WHERE id = ?", (dt.date.today().isoformat(), rid))
        c.commit()
    finally:
        c.close()
    return redirect(append_ok_param(safe_referer("/financeiro?tab=receber"), "baixado"))


@app.post("/financeiro/receber/<int:rid>/excluir")
def excluir_receber(rid: int):
    c = conn()
    try:
        c.execute("DELETE FROM receivables WHERE id = ?", (rid,))
        c.commit()
    finally:
        c.close()
    return redirect(append_ok_param(safe_referer("/financeiro?tab=receber"), "excluido"))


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
    return redirect("/financeiro?tab=caixa&ok=salvo")


@app.post("/financeiro/caixa/<int:lid>/excluir")
def excluir_caixa(lid: int):
    c = conn()
    try:
        c.execute("DELETE FROM ledger WHERE id = ?", (lid,))
        c.commit()
    finally:
        c.close()
    return redirect(append_ok_param(safe_referer("/financeiro?tab=caixa"), "excluido"))


# ---------------------------------------------------------------------------
# Rotas: Agenda, Telefones e Queima de Ceramica
# ---------------------------------------------------------------------------
@app.route("/agenda")
def agenda():
    q = request.args.get("q", "").strip()
    cid = request.args.get("cid", "").strip()
    only_cel = request.args.get("cel") == "1"
    cdent = request.args.get("dentista", 0, type=int) or 0
    ccor = request.args.get("cor", 0, type=int) or 0
    de = request.args.get("de", "").strip()
    ate = request.args.get("ate", "").strip()
    tab = request.args.get("tab", "agenda")
    if tab not in ("agenda", "telefones", "ceramica"):
        tab = "agenda"
    hoje = dt.date.today().isoformat()

    ag_sort, ag_dir = resolve_sort(("id", "data", "hora", "desc1"), "id", "desc")
    con_sort, con_dir = resolve_sort(("nome", "cid", "obs"), "nome", "asc")
    cer_sort, cer_dir = resolve_sort(("id", "reg", "dentista", "paciente", "cor", "desc1"), "id", "desc")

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
    if de and tab == "agenda":
        ag_where.append("COALESCE(data, '') >= ?")
        ag_params.append(de)
    if ate and tab == "agenda":
        ag_where.append("(COALESCE(data, '') != '' AND COALESCE(data, '') <= ?)")
        ag_params.append(ate)
    if q and tab == "agenda":
        like = f"%{q}%"
        ag_where.append("(desc1 LIKE ? OR desc2 LIKE ? OR desc3 LIKE ?)")
        ag_params.extend([like, like, like])
    agenda_items = rows("SELECT * FROM agenda WHERE " + " AND ".join(ag_where) + " ORDER BY id DESC", tuple(ag_params))
    if ag_sort == "data":
        sort_records(agenda_items, ag_dir, "date", lambda x: x.get("data"))
    elif ag_sort == "hora":
        sort_records(agenda_items, ag_dir, "num", lambda x: float(x.get("hora") or 0))
    elif ag_sort == "desc1":
        sort_records(agenda_items, ag_dir, "text", lambda x: x.get("desc1"))
    elif ag_dir == "asc":
        agenda_items.reverse()

    c_where = ["1=1"]
    c_params: list = []
    if cid and tab == "telefones":
        _vals = city_filter_values("contacts", cid)
        c_where.append("UPPER(TRIM(COALESCE(cid,''))) IN (" + ",".join("?" for _ in _vals) + ")")
        c_params.extend(_vals)
    if only_cel and tab == "telefones":
        c_where.append("TRIM(COALESCE(fonece,'')) != ''")
    if q and tab == "telefones":
        like = f"%{q}%"
        c_where.append("(nome LIKE ? OR cid LIKE ? OR foner LIKE ? OR fonec LIKE ? OR fonece LIKE ? OR obs LIKE ?)")
        c_params.extend([like, like, like, like, like, like])
    contacts = rows("SELECT * FROM contacts WHERE " + " AND ".join(c_where) + " ORDER BY nome", tuple(c_params))
    if con_sort == "cid":
        sort_records(contacts, con_dir, "text", lambda x: x.get("cid"))
    elif con_sort == "obs":
        sort_records(contacts, con_dir, "text", lambda x: x.get("obs"))
    else:
        sort_records(contacts, con_dir, "text", lambda x: x.get("nome"))

    cer_where = ["1=1"]
    cer_params: list = []
    if cdent and tab == "ceramica":
        cer_where.append("CAST(e.cdent AS INT) = ?")
        cer_params.append(cdent)
    if ccor and tab == "ceramica":
        cer_where.append("CAST(e.ccor AS INT) = ?")
        cer_params.append(ccor)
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
    if cer_sort == "reg":
        sort_records(ceramics, cer_dir, "num", lambda x: int(x.get("reg") or 0))
    elif cer_sort == "dentista":
        sort_records(ceramics, cer_dir, "text", lambda x: x.get("dentista"))
    elif cer_sort == "paciente":
        sort_records(ceramics, cer_dir, "text", lambda x: x.get("paciente"))
    elif cer_sort == "cor":
        sort_records(ceramics, cer_dir, "text", lambda x: x.get("cor"))
    elif cer_sort == "desc1":
        sort_records(ceramics, cer_dir, "text", lambda x: x.get("desc1"))
    elif cer_dir == "asc":
        ceramics.reverse()

    contact_cidades, _ = city_options("contacts")

    agenda_summary = {
        "total": len(agenda_items),
        "hojeCount": sum(1 for a in agenda_items if a.get("data") == hoje),
        "futurosCount": sum(1 for a in agenda_items if a.get("data") and str(a.get("data")) >= hoje),
    }
    contacts_summary = {
        "total": len(contacts),
        "cidadesCount": len(contact_cidades),
        "comCelularCount": sum(1 for c in contacts if str(c.get("fonece") or "").strip()),
    }
    ceramics_summary = {
        "total": len(ceramics),
        "comPedidoCount": sum(1 for k in ceramics if int(k.get("reg") or 0) > 0),
        "comCorCount": sum(1 for k in ceramics if bool(k.get("cor"))),
    }

    filter_dentist = None
    if cdent:
        fd = rows("SELECT id, nome FROM dentists WHERE id = ?", (cdent,))
        filter_dentist = fd[0] if fd else None
    filter_color = None
    if ccor:
        fc = rows("SELECT id, cor FROM colors WHERE id = ?", (ccor,))
        filter_color = fc[0] if fc else None

    active_sort = con_sort if tab == "telefones" else cer_sort if tab == "ceramica" else ag_sort
    active_dir = con_dir if tab == "telefones" else cer_dir if tab == "ceramica" else ag_dir

    return render_template(
        "agenda.html",
        nav="agenda",
        breadcrumb={
            "agenda": "Agenda e Fones / Compromissos",
            "telefones": "Agenda e Fones / Telefones",
            "ceramica": "Agenda e Fones / Queima de Cerâmica",
        }[tab],
        page_title="Agenda, Telefones e Cerâmica — Evolução Lab",
        notice=get_notice(),
        tab=tab,
        q=q,
        cid=cid,
        onlyCel=only_cel,
        cdent=cdent,
        ccor=ccor,
        filterDentist=filter_dentist,
        filterColor=filter_color,
        de=de,
        ate=ate,
        sort=active_sort,
        dir=active_dir,
        hoje=hoje,
        agenda=agenda_items,
        agendaSummary=agenda_summary,
        editAgenda=edit_agenda,
        contacts=contacts,
        contactsSummary=contacts_summary,
        contactCidades=contact_cidades,
        editContact=edit_contact,
        ceramics=ceramics,
        ceramicsSummary=ceramics_summary,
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
    return redirect("/agenda?tab=agenda&ok=salvo")


@app.post("/agenda/<int:aid>/excluir")
def excluir_agenda(aid: int):
    c = conn()
    try:
        c.execute("DELETE FROM agenda WHERE id = ?", (aid,))
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=agenda&ok=excluido")


@app.post("/agenda/contato/salvar")
def salvar_contato():
    f = request.form
    raw_id = (f.get("id") or "").strip()
    c = conn()
    try:
        existing = None
        if raw_id.isdigit():
            row = c.execute("SELECT * FROM contacts WHERE id = ?", (int(raw_id),)).fetchone()
            existing = dict(row) if row else None
        cid = int(raw_id) if raw_id.isdigit() else c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM contacts").fetchone()[0]

        def field(key: str, upper: bool = False) -> str:
            if key in f:
                v = (f.get(key) or "").strip()
            else:
                v = str((existing or {}).get(key) or "").strip()
            return v.upper() if upper else v

        vals = (
            field("nome", True),
            field("end", True),
            field("bairro", True),
            field("cep1", False),
            field("cep2", False),
            consolidacao.canon_city(field("cid"), field("uf"))[0],
            consolidacao.canon_city(field("cid"), field("uf"))[1],
            field("foner", False),
            field("fonec", False),
            field("fonece", False),
            field("fonerc", False),
            field("obs", True),
        )
        if existing:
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
    return redirect("/agenda?tab=telefones&ok=salvo")


@app.post("/agenda/contato/<int:cid>/excluir")
def excluir_contato(cid: int):
    c = conn()
    try:
        c.execute("DELETE FROM contacts WHERE id = ?", (cid,))
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=telefones&ok=excluido")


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
    return redirect("/agenda?tab=ceramica&ok=salvo")


@app.post("/agenda/ceramica/<int:kid>/excluir")
def excluir_ceramica(kid: int):
    c = conn()
    try:
        c.execute("DELETE FROM e23_misc WHERE id = ?", (kid,))
        c.commit()
    finally:
        c.close()
    return redirect("/agenda?tab=ceramica&ok=excluido")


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


_START_TIME = time.time()
_last_heartbeat = time.time()
_heartbeat_seen = False
_last_beacon = 0.0
_browser_proc: subprocess.Popen | None = None

# Tempos (segundos). Generosos de proposito: navegadores atrasam timers de
# abas em segundo plano/minimizadas, e paginas pesadas podem demorar a abrir.
CLOSE_GRACE_SECONDS = 25      # espera apos o aviso de "janela fechada"
IDLE_SHUTDOWN_SECONDS = 300   # sem nenhum sinal de vida da janela
NEVER_OPENED_SECONDS = 180    # janela nunca abriu


@app.route("/api/heartbeat", methods=["GET", "POST"])
def api_heartbeat():
    global _last_heartbeat, _heartbeat_seen
    _last_heartbeat = time.time()
    _heartbeat_seen = True
    return jsonify({"ok": True})


@app.route("/api/janela-fechada", methods=["POST"])
def api_janela_fechada():
    """Aviso de que uma pagina foi descarregada.

    Isso acontece a CADA clique/navegacao, nao so ao fechar a janela. Por isso
    o servidor NUNCA encerra na hora: espera e so encerra se nenhuma pagina
    nova mandar sinal de vida depois do aviso.
    """
    global _last_beacon
    beacon_time = time.time()
    _last_beacon = beacon_time

    def delayed_exit():
        time.sleep(CLOSE_GRACE_SECONDS)
        if _last_heartbeat < beacon_time:
            os._exit(0)

    threading.Thread(target=delayed_exit, daemon=True).start()
    return "", 204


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
    global _browser_proc
    if sys.platform.startswith("win"):
        for browser in (
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        ):
            if os.path.exists(browser):
                try:
                    _browser_proc = subprocess.Popen([browser, f"--app={url}"])
                    return
                except OSError:
                    pass
    webbrowser.open(url)


def start_window_watchdog() -> None:
    """Encerra o programa quando a janela some de vez (sem sinal de vida).

    Nao depende do processo do Edge/Chrome: quando ja existe um navegador
    aberto, o `msedge --app` entrega a janela ao processo existente e termina
    na hora, o que antes derrubava o servidor depois de alguns segundos.
    """
    def watchdog_loop():
        while True:
            time.sleep(5)
            now = time.time()
            if _heartbeat_seen:
                if now - _last_heartbeat > IDLE_SHUTDOWN_SECONDS:
                    os._exit(0)
            elif now - _START_TIME > NEVER_OPENED_SECONDS:
                os._exit(0)

    threading.Thread(target=watchdog_loop, daemon=True).start()


if __name__ == "__main__":
    ensure_daily_backup()
    ensure_schema()
    port = pick_port()
    url = f"http://127.0.0.1:{port}/"
    threading.Timer(0.8, lambda: open_app_window(url)).start()
    start_window_watchdog()
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
