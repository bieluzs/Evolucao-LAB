# Guia de Edição e Manutenção (`COMO_EDITAR.md`)

Este guia explica onde mexer sempre que você quiser personalizar o sistema para o seu pai.

---

## 1. Alterar cores, fontes, endereço ou menu lateral

- **Versão Web:** `views/partials/header.ejs`
- **Versão Windows (.exe):** `windows/templates/base.html`

Procure pelo bloco `:root { ... }` no topo do CSS:
- `--accent: #0f766e;` → cor principal dos botões e destaques.
- `--sidebar: #0f172a;` → cor de fundo do menu lateral esquerdo.
- Para mudar o nome ou endereço exibido no rodapé da barra lateral, edite o texto dentro de `<div class="sidebar-footer">`.

---

## 2. Alterar o layout da Nota de Serviços (2 Vias / A5 / A4 e PDF)

A nota existe em **duas renderizações que precisam ficar idênticas**:

- **Tela/impressão do navegador (HTML/CSS):** Windows `windows/templates/nota.html` · Web `views/nota.ejs`.
  O padrão `2vias` imprime **2 notas completas em 1 folha A4**, separadas por "✂ RECORTAR AQUI".
- **PDF oficial (ReportLab, só Windows):** `windows/evolucao_desktop.py`, função `nota_pdf(oid)`, em milímetros.
  Suporta `?formato=2vias` (padrão), `a5` e `a4`.

Estrutura atual (de cima para baixo): logotipo · nome e endereço do laboratório · "NOTA DE SERVIÇOS — Nº" · dados do pedido · preço da grama /
peso da peça · **cálculo do metal** · especificações · bloco financeiro (**Valor do Serviço** e **Valor do Metal** à direita; **Crédito** à esquerda e
**Débito** à direita) · **VALOR TOTAL A PAGAR** · **OBS:**.
O total é `serviço + metal + débito − crédito`. Se mexer nessa conta, altere os 4 lugares (Python `calc_metal`, JS da nota, JS do formulário, EJS da web).

> Depois de mexer em qualquer arquivo de `windows/`, rode `build_exe.bat` antes de compilar o `installer.iss`.

---

## 3. Adicionar ou editar campos no Pedido e Tabelas

1. **Banco SQLite (`evolucao.db`):** na versão Windows, a função `ensure_schema()` em `windows/evolucao_desktop.py` cria automaticamente colunas novas (`peso_grama`, `peso_peca` em `orders` e `ativo` em `colors`, `metals`, `e10_misc`) sem apagar seus dados antigos — inclusive mantendo por padrão apenas os metais `1, 2, 3, 4 e 6` ativos (ajustável pela tela **Tabelas Técnicas**).
2. **Backend Python (`windows/evolucao_desktop.py`):** inclua a coluna na query `SEL_ORDER` e no `INSERT`/`UPDATE` da rota `/pedido/salvar`.
3. **Backend Web (`src/store.ts`):** inclua o campo nas interfaces `OrderRecord` e `OrderView` e na função `saveOrder`.
4. **Formulário (`views/form.ejs` e `windows/templates/form.html`):** adicione o `<input>` correspondente com `name="..."`.

---

## 4. Mapa das Tabelas (DOS DataFlex → SQLite)

| Arquivo DOS | Tabela SQLite | Conteúdo |
|---|---|---|
| `E1.DAT` | `dentists` | Dentistas / Clientes (158) |
| `E2.DAT` | `patients` | Pacientes (3.832) |
| `E3.DAT` | `order_services` | Descrição dos serviços em 2 linhas (10.911) |
| `E4.DAT` | `colors` | Escala de cores (74) |
| `E5.DAT` | `antagonists` | Antagônico (Sim/Não) |
| `E6.DAT` | `waxes` | Relação em Cera (Sim/Não) |
| `E7.DAT` | `metals` | Metais odontológicos (10) |
| `E8.DAT` | `orders` | Livro de Registro de pedidos (10.914) |
| `E9.DAT` | `receivables` | Contas a Receber / A Prazo (109) |
| `E10.DAT` | `e10_misc` | Formas de pagamento (5) |
| `E17.DAT` | `ledger` | Livro Caixa — Entradas e Saídas (444) |
| `E20.DAT` | `agenda` | Agenda de compromissos (25) |
| `E22.DAT` | `contacts` | Catálogo de telefones (222) |
| `E23.DAT` | `e23_misc` | Controle de queima de cerâmica (2) |

---

## 5. Regra importante de integridade (`codser`)

No sistema DataFlex original, alguns pedidos da tabela `orders` (`E8`) reaproveitam o código de serviço de outro registro através da coluna `codser` (por exemplo, o pedido `#10913` usa `codser = 10911`).
Por isso, **sempre faça o `LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(o.codser, 0), o.id)`** — nunca `ON s.id = o.id`.

---

## 6. Observação do pedido (texto livre)

A observação (`orders.obs`) é só texto, impresso na nota como **OBS:**. Não coloque botões de "status" nela e **nunca** faça uma rotina de
inicialização que reescreva esse campo. Atenção: as listas ainda consideram pendente um pedido cuja observação contém "andamento" ou "pendente".

## 7. Logotipo do laboratório

Enviado em **Tabelas Técnicas → Logotipo do Laboratório** (PNG até 2 MB). Windows: gravado em `evolucao.db` (`evolucao_assets`); Web: `data/logo.png`.
Para mudar o tamanho na nota: CSS `.nota-logo` em `nota.html`/`nota.ejs` (tela) e `max_lw`/`max_lh` em `nota_pdf()` (PDF).

## 8. Migrações de dados que rodam uma vez

Use o padrão de `windows/consolidacao.py`: flag em `evolucao_meta`, **backup antes**, transação com rollback, idempotência. Registre no
[HISTORICO_DE_MUDANCAS.md](HISTORICO_DE_MUDANCAS.md).

## 9. Testar

```bash
python -m unittest discover -s windows/tests -v     # versão Windows
npm run lint && npm run test:web                    # versão web
```
