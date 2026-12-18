# Arquitetura — como o Evolução Lab funciona por dentro

Este documento descreve **tudo** que é preciso saber para entender e modificar o sistema:
as duas versões, o banco de dados, as regras de negócio, cada tela, os fluxos especiais
(nota, logotipo, backup, desligamento automático) e como compilar/instalar.

> Documentos relacionados: [AGENTS.md](../AGENTS.md) (regras para quem vai editar) ·
> [HISTORICO_DE_MUDANCAS.md](HISTORICO_DE_MUDANCAS.md) (o que mudou e por quê) ·
> [COMO_EDITAR.md](COMO_EDITAR.md) (receitas práticas) · [../windows/README_WINDOWS.md](../windows/README_WINDOWS.md).

---

## 1. Visão geral

O sistema substituiu um programa DOS/DataFlex (a pasta `EVOLUCAO-DOS/` guarda os arquivos originais, só para referência
histórica; nada a executa). Ele cobre:

- **Livro de Registro** — lista de pedidos de serviço, com filtros, busca e ordenação.
- **Pedido** — cadastro/edição de um serviço (dentista, paciente, serviço, cor, metal, valores, observação).
- **Nota de Serviços** — documento impresso/PDF entregue ao dentista (2 vias na mesma folha A4, ou A5, ou A4).
- **Dentistas**, **Pacientes**, **Peças e Serviços** (catálogo), **Tabelas Técnicas** (cores, metais, formas de pagamento,
  antagônicos, cera, endereço e logotipo do laboratório).
- **Financeiro** — Contas a Receber e Livro Caixa. **Agenda** — compromissos, telefones e queima de cerâmica.

### Duas implementações do mesmo produto

```text
Evolucao-LAB/
├── windows/                    ← VERSÃO DE PRODUÇÃO (Python + Flask + SQLite), vira o Evolucao.exe
│   ├── evolucao_desktop.py       servidor, rotas, regras, PDF, migrações de inicialização
│   ├── consolidacao.py           migrações de dados "rodar uma vez" (duplicados, cidades, observação)
│   ├── templates/*.html          telas (Jinja2)
│   ├── tests/                    testes automáticos (unittest) + gerador de banco de teste
│   ├── build_exe.bat             gera dist\Evolucao.exe (PyInstaller)
│   ├── installer.iss             gera o instalador (Inno Setup 6)
│   └── make_ico.py, evolucao.ico ícone
├── server.ts + src/store.ts    ← VERSÃO WEB (Node/Express/EJS) — prévia e desenvolvimento
├── views/*.ejs                   telas da versão web
├── data/seed.json              ← dados de exemplo/legado usados pela versão web (14 tabelas)
├── docs/                       ← documentação
└── EVOLUCAO-DOS/               ← arquivos do sistema antigo (somente referência)
```

| Aspecto | Windows | Web |
|---|---|---|
| Persistência | SQLite `evolucao.db` ao lado do `.exe` | `seed.json` (somente leitura) + `data/runtime_changes.json` (alterações) |
| PDF da nota | Sim (ReportLab) | Não (usa impressão do navegador) |
| Backup automático | Sim | Não |
| Desligamento automático | Sim (heartbeat) | Não |
| Migrações de dados | `consolidacao.py` + `ensure_schema()` | O próprio `seed.json` já está consolidado |

As duas devem se comportar igual para o usuário. Ao mudar uma funcionalidade, mude as duas.

---

## 2. Versão Windows (produção)

### 2.1 Como o programa inicia (`if __name__ == "__main__"` em `evolucao_desktop.py`)

1. `ensure_daily_backup()` — copia `evolucao.db` para `backups/evolucao-AAAA-MM-DD.db` (uma vez por dia).
2. `ensure_schema()` — prepara o banco (ver 2.3). **Roda a cada abertura.**
3. `pick_port()` — usa a porta `5055`; se estiver ocupada, uma porta livre aleatória.
4. Abre uma janela do **Edge/Chrome em modo aplicativo** (`--app=http://127.0.0.1:PORTA/`); sem eles, usa o navegador padrão.
5. `start_window_watchdog()` — thread que encerra o programa quando a janela some (ver 2.7).
6. `app.run(host="127.0.0.1", ...)` — servidor Flask só local.

