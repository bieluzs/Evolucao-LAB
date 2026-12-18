# -*- coding: utf-8 -*-
"""Testes automaticos da versao Windows (Flask + SQLite).

Rodar:  python -m unittest discover -s windows/tests -v

- Usam um banco TEMPORARIO criado a partir de data/seed.json (nunca o evolucao.db real).
- Cobrem: telas, cidades, calculo do metal, layout/conteudo da nota (HTML e PDF), formulario,
  observacao livre (migracao unica e protecao contra reescrita), logotipo, consolidacao, heartbeat.
- Para conferir visual (layout), abra a nota no navegador/gere o PDF: os testes checam conteudo e ordem, nao pixels.
"""
from __future__ import annotations

import io
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))   # windows/
sys.path.insert(0, str(AQUI))          # windows/tests/

import banco_de_teste  # noqa: E402
import consolidacao  # noqa: E402
import evolucao_desktop as A  # noqa: E402

try:
    from PIL import Image
except ImportError:  # os testes de logotipo sao pulados sem Pillow
    Image = None

_TMP = Path(tempfile.mkdtemp(prefix="evolucao_testes_"))
_CRU = _TMP / "cru.db"        # como vem do seed (sem ensure_schema)
_PRONTO = _TMP / "pronto.db"  # ja passou por ensure_schema()


def setUpModule():
    banco_de_teste.criar_banco(_CRU)
    shutil.copy2(_CRU, _PRONTO)
    _usar(_PRONTO, _TMP / "bk_pronto")
    A.ensure_schema()


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


def _usar(db: Path, backups: Path) -> None:
    """Aponta o programa para um banco de teste (nunca o real)."""
    assert db.resolve() != (AQUI.parent / "evolucao.db").resolve()
    A.DB_PATH = db
    A.BACKUP_DIR = backups


def _sql(sql: str, params: tuple = ()):
    c = sqlite3.connect(A.DB_PATH)
    try:
        r = c.execute(sql, params).fetchall()
        c.commit()
        return r
    finally:
        c.close()


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _png(w=120, h=80, cor=(14, 116, 144, 255)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (w, h), cor).save(buf, format="PNG")
    return buf.getvalue()


