# AGENTS.md — Guia para IAs (e pessoas) que vão mexer neste projeto

> Leia este arquivo inteiro antes de editar. Ele existe para você não quebrar um sistema que é usado de verdade
> no dia a dia de um laboratório de prótese dentária.

## 1. O que é o projeto

**Evolução Lab** é um sistema de gestão (livro de pedidos, notas de serviço, dentistas, pacientes, financeiro, agenda)
que substituiu um programa antigo em MS-DOS (DataFlex). O dono do laboratório usa **a versão Windows (`.exe`)**.
O histórico de mais de 10 mil pedidos veio do sistema antigo e está no banco.

Existem **duas implementações do mesmo produto**:

| | Versão **Windows** (produção) | Versão **Web** (prévia/desenvolvimento) |
|---|---|---|
| Pasta | `windows/` | raiz (`server.ts`, `src/`, `views/`) |
| Tecnologia | Python 3 · Flask · SQLite · ReportLab (PDF) · PyInstaller | Node · Express 5 · EJS · TypeScript |
| Telas | `windows/templates/*.html` (Jinja2) | `views/*.ejs` (EJS) |
| Dados | `evolucao.db` (SQLite, **dados reais**) | `data/seed.json` + `data/runtime_changes.json` |
| Quem usa | O laboratório, instalado via `Instalar_Evolucao_Lab.exe` | Desenvolvimento e demonstração |

**Regra de ouro: toda mudança de funcionalidade deve ser feita nas DUAS versões** (a menos que seja algo
exclusivo de uma, como PDF/backup/instalador, que só existem no Windows). Se você alterar só uma, descreva isso no commit.

## 2. Mapa rápido dos arquivos

| Quero mexer em… | Windows | Web |
|---|---|---|
| Rotas e regras de negócio | `windows/evolucao_desktop.py` | `server.ts` (rotas) + `src/store.ts` (regras/dados) |
| Tela da Nota de Serviços | `windows/templates/nota.html` e função `nota_pdf()` (PDF) | `views/nota.ejs` |
| Formulário de pedido | `windows/templates/form.html` | `views/form.ejs` |
| Tabelas Técnicas (cores, metais, logo…) | `windows/templates/tabelas.html` | `views/tabelas.ejs` |
| Menu/CSS global | `windows/templates/base.html` | `views/partials/header.ejs` |
| Migrações de dados | `windows/consolidacao.py` + `ensure_schema()` | (dados estáticos em `data/seed.json`) |
| Compilar/instalar | `windows/build_exe.bat`, `windows/installer.iss` | — |

Detalhes completos (banco, rotas, regras) em **[docs/ARQUITETURA.md](docs/ARQUITETURA.md)**.
O que já foi feito e por quê em **[docs/HISTORICO_DE_MUDANCAS.md](docs/HISTORICO_DE_MUDANCAS.md)**.

## 3. Como rodar

```bash
# Versão Web
npm install
npm run dev          # http://localhost:3000
npm run lint         # checagem de tipos (tsc --noEmit) — deve passar sem erros

# Versão Windows (funciona em Linux/Mac também, para testar)
pip install flask reportlab pillow
# precisa de um evolucao.db ao lado de evolucao_desktop.py (o real é privado e NÃO está no repositório).
# Para desenvolver sem ele, gere um banco de teste a partir do seed (só cria se o arquivo ainda não existir):
python windows/tests/banco_de_teste.py windows/evolucao.db
python windows/evolucao_desktop.py       # abre o programa em http://127.0.0.1:5055
```

## 4. Como testar (faça SEMPRE antes de entregar)

```bash
python -m unittest discover -s windows/tests -v     # testes automáticos da versão Windows
npm run lint                                         # tipos da versão web
```

Os testes criam um banco **temporário** a partir de `data/seed.json`. Eles **nunca** tocam em `windows/evolucao.db`.
Para mudanças visuais (layout da nota, formulário), confira também no navegador (Playwright/Chromium funcionou bem
para medir posições e gerar screenshots) e gere o PDF (`/nota/<id>/pdf?formato=2vias|a5|a4`) e olhe a imagem.