Onde ficam os arquivos: `APP_DIR` é a pasta do `.exe` (ou do `.py` em desenvolvimento). `DB_PATH = APP_DIR/evolucao.db`,
`BACKUP_DIR = APP_DIR/backups`. Quando instalado pelo instalador, tudo fica em `%LOCALAPPDATA%\EvolucaoLab\`.
Os templates ficam embutidos no `.exe` (`sys._MEIPASS/templates`).

### 2.2 Banco de dados (SQLite) — tabelas e campos

Os nomes vêm do sistema DOS (`E1.DAT`…); os campos têm nomes curtos herdados dele.

| Tabela | Origem DOS | Conteúdo | Campos principais |
|---|---|---|---|
| `dentists` | E1 | Dentistas/clientes | `nome, end, bairro, cep1, cep2, cid, uf, fone, coml` (fone comercial)`, endcob` (end. de cobrança/obs)`, data1, data2` (dia e mês do aniversário) |
| `patients` | E2 | Pacientes | `id, paciente` (só o nome) |
| `order_services` | E3 | Descrição do serviço em 2 linhas | `id, desc1, desc2` |
| `colors` | E4 | Escala de cores | `id, cor, ativo` |
| `antagonists` | E5 | Antagônico (SIM/NÃO) | `id, anta` |
| `waxes` | E6 | Relação em cera (SIM/NÃO) | `id, cera` |
| `metals` | E7 | Metais | `id, desc, ativo` |
| **`orders`** | E8 | **Livro de pedidos** | veja 2.2.1 |
| `receivables` | E9 | Contas a receber | `data, ccli` (cliente = id do dentista)`, cfor` (forma de pagto = `e10_misc.id`)`, venc, valorv` (valor)`, valorj` (juros)`, valort` (= valorv + valorj)`, valord` (desconto)`, valorl` (líquido = valort − valord)`, datapg, ref` |
| `e10_misc` | E10 | Formas de pagamento | `id, desc, ativo` |
| `ledger` | E17 | Livro Caixa | `data, desc1, desc2, valor, cod` (**1 = entrada, 2 = saída**) |
| `agenda` | E20 | Compromissos | `data, hora, desc1, desc2, desc3` |
| `contacts` | E22 | Catálogo de telefones | `nome, end, bairro, cep1, cep2, cid, uf, foner` (residencial)`, fonec` (comercial)`, fonece` (celular)`, fonerc` (recado)`, obs` |
| `e23_misc` | E23 | Queima de cerâmica | `reg, cdent, cpac, ccor, desc1..desc4` |
| `evolucao_meta` | — (novo) | Chave/valor: configurações e flags de migração | `chave, valor` |
| `evolucao_assets` | — (novo) | Arquivos binários (logotipo) | `nome, tipo, dados (BLOB), atualizado` |

Chaves usadas em `evolucao_meta`: `lab_nome, lab_endereco, lab_cidade, lab_telefone, lab_configured` (cabeçalho da nota),
`metals_default_filtered_v1`, `consolidacao_v1`, `consolidacao_v1_log`, `obs_somente_texto_v1` (flags de migração já executada).

#### 2.2.1 A tabela `orders` (o coração do sistema)

| Coluna SQLite | Nome no Python/templates | Significado |
|---|---|---|
| `id` | `id` | Número do pedido (= número da nota) |
| `datae` | `datae` | Data de **e**ntrada (`AAAA-MM-DD`) |
| `cdent` | `cdent` | Código do dentista → `dentists.id` |
| `cpac` | `cpac` | Código do paciente → `patients.id` |
| `codser` | `codser` | Código do serviço → `order_services.id`. **Se 0/vazio, usa o próprio `orders.id`** |
| `scor` | `scor` | Cor → `colors.id` |
| `canta` | `canta` | Antagônico → `antagonists.id` |
| `ccera` | `ccera` | Cera → `waxes.id` |
| `cmetal` | `cmetal` | Metal → `metals.id` |
| `datas` | `datas` | Data de **s**aída/entrega |
| `valor` | `valor` | **Valor do serviço**, texto pt-BR (`"180,00"`) |
| `obs` | `obs` | **Observação — texto livre** (sai impressa na nota como "OBS:") |
| `peso_grama` | `pesoGrama` | **Preço da grama** do metal (texto, `"25"` ou `"35,00"`) |
| `peso_peca` | `pesoPeca` | **Peso da peça** em gramas (texto, `"2"` ou `"0,8"`) |

> No banco real, `orders` também tem colunas legadas desnormalizadas (`ndent, npac, desc1, desc2, ncor, nanta, nce, …`: nomes copiados do sistema DOS).
> O programa grava vazio nelas e **lê sempre pelos JOINs**; ignore-as. Elas não existem no `seed.json`.

> **JOIN obrigatório:** `LEFT JOIN order_services s ON s.id = COALESCE(NULLIF(o.codser,0), o.id)`.
> A consulta padrão de pedidos é a constante `SEL_ORDER` em `evolucao_desktop.py`.

### 2.3 `ensure_schema()` — o que roda a cada abertura

Em ordem (tudo idempotente; leia o aviso no fim):

1. Cria `evolucao_meta`; adiciona colunas `peso_grama`/`peso_peca` em `orders` e `ativo` em `colors/metals/e10_misc` se faltarem.
2. Uma vez (`metals_default_filtered_v1`): deixa ativos só os metais `1, 2, 3, 4 e 6`.
3. **Uma vez** (`consolidacao_v1`): copia o banco para `backups/evolucao-antes-da-consolidacao.db` e roda `consolidacao.consolidar_uma_vez()`:
   padroniza cidades/UF, junta dentistas/pacientes/contatos duplicados, junta Antagônico/Cera duplicados, corrige aniversários inválidos
   e anos digitados errado nas datas. Tudo numa transação (rollback se falhar); o mapa "id antigo → novo" fica em `evolucao_meta.consolidacao_v1_log`.
4. **Uma vez** (`obs_somente_texto_v1`): backup `evolucao-antes-da-limpeza-obs.db` e apaga da observação **só** os valores que eram status puros
   (`OK`, `0K`, `EM ANDAMENTO`, `PENDENTE`). Textos reais ficam.
5. A cada abertura: preenche `datas` (com `datae`, ou `2026-01-01`) nos pedidos sem data de saída. **Nunca mexe na observação.**
6. A cada abertura: apaga pacientes sem nenhum pedido (comportamento antigo mantido — **cuidado:** um paciente cadastrado que ainda
   não tem pedido some na próxima abertura).

> ⚠️ O que está em `ensure_schema()` roda sempre. Qualquer limpeza nova deve ser "uma vez" (flag + backup + rollback), nunca
> sobrescrever campos digitados pelo usuário. Já aconteceu: uma limpeza antiga trocava a observação por `OK` a cada abertura.

### 2.4 Rotas (todas em `evolucao_desktop.py`)

| Área | Rotas |
|---|---|
| Livro de Registro | `GET /` (filtros: `q, dentista, paciente_id, cor, metal, de, ate, status=todos\|pendentes\|sem_entrega\|entregues, sort, dir, p`; 40 por página) |
| Pedido | `GET /pedido/novo` · `GET /pedido/<id>` · `POST /pedido/salvar` (botão com `acao=lista` volta ao livro; qualquer outro abre a nota) · `POST /pedido/<id>/entregar` · `POST /pedido/<id>/excluir` |
| Nota | `GET /nota/<id>` (`formato=2vias\|a5\|a4, debito, credito, grama, peca, specs`) · `GET /nota/<id>/pdf` (mesmos parâmetros) · `POST /api/nota/<id>/pesos` (grava preço da grama e peso) |
| Serviços | `GET /servicos` · `POST /servicos/salvar` · `POST /servicos/<id>/excluir` |
| Dentistas | `GET /dentistas` · `POST /dentistas/salvar` · `GET /dentistas/<id>/relatorio` |
| Pacientes | `GET /pacientes` · `POST /pacientes/salvar` · `POST /pacientes/<id>/excluir` · `GET /api/pacientes` (autocomplete) |
| Tabelas Técnicas | `GET /tabelas` · `POST /tabelas/salvar` · `POST /tabelas/alternar` · `POST /lab/salvar` (endereço) · `GET /lab/logo` · `POST /lab/logo` · `POST /lab/logo/remover` |
| Financeiro | `GET /financeiro` · `/financeiro/receber/salvar\|<id>/baixar\|<id>/excluir` · `/financeiro/caixa/salvar\|<id>/excluir` |
| Agenda | `GET /agenda` (abas) · `/agenda/salvar` · `/agenda/contato/salvar` · `/agenda/ceramica/salvar` (+ `…/<id>/excluir`) |
| Sistema | `POST /api/heartbeat` · `POST /api/janela-fechada` · `POST /sair` |

Convenções: após salvar, a rota redireciona com `?ok=<código>`; `NOTICE_MAP` traduz o código na faixa de aviso (`noticeBar` em `base.html`).
Redirecionamentos são **caminhos relativos** (nunca `http://host…`).