class Base(unittest.TestCase):
    """Cada teste recebe uma copia nova do banco ja preparado."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=_TMP))
        shutil.copy2(_PRONTO, self.dir / "evolucao.db")
        _usar(self.dir / "evolucao.db", self.dir / "backups")
        self.cl = A.app.test_client()

    def banco_cru(self) -> None:
        """Troca para uma copia do banco 'cru' (antes de ensure_schema) para testar migracoes."""
        shutil.copy2(_CRU, self.dir / "evolucao.db")

    def get(self, url: str) -> str:
        r = self.cl.get(url)
        self.assertEqual(r.status_code, 200, url)
        return r.get_data(as_text=True)


class TestTelas(Base):
    URLS = ["/", "/?status=pendentes", "/?status=entregues", "/dentistas", "/dentistas/135/relatorio", "/pacientes",
            "/servicos", "/financeiro", "/agenda", "/agenda?tab=telefones", "/tabelas", "/tabelas?editar_logo=1",
            "/pedido/novo", "/pedido/1", "/nota/1", "/nota/1?formato=a5", "/nota/1?formato=a4"]

    def test_telas_respondem_200(self):
        for u in self.URLS:
            self.get(u)

    def test_toda_tela_html_envia_heartbeat(self):
        """Sem heartbeat o servidor se desliga e o usuario ve '127.0.0.1 recusou a conexao'."""
        for u in self.URLS:
            self.assertIn("/api/heartbeat", self.get(u), f"{u} nao inclui o heartbeat")


class TestCidades(Base):
    def _opcoes(self, html: str, select_id: str):
        trecho = html.split(f'<select id="{select_id}"')[1].split("</select>")[0]
        return re.findall(r'<option value="([^"]*)"', trecho)

    def test_cidades_nao_se_repetem(self):
        for url, sid in (("/dentistas", "dent-f-cid"), ("/agenda?tab=telefones", "con-f-cid")):
            ops = self._opcoes(self.get(url), sid)
            self.assertEqual(len(ops), len(set(ops)), f"cidades repetidas em {url}")
        self.assertEqual(self._opcoes(self.get("/dentistas"), "dent-f-cid").count("SAO JOSE DOS CAMPOS"), 1)

    def test_canon_city(self):
        self.assertEqual(consolidacao.canon_city("São José dos Campos SP", "sp"), ("SAO JOSE DOS CAMPOS", "SP"))
        self.assertEqual(consolidacao.canon_city("SAO APULO", ""), ("SAO PAULO", "SP"))
        self.assertEqual(consolidacao.canon_city("POCOS DE CLADAS", "MG"), ("POCOS DE CALDAS", "MG"))

    def test_cidade_e_normalizada_ao_salvar(self):
        r = self.cl.post("/dentistas/salvar", data={"nome": "DENTISTA TESTE", "cid": "São José dos Campos SP", "uf": "sp"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(_sql("SELECT cid, uf FROM dentists WHERE nome='DENTISTA TESTE'"), [("SAO JOSE DOS CAMPOS", "SP")])


class TestMetalENota(Base):
    def test_calc_metal(self):
        self.assertEqual(A.calc_metal("25", "2")["valor"], 50.0)
        self.assertEqual(A.calc_metal("35,00", "0,8")["valor"], 28.0)
        self.assertEqual(A.calc_metal("R$ 25,00", "2g")["valor"], 50.0)
        self.assertFalse(A.calc_metal("25", "")["ok"])
        self.assertEqual(A.calc_metal("", "2")["valor"], 0.0)

    def test_total_soma_servico_e_metal(self):
        _sql("UPDATE orders SET valor='180' WHERE id=1")
        t = _texto(self.get("/nota/1?formato=2vias&grama=25&peca=2"))
        self.assertIn("2g × R$ 25,00 = R$ 50,00", t)
        self.assertRegex(t, r"VALOR TOTAL A PAGAR R\$ 230,00")
        t = _texto(self.get("/nota/1?formato=2vias&grama=25&peca=2&debito=10&credito=5"))
        self.assertRegex(t, r"VALOR TOTAL A PAGAR R\$ 235,00")        # 180 + 50 + 10 - 5

    def test_sem_peso_o_total_e_so_o_servico(self):
        _sql("UPDATE orders SET valor='180' WHERE id=1")
        self.assertRegex(_texto(self.get("/nota/1")), r"VALOR TOTAL A PAGAR R\$ 180,00")

    def test_nota_sem_via_e_sem_assinatura(self):
        h = self.get("/nota/1")
        for proibido in ("via-tag", "RECEBIDO", "1ª VIA", "2ª VIA"):
            self.assertNotIn(proibido, h)

    def test_layout_credito_esquerda_debito_direita(self):
        h = self.get("/nota/1")
        self.assertLess(h.index("Crédito Anterior"), h.index("Débito Anterior"))
        self.assertIn("fin-item fin-right", h)  # Valor do Metal na coluna da direita

    def test_nota_imprime_a_observacao(self):
        _sql("UPDATE orders SET obs=? WHERE id=1", ("Dente 24 mais claro",))
        t = _texto(self.get("/nota/1"))
        self.assertIn("OBS:", t)
        self.assertIn("Dente 24 mais claro", t)

    def test_pdf_em_todos_os_formatos(self):
        _sql("UPDATE orders SET obs=? WHERE id=1", ("texto " * 120,))   # observacao longa
        for fmt in ("2vias", "a5", "a4"):
            r = self.cl.get(f"/nota/1/pdf?formato={fmt}&grama=25&peca=2")
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.data.startswith(b"%PDF"), fmt)


class TestFormularioPedido(Base):
    def test_formulario_sem_os_botoes_removidos(self):
        h = self.get("/pedido/novo")
        for proibido in ("Calcular Total", "Marcar Entregue", "btn-chip", "setObs", "obs-list"):
            self.assertNotIn(proibido, h)
        self.assertIn('id="calcTotal"', h)                       # total ao vivo (servico + metal)
        self.assertRegex(h, r'<input id="obs"[^>]*value=""')     # observacao comeca vazia


class TestObservacaoLivre(Base):
    def test_observacao_nao_e_reescrita_ao_abrir_o_programa(self):
        self.banco_cru()
        _sql("UPDATE orders SET obs='PROTESE EM ANDAMENTO NO DR PAULO' WHERE id=3")
        _sql("UPDATE orders SET obs='NAO MEXER NISSO', datas='' WHERE id=4")
        A.ensure_schema()   # 1a abertura
        A.ensure_schema()   # 2a abertura
        self.assertEqual(_sql("SELECT obs FROM orders WHERE id=3")[0][0], "PROTESE EM ANDAMENTO NO DR PAULO")
        obs, datas = _sql("SELECT obs, datas FROM orders WHERE id=4")[0]
        self.assertEqual(obs, "NAO MEXER NISSO")
        self.assertTrue(datas)   # a data de saida e preenchida, a observacao nao e tocada

    def test_limpeza_unica_so_apaga_status_antigos(self):
        self.banco_cru()
        for oid, obs in ((1, "OK"), (2, "0K"), (3, "EM ANDAMENTO"), (4, "  ok "), (5, "PAGO"), (6, "PENDENTE")):
            _sql("UPDATE orders SET obs=? WHERE id=?", (obs, oid))
        A.ensure_schema()
        self.assertEqual([_sql("SELECT obs FROM orders WHERE id=?", (i,))[0][0] for i in (1, 2, 3, 4, 5, 6)],
                         ["", "", "", "", "PAGO", ""])
        self.assertTrue((self.dir / "backups" / "evolucao-antes-da-limpeza-obs.db").exists())
        self.assertIsNone(consolidacao.limpar_obs_status_uma_vez(sqlite3.connect(A.DB_PATH)))  # nao roda 2 vezes

    def test_entregar_pedido_nao_mexe_na_observacao(self):
        _sql("UPDATE orders SET obs='GUARDAR', datas='' WHERE id=7")
        r = self.cl.post("/pedido/7/entregar")
        self.assertEqual(r.status_code, 302)
        obs, datas = _sql("SELECT obs, datas FROM orders WHERE id=7")[0]
        self.assertEqual(obs, "GUARDAR")
        self.assertTrue(datas)


class TestConsolidacao(Base):
    def _orfaos(self):
        q = ("SELECT COUNT(*) FROM orders WHERE CAST(cdent AS INT) NOT IN (SELECT id FROM dentists)",
             "SELECT COUNT(*) FROM orders WHERE CAST(cpac AS INT) NOT IN (SELECT id FROM patients)")
        return [_sql(x)[0][0] for x in q]

    def test_consolida_sem_criar_orfaos_e_so_uma_vez(self):
        self.banco_cru()
        antes = self._orfaos()
        A.ensure_schema()
        depois = self._orfaos()
        self.assertLessEqual(depois[0], antes[0])
        # pacientes sem pedido sao apagados na abertura (comportamento antigo), mas pedido nenhum perde o paciente
        self.assertLessEqual(depois[1], antes[1])
        c = sqlite3.connect(A.DB_PATH)
        self.assertIsNone(consolidacao.consolidar_uma_vez(c))
        c.close()
        self.assertTrue((self.dir / "backups" / "evolucao-antes-da-consolidacao.db").exists())


@unittest.skipIf(Image is None, "Pillow nao instalado")
class TestLogotipo(Base):
    def _enviar(self, dados: bytes, nome="logo.png"):
        return self.cl.post("/lab/logo", data={"logo": (io.BytesIO(dados), nome)}, content_type="multipart/form-data")

    def test_envio_valido_aparece_na_nota_e_no_pdf(self):
        r = self._enviar(_png())
        self.assertIn("ok=logo_salvo", r.headers["Location"])
        g = self.cl.get("/lab/logo")
        self.assertEqual((g.status_code, g.mimetype), (200, "image/png"))
        self.assertIn('class="nota-logo"', self.get("/nota/1"))
        self.assertEqual(self.cl.get("/nota/1/pdf").status_code, 200)

    def test_arquivos_invalidos_sao_recusados(self):
        casos = {
            "logo_nao_png": b"isto nao e uma imagem",
            "logo_invalido": _png()[:120],                                  # PNG cortado
            "logo_sem_arquivo": b"",
        }
        for codigo, dados in casos.items():
            self.assertIn(f"ok={codigo}", self._enviar(dados).headers["Location"], codigo)
        corrompido = bytearray(_png(300, 200))
        corrompido[len(corrompido) // 2] ^= 0xFF                            # 1 byte alterado (CRC)
        self.assertIn("ok=logo_invalido", self._enviar(bytes(corrompido)).headers["Location"])
        self.assertEqual(self.cl.get("/lab/logo").status_code, 404)        # nada foi gravado

    def test_validador_de_estrutura_do_png_funciona_sozinho(self):
        """Segunda camada de protecao (independe do Pillow): blocos completos e CRC de cada bloco."""
        valido = _png(300, 200)
        self.assertTrue(A.png_estrutura_ok(valido))
        self.assertFalse(A.png_estrutura_ok(valido[:120]))                        # cortado
        alterado = bytearray(valido)
        alterado[len(alterado) // 2] ^= 0xFF
        self.assertFalse(A.png_estrutura_ok(bytes(alterado)))                     # CRC errado
        self.assertFalse(A.png_estrutura_ok(valido[:8] + b"\x00" * 40))            # so assinatura + lixo

    def test_imagem_grande_e_reduzida_e_remover_funciona(self):
        self._enviar(_png(2400, 1800))
        guardada = Image.open(io.BytesIO(A.get_logo_bytes()))
        self.assertLessEqual(max(guardada.size), A.LOGO_MAX_SIDE)
        self.cl.post("/lab/logo/remover")
        self.assertEqual(self.cl.get("/lab/logo").status_code, 404)
        self.assertNotIn('class="nota-logo"', self.get("/nota/1"))

    def test_logo_corrompido_no_banco_nao_quebra_o_pdf(self):
        self._enviar(_png())
        _sql("UPDATE evolucao_assets SET dados=? WHERE nome='logo'", (b"\x89PNG\r\n\x1a\nLIXO",))
        self.assertEqual(self.cl.get("/nota/1/pdf").status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
