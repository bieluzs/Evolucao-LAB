# Evolução Lab — Sistema de Gestão para Laboratório de Prótese Dentária

Sistema **open source** (licença MIT) desenvolvido para substituir o sistema legado em MS-DOS (DataFlex) do laboratório **Evolução — Prótese Dentária**
(Andradas/MG), mantendo 100% do histórico de clientes, pacientes, pedidos, financeiro e agenda em um aplicativo simples, rápido e fácil de imprimir
em qualquer impressora comum.

> 🤖 **Vai mexer no código (pessoa ou IA)?** Comece por **[AGENTS.md](AGENTS.md)**, depois leia
> **[docs/ARQUITETURA.md](docs/ARQUITETURA.md)** (como tudo funciona) e **[docs/HISTORICO_DE_MUDANCAS.md](docs/HISTORICO_DE_MUDANCAS.md)** (o que já foi feito e por quê).

---

## O que o sistema faz

- **Livro de Registro** de pedidos, com busca, filtros e ordenação.
- **Pedido** de serviço, com **total ao vivo (serviço + metal)** antes de emitir a nota e **observação em texto livre**.
- **Nota de Serviços** (2 vias na mesma folha A4, A5 ou A4; tela, impressão e **PDF**) com **cálculo do metal** (peso × preço da grama),
  débito/crédito anterior, **OBS:** e **logotipo** do laboratório.
- Dentistas, Pacientes, Peças e Serviços, **Tabelas Técnicas** (cores, metais, formas de pagamento, endereço e logotipo do laboratório),
  Financeiro (contas a receber e livro caixa) e Agenda (compromissos, telefones, queima de cerâmica).

## Duas versões

| Versão | Pasta | Para quê |
|---|---|---|
| **Windows** (`.exe` + instalador) | `windows/` | **Produção** — é o que o laboratório usa. Python + Flask + SQLite + ReportLab |
| **Web** | raiz (`server.ts`, `src/`, `views/`) | Prévia e desenvolvimento. Node + Express + EJS |

Toda mudança de funcionalidade deve ser feita nas duas. Detalhes em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

---

## Estrutura do projeto

```text
Evolucao-LAB/
├── AGENTS.md / CLAUDE.md       # Guia para IAs e pessoas que vão editar o projeto
├── server.ts                   # Servidor web Express (versão web)
├── src/store.ts                # Regras de negócio, filtros e persistência (JSON) da versão web
├── views/                      # Telas EJS da versão web (+ partials/header.ejs com o CSS global)
├── tests/web_smoke.mjs         # Teste rápido da versão web  (npm run test:web)
├── data/seed.json              # Dados exportados do banco original (14 tabelas) — contém dados reais de clientes
├── windows/                    # Versão Windows (produção)
│   ├── evolucao_desktop.py     #   servidor Flask, rotas, regras, PDF e migrações de inicialização
│   ├── consolidacao.py         #   migrações de dados "rodar uma vez" (duplicados, cidades, observação)
│   ├── templates/              #   telas Jinja2 (inclui _heartbeat.html, obrigatório em toda tela)
│   ├── tests/                  #   testes automáticos + gerador de banco de teste
│   ├── build_exe.bat           #   gera dist\Evolucao.exe (PyInstaller)
│   ├── installer.iss           #   gera o instalador (Inno Setup 6)
│   └── README_WINDOWS.md       #   passo a passo para compilar e instalar
├── docs/
│   ├── ARQUITETURA.md          #   como tudo funciona (banco, rotas, regras, fluxos)
│   ├── HISTORICO_DE_MUDANCAS.md#   o que mudou, por quê e como foi testado
│   └── COMO_EDITAR.md          #   receitas práticas de edição
└── EVOLUCAO-DOS/               # Arquivos do sistema DOS original (somente referência)
```

---

## Como rodar a versão Web (desenvolvimento / prévia)

```bash
npm install
npm run dev          # http://localhost:3000
npm run lint         # checagem de tipos
npm run test:web     # teste rápido das telas e da nota
```

## Como testar a versão Windows (sem compilar)

```bash
pip install flask reportlab pillow
python -m unittest discover -s windows/tests -v
```
Os testes usam um banco **temporário** gerado a partir de `data/seed.json`; nunca tocam em `windows/evolucao.db`.

## Como gerar o `.exe` e o Instalador no Windows

Guia completo em [`windows/README_WINDOWS.md`](windows/README_WINDOWS.md). Resumo:

1. Coloque o `evolucao.db` (privado, **não** está no Git) dentro de `windows/`.
2. Dê dois cliques em `windows/build_exe.bat` (gera `windows/dist/Evolucao.exe`).
3. Só **depois**, abra `windows/installer.iss` no **Inno Setup 6** e clique em **Compile** (gera `Instalar_Evolucao_Lab.exe`).
   Compilar só o `.iss` reempacota o `.exe` antigo.

---

## Como enviar atualizações para o GitHub (com segurança)

O banco real (`evolucao.db`), os backups e as pastas de compilação **não podem** ir para o GitHub — eles têm os dados dos clientes
(o `.gitignore` já bloqueia, mas **não use `git add .`**). Adicione sempre os arquivos pelo nome:

```bash
git status
git add caminho/do/arquivo1 caminho/do/arquivo2
git diff --cached --stat        # confira: poucas linhas por arquivo, e nenhum .db
git commit -m "Descreve a mudança"
git push origin main
```

## Privacidade

`data/seed.json` contém nomes e telefones reais de clientes do laboratório. Se o repositório for público, considere torná-lo privado
(GitHub → Settings → Danger Zone → Change visibility) ou anonimizar o arquivo antes de compartilhar.

---

## Licença

Distribuído sob a licença **MIT** (veja o arquivo `LICENSE`). Sinta-se livre para adaptar, melhorar e reutilizar.