### 2.5 Regras de negócio importantes

**Pedido pendente** (`enrich_order` e filtro `status=pendentes`): sem `datas` **ou** a observação contém "ANDAMENTO" ou "PENDENTE".
> Efeito colateral conhecido: escrever "pendente de prova" na observação faz o pedido aparecer como pendente nas listas.

**Valor do metal e total da nota** (`calc_metal`, `parse_num_solto`):
```
valor_metal = peso_da_peça × preço_da_grama           (só calcula se os dois forem > 0; arredonda a 2 casas, meio para cima)
total       = valor_serviço + valor_metal + débito_anterior − crédito_anterior
```
Exemplo: peça 2 g × R$ 25,00 = R$ 50,00; serviço R$ 180,00 → **total R$ 230,00**. Aceita `35,00`, `0,8`, `2g`, `R$ 25,00`.
`débito` e `crédito` vêm da URL da nota (digitados na própria tela da nota), não do banco.
O mesmo cálculo existe em Python (`calc_metal`), no JavaScript da nota (`calcMetal()`), no formulário de pedido e no EJS da versão web — mantenha os quatro iguais.

**Formulário de pedido:** mostra ao vivo "Valor do Metal", "Valor do Serviço" e **"TOTAL (Serviço + Metal)"** antes de emitir a nota.

