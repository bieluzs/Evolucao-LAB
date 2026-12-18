# Histórico de mudanças

Registro do **que foi pedido, por que, o que mudou e como foi testado**. Serve para qualquer pessoa ou IA entender as decisões
por trás do código atual. Mais recente primeiro dentro de cada versão; a numeração abaixo segue a ordem em que o trabalho foi feito.

Convenção: **[Win]** = versão Windows (`windows/`) · **[Web]** = versão web (`server.ts`, `src/`, `views/`).

---

## Versão 2.1 — Dezembro de 2026

Resumo: o programa deixou de "cair" sozinho, os dados duplicados foram unidos, a nota ganhou cálculo do metal, observação e logotipo,
e o formulário de pedido mostra o total antes de emitir a nota.

### 1. Correção — erro "127.0.0.1 recusou a conexão" ao clicar

**Sintoma:** ao navegar (e, depois, ao ficar um tempo na nota e clicar em "Editar") o navegador mostrava erro de conexão em 127.0.0.1.
O servidor local tinha se encerrado sozinho.

**Causas (três, descobertas em momentos diferentes):**
1. O aviso "janela fechada" (`beforeunload`) disparava a **cada navegação**, e o servidor encerrava 1,8 s depois se a página seguinte demorasse.
2. O monitor encerrava o programa após ~16 s quando o processo do Edge terminava — o que acontece sempre que o Edge já está aberto
   (`msedge --app` entrega a janela à instância existente e sai).
3. `nota.html` é uma página independente (não herda `base.html`) e **não enviava heartbeat**; depois de abrir a nota o servidor concluía que a janela tinha fechado.

**O que mudou** [Win]:
- `evolucao_desktop.py`: `/api/janela-fechada` agora espera `CLOSE_GRACE_SECONDS = 25` e só encerra se nenhum heartbeat chegou depois do aviso;
  watchdog sem depender do processo do navegador (`IDLE_SHUTDOWN_SECONDS = 300`, `NEVER_OPENED_SECONDS = 180`).
- `templates/_heartbeat.html` (novo): script único de heartbeat (`pagehide`, `visibilitychange`, `pageshow`), incluído por `base.html` **e** `nota.html`.

**Testes:** reproduzido com os templates antigos (servidor morre) e comprovado com os novos (servidor vivo e "Editar" abre), usando servidor real + jsdom.
A versão web não tem desligamento automático e não foi afetada.

### 2. Correção — dados duplicados e cidades repetidas

**Sintoma:** "São José dos Campos" aparecia 3 vezes nos filtros; pacientes/dentistas/contatos duplicados.
**Causa:** grafias diferentes no banco (`SAO JOSÉ…`, `…CAMPOS SP`, UF vazia, erros como `POCOS DE CLADAS`, `SAO APULO`, `55O DE JANEIRO`).

**O que mudou:**
- [Win] `consolidacao.py` (novo) + chamada em `ensure_schema()` — **executa uma vez por banco**, com backup antes e transação:
  - cidades/UF padronizadas; dentistas duplicados unidos (dados diferentes preservados em `endcob`; pedidos/contas/cerâmica reapontados);
  - pacientes unidos **só quando mesmo nome e mesmo dentista** (nomes iguais de dentistas diferentes podem ser pessoas diferentes);
  - contatos unidos quando mesmo nome e mesma cidade/endereço; Antagônico/Cera duplicados unidos; aniversários inválidos limpos;
    4 pedidos com ano digitado errado (2033→2003 etc.) corrigidos.
- [Win/Web] Lista de cidades sem repetição e filtro por cidade equivalente (`city_options`/`city_filter_values`; `canonCity` no web);
  cidade/UF são normalizadas ao salvar dentista/contato.
- [Web] `data/seed.json` limpo com a mesma lógica (dentistas 158→156, pacientes 3.832→3.798, contatos 222→220, antagônico/cera 3→2).

**Testes:** nenhum registro órfão novo (contagem de referências quebradas idêntica à do banco original); migração idempotente; filtros e dropdowns conferidos.
**Não alterado de propósito:** 136 pedidos com data de saída anterior à de entrada e 1.441 sem data de entrada (não dá para saber o dia certo sem adivinhar).

### 3. Nota — remoção do cabeçalho "1ª via — Dentista / 2ª via — Laboratório"
[Win] `nota.html`, `nota_pdf()` · [Web] `nota.ejs`. A linha de corte virou apenas "✂ RECORTAR AQUI". As duas notas da folha continuam sendo impressas.

### 4. Nota — cálculo do metal
Campos **Preço da Grama** e **Peso da Peça** já existiam; passaram a ser **calculados e somados**:
`valor do metal = peso × preço`; `total = serviço + metal + débito − crédito` (ex.: 2 g × R$ 25 + R$ 180 = **R$ 230**).
Mostra "Cálculo do Metal: 2g × R$ 25,00 = R$ 50,00" e "Valor do Metal". Recalcula ao vivo na tela da nota; PDF idêntico; aceita `35,00`, `0,8`, `2g`, `R$ 25,00`.
[Win] `calc_metal()`, `nota.html`, `nota_pdf()` · [Web] `nota.ejs`. O valor do metal aparece **só na nota**; o campo `valor` do pedido continua sendo o do serviço.

### 5. Formulário de pedido — total antes de emitir a nota
O bloco de cálculo ganhou **Valor do Metal**, **Valor do Serviço** e **TOTAL (Serviço + Metal)** ao vivo; o botão "Calcular Total" foi removido (cálculo automático).
[Win] `form.html` · [Web] `form.ejs`.

