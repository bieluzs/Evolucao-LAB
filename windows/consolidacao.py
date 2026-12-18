# -*- coding: utf-8 -*-
"""
Consolidacao de dados do Evolucao Lab
=====================================
Junta registros duplicados e padroniza grafias SEM perder informacao:

- Cidades/UF (dentistas e contatos): "SAO JOSE DOS CAMPOS", "SAO JOSÉ DOS CAMPOS",
  "SAO JOSE DOS CAMPOS SP" e UF vazia viram um unico valor.
- Dentistas duplicados (mesmo nome): viram um so; pedidos/contas sao
  reapontados para o registro mantido e dados diferentes sao guardados em
  "Endereco de cobranca / Obs.".
- Pacientes duplicados (mesmo nome e mesmo dentista): viram um so.
- Contatos duplicados (mesmo nome e mesma cidade/endereco): viram um so.
- Antagonicos / Cera duplicados (SIM, SIM / NAO, NAO): viram um so.
- Aniversario invalido (ex.: "8u"/"uu") e datas com ano digitado errado
  (ex.: 2033 em vez de 2003) sao corrigidos.

Tudo roda dentro de UMA transacao: se algo falhar, nada e alterado.
O mapa antigo -> novo de cada fusao fica gravado em `evolucao_meta`
(chave `consolidacao_v1_log`) para auditoria.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict

META_FLAG = "consolidacao_v1"
META_LOG = "consolidacao_v1_log"

# A observacao do pedido virou campo de TEXTO LIVRE (sai impressa na nota).
# Os "status" antigos que ficavam nela sao limpos uma unica vez.
META_OBS_FLAG = "obs_somente_texto_v1"
STATUS_ANTIGOS = ("OK", "0K", "EM ANDAMENTO", "PENDENTE")

UFS = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG",
    "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
}

# Erros de digitacao conhecidos no banco legado.
CITY_FIXES = {
    "POCOS DE CLADAS": "POCOS DE CALDAS",
    "SAO APULO": "SAO PAULO",
    "SAO PAO PAULO": "SAO PAULO",
    "55O DE JANEIRO": "RIO DE JANEIRO",
}

# Cidades cuja UF e inequivoca (corrige UF vazia ou trocada).
KNOWN_CITY_UF = {
    "SAO PAULO": "SP",
    "RIO DE JANEIRO": "RJ",
    "POCOS DE CALDAS": "MG",
    "ANDRADAS": "MG",
    "SAO JOSE DOS CAMPOS": "SP",
    "CAMPINAS": "SP",
    "BELO HORIZONTE": "MG",
}


def norm(s) -> str:
    """Maiusculas, sem acento, espacos colapsados."""
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", s).strip().upper()


def canon_city(raw, uf) -> tuple[str, str]:
    city = norm(raw)
    uf = norm(uf)
    # "SAO JOSE DOS CAMPOS SP" (UF colada no nome da cidade)
    parts = city.rsplit(" ", 1)
    if len(parts) == 2 and parts[1] in UFS and parts[1] == uf:
        city = parts[0]
    city = CITY_FIXES.get(city, city)
    if city in KNOWN_CITY_UF:
        uf = KNOWN_CITY_UF[city]
    return city, uf


def _valid_day_month(d, m) -> bool:
    d, m = str(d or "").strip(), str(m or "").strip()
    if not d and not m:
        return True
    if not (d.isdigit() and m.isdigit()):
        return False
    return 1 <= int(d) <= 31 and 1 <= int(m) <= 12


def _cols(c, table):
    return [r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]


def _has(c, table):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())


def _is_blank(v) -> bool:
    return v is None or str(v).strip() == ""


def _fill_and_note(keeper: dict, others: list[dict], fields, note_field, note_fields) -> dict:
    """Preenche campos vazios do mantido com os dos duplicados; o que for
    diferente (telefone/endereco) vai anexado em `note_field`."""
    updates = {}
    notes = []
    for f in fields:
        if _is_blank(keeper.get(f)):
            for o in others:
                if not _is_blank(o.get(f)):
                    updates[f] = o[f]
                    keeper[f] = o[f]
                    break
    for o in others:
        for f in note_fields:
            kv, ov = str(keeper.get(f) or "").strip(), str(o.get(f) or "").strip()
            if ov and norm(ov) != norm(kv) and norm(ov) not in norm(keeper.get(note_field) or "") and ov not in notes:
                notes.append(ov)
    if notes and note_field:
        base = str(keeper.get(note_field) or "").strip()
        extra = " | ".join(notes)
        if norm(extra) not in norm(base):
            updates[note_field] = (base + " | " if base else "") + extra
    return updates


def _apply(c, table, rec_id, updates):
    if not updates:
        return
    sets = ", ".join(f"{k} = ?" for k in updates)
    c.execute(f"UPDATE {table} SET {sets} WHERE id = ?", (*updates.values(), rec_id))


# ---------------------------------------------------------------------------
def consolidar(c: sqlite3.Connection, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    log: dict = {"dentistas": {}, "pacientes": {}, "contatos": {}, "antagonicos": {}, "cera": {},
                 "cidades": 0, "aniversarios": 0, "datas": []}
    old_factory = c.row_factory
    c.row_factory = sqlite3.Row
    try:
        return _consolidar(c, today, log)
    finally:
        c.row_factory = old_factory


def _consolidar(c, today, log):
    # ---- 1. Cidades / UF -------------------------------------------------
    uf_by_city: dict[str, Counter] = defaultdict(Counter)
    for tbl in ("dentists", "contacts"):
        if not _has(c, tbl):
            continue
        for r in c.execute(f"SELECT cid, uf FROM {tbl}"):
            city, uf = canon_city(r["cid"], r["uf"])
            if city and uf in UFS:
                uf_by_city[city][uf] += 1
    for tbl in ("dentists", "contacts"):
        if not _has(c, tbl):
            continue
        for r in c.execute(f"SELECT id, cid, uf FROM {tbl}").fetchall():
            city, uf = canon_city(r["cid"], r["uf"])
            if city and not uf and uf_by_city.get(city):
                uf = uf_by_city[city].most_common(1)[0][0]
            if (r["cid"] or "") != city or (r["uf"] or "") != uf:
                c.execute(f"UPDATE {tbl} SET cid = ?, uf = ? WHERE id = ?", (city, uf, r["id"]))
                log["cidades"] += 1

    # ---- 2. Aniversario invalido ----------------------------------------
    for r in c.execute("SELECT id, data1, data2 FROM dentists").fetchall():
        if not _valid_day_month(r["data1"], r["data2"]):
            c.execute("UPDATE dentists SET data1 = '', data2 = '' WHERE id = ?", (r["id"],))
            log["aniversarios"] += 1

    # ---- 3. Dentistas duplicados ----------------------------------------
    d_fields = ["end", "bairro", "cep1", "cep2", "cid", "uf", "fone", "coml", "data1", "data2"]
    groups = defaultdict(list)
    for r in c.execute("SELECT * FROM dentists ORDER BY id").fetchall():
        if norm(r["nome"]):
            groups[norm(r["nome"])].append(dict(r))
    order_count = {int(r[0]): r[1] for r in c.execute(
        "SELECT CAST(cdent AS INT), COUNT(*) FROM orders WHERE cdent IS NOT NULL AND cdent != '' GROUP BY 1")}
    dent_map: dict[int, int] = {}
    for recs in groups.values():
        if len(recs) < 2:
            continue
        recs.sort(key=lambda x: (-order_count.get(int(x["id"]), 0), int(x["id"])))
        keeper, others = recs[0], recs[1:]
        _apply(c, "dentists", keeper["id"],
               _fill_and_note(keeper, others, d_fields, "endcob", ["end", "fone", "coml"]))
        for o in others:
            dent_map[int(o["id"])] = int(keeper["id"])
    for old, new in dent_map.items():
        c.execute("UPDATE orders SET cdent = ? WHERE CAST(cdent AS INT) = ?", (new, old))
        if _has(c, "receivables"):
            c.execute("UPDATE receivables SET ccli = ? WHERE CAST(ccli AS INT) = ?", (new, old))
        if _has(c, "e23_misc"):
            c.execute("UPDATE e23_misc SET cdent = ? WHERE CAST(cdent AS INT) = ?", (new, old))
        c.execute("DELETE FROM dentists WHERE id = ?", (old,))
    log["dentistas"] = {str(k): v for k, v in dent_map.items()}

    # ---- 4. Antagonicos e Cera duplicados -------------------------------
    for tbl, col, ocol, key in (("antagonists", "anta", "canta", "antagonicos"), ("waxes", "cera", "ccera", "cera")):
        if not _has(c, tbl):
            continue
        seen: dict[str, int] = {}
        mp: dict[int, int] = {}
        for r in c.execute(f"SELECT id, {col} AS v FROM {tbl} ORDER BY id").fetchall():
            k = norm(r["v"])
            if k in seen:
                mp[int(r["id"])] = seen[k]
            else:
                seen[k] = int(r["id"])
        for old, new in mp.items():
            c.execute(f"UPDATE orders SET {ocol} = ? WHERE CAST({ocol} AS INT) = ?", (new, old))
            c.execute(f"DELETE FROM {tbl} WHERE id = ?", (old,))
        log[key] = {str(k): v for k, v in mp.items()}

    # ---- 5. Pacientes duplicados (mesmo nome + mesmo dentista) ----------
    dent_of: dict[int, set[int]] = defaultdict(set)
    for r in c.execute("SELECT CAST(cpac AS INT) p, CAST(cdent AS INT) d FROM orders "
                       "WHERE cpac IS NOT NULL AND cpac != '' AND cdent IS NOT NULL AND cdent != '' GROUP BY 1,2"):
        dent_of[int(r["p"])].add(int(r["d"]))
    by_name = defaultdict(list)
    for r in c.execute("SELECT id, paciente FROM patients ORDER BY id").fetchall():
        if norm(r["paciente"]):
            by_name[norm(r["paciente"])].append(int(r["id"]))
    pat_map: dict[int, int] = {}
    for ids in by_name.values():
        if len(ids) < 2:
            continue
        clusters: list[dict] = []   # {"ids": [...], "dents": set}
        for pid in ids:
            ds = dent_of.get(pid, set())
            target = None
            for cl in clusters:
                # sem pedidos = pode juntar; com pedidos = so se atende o mesmo dentista
                if not ds or not cl["dents"] or (ds & cl["dents"]):
                    target = cl
                    break
            if target is None:
                clusters.append({"ids": [pid], "dents": set(ds)})
            else:
                target["ids"].append(pid)
                target["dents"] |= ds
        for cl in clusters:
            if len(cl["ids"]) < 2:
                continue
            keeper = cl["ids"][0]
            for old in cl["ids"][1:]:
                pat_map[old] = keeper
    for old, new in pat_map.items():
        c.execute("UPDATE orders SET cpac = ? WHERE CAST(cpac AS INT) = ?", (new, old))
        if _has(c, "e23_misc"):
            c.execute("UPDATE e23_misc SET cpac = ? WHERE CAST(cpac AS INT) = ?", (new, old))
        c.execute("DELETE FROM patients WHERE id = ?", (old,))
    log["pacientes"] = {str(k): v for k, v in pat_map.items()}

    # ---- 6. Contatos duplicados (mesmo nome + mesma cidade/endereco) ----
    if _has(c, "contacts"):
        k_fields = ["end", "bairro", "cep1", "cep2", "cid", "uf", "foner", "fonec", "fonece", "fonerc", "obs"]
        cgroups = defaultdict(list)
        for r in c.execute("SELECT * FROM contacts ORDER BY id").fetchall():
            if norm(r["nome"]):
                cgroups[norm(r["nome"])].append(dict(r))
        con_map: dict[int, int] = {}
        for recs in cgroups.values():
            if len(recs) < 2:
                continue
            clusters = []
            for rec in recs:
                target = None
                for cl in clusters:
                    kp = cl[0]
                    same_city = norm(rec["cid"]) == norm(kp["cid"])
                    a, b = norm(rec["end"]), norm(kp["end"])
                    if same_city and (not a or not b or a == b):
                        target = cl
                        break
                if target is None:
                    clusters.append([rec])
                else:
                    target.append(rec)
            for cl in clusters:
                if len(cl) < 2:
                    continue
                keeper, others = cl[0], cl[1:]
                _apply(c, "contacts", keeper["id"],
                       _fill_and_note(keeper, others, k_fields, "obs",
                                      ["foner", "fonec", "fonece", "fonerc", "obs"]))
                for o in others:
                    con_map[int(o["id"])] = int(keeper["id"])
        for old in con_map:
            c.execute("DELETE FROM contacts WHERE id = ?", (old,))
        log["contatos"] = {str(k): v for k, v in con_map.items()}

    # ---- 7. Datas com ano digitado errado -------------------------------
    def parse(v):
        try:
            return dt.date.fromisoformat(str(v))
        except (TypeError, ValueError):
            return None

    for r in c.execute("SELECT id, datae, datas FROM orders").fetchall():
        de, ds = parse(r["datae"]), parse(r["datas"])
        new_e, new_s = r["datae"], r["datas"]
        limite = today.year + 1
        if de and ds:
            try:
                if de.year > limite and ds.year <= limite:
                    new_e = de.replace(year=ds.year).isoformat()
                elif ds.year > limite and de.year <= limite:
                    new_s = ds.replace(year=de.year).isoformat()
            except ValueError:
                pass
        if (new_e, new_s) != (r["datae"], r["datas"]):
            c.execute("UPDATE orders SET datae = ?, datas = ? WHERE id = ?", (new_e, new_s, r["id"]))
            log["datas"].append({"pedido": r["id"], "datae": [r["datae"], new_e], "datas": [r["datas"], new_s]})

    return log


def consolidar_uma_vez(c: sqlite3.Connection) -> dict | None:
    """Roda a consolidacao uma unica vez por banco (flag em evolucao_meta)."""
    c.execute("CREATE TABLE IF NOT EXISTS evolucao_meta (chave TEXT PRIMARY KEY, valor TEXT)")
    if c.execute("SELECT 1 FROM evolucao_meta WHERE chave = ?", (META_FLAG,)).fetchone():
        return None
    log = consolidar(c)
    c.execute("INSERT OR REPLACE INTO evolucao_meta(chave, valor) VALUES(?, ?)", (META_LOG, json.dumps(log, ensure_ascii=False)))
    c.execute("INSERT OR REPLACE INTO evolucao_meta(chave, valor) VALUES(?, '1')", (META_FLAG,))
    return log


def limpar_obs_status_uma_vez(c: sqlite3.Connection) -> int | None:
    """Apaga da observacao SO os valores que eram status puros (OK, 0K,
    EM ANDAMENTO, PENDENTE). Textos de verdade (PAGO, DR. PAULO, etc.) ficam.
    Roda uma unica vez por banco."""
    c.execute("CREATE TABLE IF NOT EXISTS evolucao_meta (chave TEXT PRIMARY KEY, valor TEXT)")
    if c.execute("SELECT 1 FROM evolucao_meta WHERE chave = ?", (META_OBS_FLAG,)).fetchone():
        return None
    marcas = ",".join("?" for _ in STATUS_ANTIGOS)
    n = c.execute(
        f"UPDATE orders SET obs = '' WHERE UPPER(TRIM(COALESCE(obs, ''))) IN ({marcas})",
        STATUS_ANTIGOS,
    ).rowcount
    c.execute("INSERT OR REPLACE INTO evolucao_meta(chave, valor) VALUES(?, ?)", (META_OBS_FLAG, str(n)))
    return n