**Cidades:** `consolidacao.canon_city()` normaliza (maiúsculas, sem acento, corrige erros conhecidos, preenche UF). Dentistas e contatos são
salvos já normalizados; o filtro de cidade (`city_options`/`city_filter_values`) mostra cada cidade uma única vez.

**Observação:** texto livre (até 300 caracteres no formulário), impressa como **OBS:** na nota. Não há mais botões de status.

### 2.6 A Nota de Serviços

Três formatos: `2vias` (padrão: duas notas completas empilhadas numa folha A4 com linha de corte "✂ RECORTAR AQUI"), `a5`, `a4`.

Conteúdo, de cima para baixo: **logotipo** (canto superior esquerdo, opcional) · nome/endereço do laboratório · "NOTA DE SERVIÇOS — Nº" ·
data de entrada · dentista · paciente · serviços · preço da grama / peso da peça · **cálculo do metal** · especificações (cor, metal, antagônico, cera) ·
bloco financeiro · **OBS:**

```
DATA ENTREGA                  VALOR DO SERVIÇO
                              VALOR DO METAL
CRÉDITO ANTERIOR              DÉBITO ANTERIOR
VALOR TOTAL A PAGAR
OBS: <texto da observação do pedido>
```

Não existem mais "1ª via/2ª via" no cabeçalho nem campo de assinatura ("RECEBIDO POR"). Existem **duas renderizações** da mesma nota, que
precisam ficar idênticas: HTML (`templates/nota.html`, usado para tela/impressão do navegador) e PDF (função `nota_pdf()` com ReportLab,
coordenadas em milímetros; o texto da observação quebra em várias linhas e é truncado com "..." se não couber).

Na tela da nota, os campos debito/crédito/grama/peça recalculam tudo ao vivo (JS `recalc()`), atualizam o link "Baixar PDF" e salvam grama/peça
no pedido (`/api/nota/<id>/pesos`, com atraso de 350 ms após parar de digitar).

### 2.7 Heartbeat — como o programa se desliga sozinho

O `.exe` não tem botão "fechar servidor": ele se encerra quando a janela fecha. Funciona assim:

- Toda página envia `POST /api/heartbeat` a cada 3 s (`templates/_heartbeat.html`, incluído por `base.html` **e por `nota.html`**).
- Ao descarregar a página (`pagehide`) manda `POST /api/janela-fechada`. Isso também ocorre **a cada clique de navegação**, então o servidor
  **espera `CLOSE_GRACE_SECONDS = 25 s`** e só encerra se **nenhum** heartbeat chegou depois do aviso.
- Watchdog: encerra se passar `IDLE_SHUTDOWN_SECONDS = 300 s` sem heartbeat; se a janela nunca abriu, `NEVER_OPENED_SECONDS = 180 s`.
- Não depende do processo do navegador (o `msedge --app` entrega a janela a uma instância já aberta e termina na hora).

> Toda tela HTML nova **deve** incluir `{% include "_heartbeat.html" %}`. Sem ele o servidor morre e o usuário vê
> "127.0.0.1 recusou a conexão". Foi exatamente o bug que acontecia ao ficar na tela da nota e clicar em "Editar".

### 2.8 Logotipo do laboratório

- Enviado em **Tabelas Técnicas → Logotipo do Laboratório** (`POST /lab/logo`, multipart, campo `logo`). Só **PNG**, até **2 MB**.
- Validação (`prepare_logo_png`): assinatura PNG, dimensões, **estrutura completa e CRC de cada bloco** (`png_estrutura_ok`), tamanho de pixels
  (≤ 25 milhões); com Pillow, abre/normaliza e reduz o maior lado a **700 px**. Falhas voltam como aviso (`logo_nao_png`, `logo_grande`, `logo_invalido`…).