### 6. Nota — novo layout do bloco financeiro
- "Valor do Metal" no lado **direito**, logo abaixo de "Valor do Serviço".
- Débito/Crédito Anterior na mesma linha; em seguida **trocados de lado** a pedido do dono: **Crédito à esquerda, Débito à direita**.
[Win] `nota.html` (grade de 2 colunas, `.fin-right`), `nota_pdf()` · [Web] `nota.ejs`. As 2 vias continuam cabendo em 1 folha A4.

### 7. Observação como texto livre + "OBS:" na nota; assinatura removida
**Pedido:** o campo Observação deve servir só para escrever; sair "OK", "EM ANDAMENTO" e afins; a nota perde "RECEBIDO POR (ASS.) / EM: __/__/__" e a linha
de assinatura, ganhando **OBS:** com o texto digitado.

**O que mudou:**
- Formulário: removidos botões rápidos (OK, EM ANDAMENTO, PAGO, URGENTE, PROVA…), lista de sugestões e o valor padrão "OK"; campo vazio, `maxlength=300`.
- Nota (HTML/PDF/web): bloco **OBS:** no lugar da assinatura (PDF quebra o texto em várias linhas; trunca com "..." se não couber).
- **Correção importante em `ensure_schema()`:** havia uma limpeza que, **a cada abertura**, trocava a observação por `OK` em pedidos sem data de saída ou
  com "andamento/pendente" no texto. Ela apagaria o que o usuário escreve. Foi removida (a parte que preenche `datas` ficou).
- **Migração única** `obs_somente_texto_v1` [Win] (`consolidacao.limpar_obs_status_uma_vez`): com backup, apaga da observação **somente** `OK`, `0K`, `EM ANDAMENTO`, `PENDENTE`
  (textos reais como "PAGO" permanecem). [Web] `obsClean` ignora esses valores na leitura.
- "Entregar pedido" (`POST /pedido/<id>/entregar`) só grava a data; não mexe mais na observação.

**Testes:** observação digitada (inclusive contendo "andamento") sobrevive a várias aberturas do programa; pedido sem data de saída mantém o texto; backup criado.
**Limitação conhecida:** as listas ainda consideram "pendente" um pedido cuja observação contém "andamento"/"pendente".

### 8. Remoção do botão "Marcar Entregue Hoje" do formulário
[Win] `form.html` · [Web] `form.ejs` (botão e função JS). A rota `POST /pedido/<id>/entregar` continua existindo.

### 9. Logotipo do laboratório na nota
**Pedido:** enviar um `.png` em Tabelas Técnicas e vê-lo no canto superior esquerdo da nota, antes do nome do laboratório.
**Implementação:** painel "Logotipo do Laboratório" em Tabelas Técnicas (envio, prévia, remover); PNG ≤ 2 MB guardado no `evolucao.db` (tabela `evolucao_assets`);
exibido em tela, impressão e PDF. Detalhes de validação e armazenamento em [ARQUITETURA.md §2.8](ARQUITETURA.md).
[Win] `evolucao_desktop.py` (`prepare_logo_png`, `png_estrutura_ok`, rotas `/lab/logo*`, `nota_pdf`), `nota.html`, `tabelas.html`, `build_exe.bat` (Pillow) ·
[Web] `server.ts`, `store.ts` (`validateLogoPng`, `data/logo.png`), `nota.ejs`, `tabelas.ejs`.

**Testes (navegador real):** arquivos inválidos recusados com aviso claro (texto disfarçado de PNG, JPG, PNG cortado, PNG com 1 byte alterado, > 2 MB);
válidos aceitos (transparente, paleta, 16 bits, com metadados); imagem enorme reduzida; logo no canto superior esquerdo sem sobrepor o título;
nome do laboratório muito longo encolhe no PDF; imagem corrompida no banco → PDF sai sem logo; 2 vias continuam em 1 folha.
**Falha encontrada e corrigida durante os testes:** a versão web aceitava PNG truncado (só conferia o cabeçalho). Agora as duas versões validam
a estrutura inteira e o CRC de cada bloco.

### 10. Infraestrutura e documentação
- `.gitignore` criado (o repositório não tinha): impede versionar `evolucao.db`, `backups/`, `dist/`, `node_modules/` etc. O README mandava usar `git add .`,
  o que enviaria dados reais dos clientes; o fluxo foi corrigido.
- `README.md`, `AGENTS.md`, `CLAUDE.md`, `docs/ARQUITETURA.md`, este histórico e `docs/COMO_EDITAR.md` / `windows/README_WINDOWS.md` atualizados.
- `windows/tests/` (novo): testes automáticos da versão Windows e gerador de banco de teste a partir do `seed.json`.

---

## Pendências e ideias futuras
- Separar "pendente" da palavra "andamento" na observação (hoje as listas ainda leem o texto).
- A abertura do programa apaga pacientes sem nenhum pedido (comportamento antigo): um paciente cadastrado ainda sem pedido some.
- 136 pedidos com datas de saída anteriores às de entrada e 1.441 sem data de entrada aguardam revisão do dono.
- Versão web: não redimensiona o logotipo (só valida e limita a 2 MB).
- O repositório é público e `data/seed.json` contém dados reais de clientes; considere torná-lo privado ou anonimizar o seed.
- Testes de interface automatizados (Playwright) ainda não fazem parte do repositório; os testes atuais cobrem regras, rotas e arquivos gerados.
