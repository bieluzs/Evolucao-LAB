# Evolução Lab — Sistema de Gestão para Laboratório de Prótese Dentária

Sistema **open source** (licença MIT) desenvolvido para substituir o sistema legado em MS-DOS (DataFlex) do laboratório **Evolução — Prótese Dentária** (Andradas/MG), mantendo 100% do histórico de clientes, pacientes, pedidos, financeiro e agenda em um aplicativo simples, rápido e fácil de imprimir em qualquer impressora comum.

---

## Estrutura do Projeto (O que cada pasta e arquivo faz)

```text
Evolucao-LAB/
├── server.ts                  # Servidor web Express (usado na prévia web / Node.js)
├── src/
│   └── store.ts               # Regras de negócio, filtros, buscas e persistência em JSON
├── views/                     # Telas HTML (EJS) da versão web
│   ├── partials/header.ejs    # Barra lateral, menu, cores e CSS global
│   ├── partials/footer.ejs    # Fechamento do layout e controle de menu mobile
│   ├── lista.ejs              # Livro de Registro (lista principal de pedidos + filtros avançados)
│   ├── form.ejs               # Cadastro e edição de pedidos (busca por código/nome, pesos, Cor, Metal)
│   ├── nota.ejs               # Nota de Serviços (2 Vias na mesma folha A4, A5, A4 + Pesos e Débito/Crédito)
│   ├── servicos.ejs           # Catálogo e edição de Peças e Serviços (E3)
│   ├── dentistas.ejs          # Cadastro e listagem de dentistas/clientes
│   ├── dentista_relatorio.ejs # Relatório de serviços por dentista (com filtro de período)
│   ├── pacientes.ejs          # Cadastro e busca de pacientes por código ou nome
│   ├── financeiro.ejs         # Contas a Receber e Livro Caixa (edição, exclusão e filtros)
│   ├── agenda.ejs             # Agenda, Telefones e Queima de Cerâmica (edição e filtros)
│   ├── tabelas.ejs            # Cores, Metais (1–4 e 6 ativos), Antagônicos, Cera e Pagamento
│   └── sair.ejs               # Tela de encerramento de sessão
├── data/
│   └── seed.json              # Base completa exportada do evolucao.db (14 tabelas)
├── windows/                   # Versão Desktop para Windows (.exe + Instalador)
│   ├── evolucao_desktop.py    # Servidor Python (Flask + SQLite + ReportLab PDF)
│   ├── templates/             # Telas HTML (Jinja2) usadas pelo .exe no Windows
│   ├── build_exe.bat          # Script que gera dist\Evolucao.exe com PyInstaller
│   ├── installer.iss          # Script do Inno Setup 6 para gerar o instalador Windows
│   └── README_WINDOWS.md      # Passo a passo para compilar e instalar no PC
└── docs/
    └── COMO_EDITAR.md         # Guia prático de como alterar telas, campos e banco
```

---

## Como rodar a versão Web (desenvolvimento / prévia)

```bash
npm install
npm run dev
```

Acesse `http://localhost:3000` no navegador.

---

## Como gerar o `.exe` e o Instalador no Windows

Veja o guia completo em [`windows/README_WINDOWS.md`](windows/README_WINDOWS.md). Resumo rápido:

1. Coloque o arquivo `evolucao.db` dentro da pasta `windows/`.
2. Dê dois cliques em `windows/build_exe.bat` (gera `windows/dist/Evolucao.exe` com o banco junto).
3. Abra `windows/installer.iss` no **Inno Setup 6** e clique em **Compile** para gerar o instalador `Instalar_Evolucao_Lab.exe`.

---

## Como enviar atualizações para o seu GitHub

Quando você baixar ou editar este projeto no seu computador:

```bash
git status
git add .
git commit -m "Atualiza layout, documentacao e versao Windows"
git push origin main
```

---

## Licença

Distribuído sob a licença **MIT** (veja o arquivo `LICENSE`). Sinta-se livre para adaptar, melhorar e reutilizar.