- Guardado no próprio banco (`evolucao_assets`, nome `logo`, com `atualizado` = versão). Servido em `GET /lab/logo?v=<versão>` com cache longo
  (a versão na URL invalida o cache). Entra em `get_lab_config()` como `logoUrl`/`temLogo`, disponível em todos os templates (`lab`).
- Na nota HTML: `<img class="nota-logo">` posicionado à esquerda no cabeçalho (o texto continua centralizado, com folga lateral). No PDF: `drawImage`
  com transparência; se a imagem falhar, o PDF sai sem logotipo.
- Versão web: arquivo `data/logo.png` (envio por `fetch` com `Content-Type: image/png`; validação equivalente em `validateLogoPng`, sem redimensionar).

### 2.9 Migrações de dados (`windows/consolidacao.py`)

Módulo independente, sem Flask. Funções principais: `canon_city`, `consolidar` / `consolidar_uma_vez`, `limpar_obs_status_uma_vez`.
Padrão a seguir para novas migrações: **flag em `evolucao_meta` + backup antes + transação + log do que mudou + idempotência.**
O mesmo módulo foi usado para limpar `data/seed.json` (carregando o seed num SQLite temporário, rodando `consolidar()` e exportando de volta).

### 2.10 Compilar e instalar

1. `windows/evolucao.db` precisa existir (privado, não está no Git).
2. `windows\build_exe.bat` → `pip install flask reportlab pillow pyinstaller`, depois PyInstaller `--onefile --noconsole`, templates embutidos
   (`--add-data "templates;templates"`), Pillow declarado (`--hidden-import PIL.Image`, `PIL.PngImagePlugin`); copia o banco para `dist\`.
3. `windows\installer.iss` (Inno Setup 6) empacota `dist\Evolucao.exe` e `dist\evolucao.db` (`onlyifdoesntexist` — **reinstalar nunca sobrescreve o banco**)
   em `%LOCALAPPDATA%\EvolucaoLab`, com atalhos.

> Compilar só o `.iss` reempacota o `.exe` antigo. Mudou algo em `windows/`? Rode `build_exe.bat` **antes**.

---

## 3. Versão Web

- `server.ts` (Express 5): define rotas equivalentes às do Windows, middlewares (`urlencoded`, `json`), `res.locals.lab`, `withQuery`/`sortUrl` etc.
  Parâmetros "transitórios" que não devem ser propagados em links ficam na lista de `withQuery` (inclui `editar_lab`, `editar_logo`).
- `src/store.ts`: **todas** as regras e o acesso a dados. Carrega `data/seed.json` em memória e aplica por cima `data/runtime_changes.json`
  (objeto `RuntimeChanges` com os registros alterados e listas `deleted*`). `flushChanges()` grava de volta. Exporta as funções usadas pelo servidor
  (`listOrders`, `saveOrder`, `getLabConfig`, `saveLogo`, `canonCity`, `parseValor`, …).
- `views/*.ejs`: telas; `views/partials/header.ejs` (menu + CSS global) e `footer.ejs`.
- Diferenças: sem PDF, sem backup, sem heartbeat, sem migrações de inicialização; observação "OK/EM ANDAMENTO" legada é limpa na leitura
  (`obsClean` em `store.ts`).

Comandos: `npm install` · `npm run dev` (porta `PORT` ou 3000) · `npm run lint` (`tsc --noEmit`).

---

## 4. Dados de exemplo (`data/seed.json`)

Exportação do banco original em 14 tabelas (mesmos nomes da seção 2.2). **Contém dados reais de clientes** (nomes, telefones) — trate como
sensível: não replique esses dados em documentação/testes/issues. Já está **consolidado** (cidades padronizadas, duplicados unidos, datas com ano
digitado errado corrigidas). A observação legada (`OK`, `EM ANDAMENTO`…) continua no arquivo e é ignorada na leitura pela versão web (`obsClean`);
no Windows ela é apagada do banco pela migração `obs_somente_texto_v1`.

---

## 5. Pontos de atenção (resumo)

1. Duas versões: mantenha-as equivalentes.
2. `ensure_schema()` roda a cada abertura — não sobrescreva dados do usuário.
3. Toda página HTML precisa do heartbeat.
4. Sempre `COALESCE(NULLIF(codser,0), id)` no JOIN de serviços.
5. Valores monetários são texto pt-BR — use os parsers.
6. O `.exe` só muda depois de `build_exe.bat`.
7. Nunca versionar `evolucao.db`/backups; não usar `git add .`.
8. Nota: HTML e PDF são duas implementações — altere as duas.
