# -*- coding: utf-8 -*-
"""Cria um banco SQLite de TESTE a partir de data/seed.json.

Uso:  python windows/tests/banco_de_teste.py CAMINHO.db [--sobrescrever]

Para rodar o programa localmente SEM o banco real:
      python windows/tests/banco_de_teste.py windows/evolucao.db      (so cria se o arquivo ainda nao existir)
      python windows/evolucao_desktop.py

Seguranca: este script nunca apaga um arquivo existente sem --sobrescrever, e NUNCA sobrescreve
um windows/evolucao.db que ja exista (e o banco real do laboratorio).
O seed tem as mesmas tabelas/colunas do banco real, menos as colunas extras que o
programa cria sozinho (peso_grama, peso_peca, ativo...) - ensure_schema() as adiciona.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SEED = RAIZ / "data" / "seed.json"
BANCO_REAL = RAIZ / "windows" / "evolucao.db"


def criar_banco(destino: Path, sobrescrever: bool = False) -> Path:
    destino = Path(destino).resolve()
    if destino.exists():
        if destino == BANCO_REAL.resolve():
            raise SystemExit("Recusado: windows/evolucao.db ja existe e e o banco real. Nao sera sobrescrito.")
        if not sobrescrever:
            raise SystemExit(f"Recusado: {destino} ja existe. Apague-o ou use --sobrescrever.")
        destino.unlink()
    seed = json.loads(SEED.read_text(encoding="utf-8"))
    c = sqlite3.connect(destino)
    try:
        for tabela, linhas in seed.items():
            colunas = list(linhas[0].keys()) if linhas else []
            if not colunas:
                continue
            defs = ", ".join("id INTEGER PRIMARY KEY" if k == "id" else f'"{k}"' for k in colunas)
            c.execute(f"CREATE TABLE {tabela} ({defs})")
            marcas = ",".join("?" for _ in colunas)
            c.executemany(
                f"INSERT INTO {tabela} VALUES ({marcas})",
                [[linha.get(k) for k in colunas] for linha in linhas],
            )
        c.commit()
    finally:
        c.close()
    return destino


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit("Uso: python banco_de_teste.py CAMINHO_DO_BANCO_DE_TESTE.db [--sobrescrever]")
    print("Banco de teste criado em", criar_banco(Path(args[0]), "--sobrescrever" in sys.argv))