## 5. Armadilhas conhecidas (leia!)

1. **Nunca versione dados reais.** `evolucao.db`, `backups/`, `dist/` estão no `.gitignore`. **Não use `git add .`** —
   adicione os arquivos pelo nome. `data/seed.json` contém dados reais de clientes (nomes/telefones); não copie esse
   conteúdo para documentação, issues ou exemplos.
2. **O `.exe` embute os templates.** Mudou HTML/Python na pasta `windows/`? Só vale depois de rodar
   `windows/build_exe.bat` (gera o `.exe`) e **depois** o `installer.iss`. Compilar só o `.iss` reempacota o `.exe` velho.
3. **`ensure_schema()` roda a cada abertura do programa.** Nunca coloque lá nada que sobrescreva dados digitados pelo usuário.
   (Já houve um bug: uma limpeza trocava a observação por `OK` a cada abertura.) Migrações pontuais devem usar o padrão
   "rodar uma vez" com flag em `evolucao_meta`, **backup antes** e transação com rollback — veja `consolidacao.py`.
4. **Auto-desligamento do servidor (heartbeat).** O programa Windows se desliga sozinho quando a janela fecha. Toda tela
   HTML **precisa** enviar o sinal de vida (`windows/templates/_heartbeat.html`). `nota.html` é uma página independente
   (não herda `base.html`), então inclui o arquivo à mão — **se criar outra página independente, inclua também**,
   senão o servidor morre e o usuário vê "127.0.0.1 recusou a conexão". Veja a seção "Heartbeat" na arquitetura.
5. **JOIN de serviços:** sempre `LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(o.codser,0), o.id)` — nunca `s.id = o.id`.
6. **Nomes de colunas:** no SQLite são `peso_grama` / `peso_peca`; no Python/JSON/templates viram `pesoGrama` / `pesoPeca`.
7. **Valores em reais** são texto no padrão brasileiro (`"180,00"`). Use `parse_valor()` (Python) / `parseValor()` (TS); nunca `float()` direto.
8. **Códigos antigos:** `canta`/`ccera` têm duplicatas históricas normalizadas por `normalize_antagonist_id` / `normalize_wax_id`.
9. **Quebras de linha:** o repositório usa LF. O `build_exe.bat` deve ser entregue com CRLF ao dono (Windows), o Git normaliza.
10. **Sem navegador no sandbox?** `fetch`/timers precisam existir no ambiente de teste; ao simular páginas em jsdom,
    injete `fetch` em `beforeParse`. Processos em segundo plano morrem quando o comando termina — rode servidor e teste no mesmo comando.
11. **Observação do pedido é texto livre** e sai impressa na nota ("OBS:"). Não reintroduza "status" nela.
    (Observação: as listas ainda tratam as palavras "andamento"/"pendente" dentro da observação como pedido pendente — ver arquitetura.)

## 6. Convenções

- Idioma da interface, mensagens e documentação: **português do Brasil**.
- Mudou comportamento? Atualize `docs/HISTORICO_DE_MUDANCAS.md` (o quê, por quê, como foi testado) e, se mudou estrutura,
  `docs/ARQUITETURA.md`.
- Faça mudanças pequenas e testáveis; rode os testes; confira o resultado visualmente quando for layout.
- Dados do usuário são sagrados: qualquer migração precisa de backup, ser idempotente e poder falhar sem estragar nada.

## 7. Fluxo de trabalho do dono (para você entender o contexto)

O dono não é programador. Ele recebe os arquivos alterados em um `.zip`, copia por cima de `C:\EVOLUCAO`, roda
`windows\build_exe.bat` e depois compila `windows\installer.iss` no Inno Setup. Para o GitHub, ele copia os arquivos
alterados para uma pasta separada (`C:\EVOLUCAO-GIT`, clone do repositório) e faz `git add <arquivos>` / `commit` / `push`.
Portanto: **entregue sempre a lista exata de arquivos alterados** e instruções simples, em português.
