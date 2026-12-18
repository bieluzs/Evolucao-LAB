# Como Compilar e Instalar no Windows

Este guia usa exatamente as ferramentas que você já instalou no seu PC:
- **Python 3.12** (64-bit, no PATH)
- **Pacotes Python:** `flask`, `reportlab`, `pillow`, `pyinstaller` (o `build_exe.bat` instala sozinho; precisa de internet na primeira vez)
- **Inno Setup 6**

---

## Passo 1 — Copiar o banco `evolucao.db` e o ícone verde `evolucao.ico`

Copie o arquivo **`evolucao.db`** e o seu **ícone verde** renomeado para **`evolucao.ico`** (da pasta do `EVOLUCAO-DOS`) para dentro desta pasta `windows\`:

```text
windows\
├── evolucao.db          <-- coloque aqui
├── evolucao.ico         <-- coloque aqui o ícone verde
├── evolucao_desktop.py
├── build_exe.bat
├── installer.iss
└── templates\
```

---

## Passo 2 — Gerar o executável `Evolucao.exe`

1. Abra o Prompt de Comando (ou dê dois cliques em `build_exe.bat`).
2. O script vai:
   - Garantir que `flask`, `reportlab`, `pillow` (tratamento do logotipo) e `pyinstaller` estão instalados;
   - Gerar o executável único `windows\dist\Evolucao.exe` com as telas HTML embutidas;
   - Copiar o `evolucao.db` para `windows\dist\evolucao.db`.

> **Importante:** Quando o `Evolucao.exe` abre, ele lê e grava **sempre no `evolucao.db` da mesma pasta** e cria um backup automático diário dentro da subpasta `backups\`.

---

## Passo 3 — Criar o Instalador para o PC do seu pai (Inno Setup 6)

1. Abra o programa **Inno Setup Compiler**.
2. Vá em **File → Open...** e selecione `windows\installer.iss`.
3. Clique no botão **Compile** (ícone de play verde / `Ctrl+F9`).
4. Será gerado o instalador `windows\Output\Instalar_Evolucao_Lab.exe`.

### Por que esse instalador é seguro para o seu pai?
- Ele instala em `%LOCALAPPDATA%\EvolucaoLab` (pasta do usuário no Windows), evitando bloqueios de permissão do Windows (`Program Files`) na hora de salvar novos pedidos no `evolucao.db`.
- O arquivo `evolucao.db` está marcado com `Flags: onlyifdoesntexist` — ou seja, **se você lançar uma atualização do programa no futuro e instalar por cima, o banco de dados do seu pai NÃO será sobrescrito**.
- Cria atalho direto na Área de Trabalho e no Menu Iniciar.

---

## Onde ficam os dados depois de instalado

- Programa e banco: `%LOCALAPPDATA%\EvolucaoLab\` (`Evolucao.exe`, `evolucao.db`, pasta `backups\`).
- O **logotipo** da nota fica dentro do `evolucao.db` (tabela `evolucao_assets`), então os backups já o incluem.
- **Faça uma cópia do `evolucao.db` antes de atualizar o programa.** O instalador não sobrescreve o banco, mas copiar é sempre mais seguro.

## O que acontece na primeira abertura de uma versão nova

O programa prepara o banco sozinho, **uma única vez por banco**, e sempre guarda uma cópia antes em `backups\`:

| Cópia criada | Quando | O que a rotina faz |
|---|---|---|
| `evolucao-antes-da-consolidacao.db` | 1ª abertura com a consolidação | Une dentistas/pacientes/contatos duplicados e padroniza cidades |
| `evolucao-antes-da-limpeza-obs.db` | 1ª abertura com observação livre | Apaga da observação só `OK`, `0K`, `EM ANDAMENTO`, `PENDENTE` |

Além disso, existe o backup diário `evolucao-AAAA-MM-DD.db`. Mais detalhes em [`../docs/ARQUITETURA.md`](../docs/ARQUITETURA.md).

## Se aparecer "127.0.0.1 recusou a conexão"

O programa se desliga sozinho quando não recebe o "sinal de vida" da janela. Toda tela precisa incluir `templates/_heartbeat.html`
(veja a seção "Heartbeat" em `docs/ARQUITETURA.md`). Se criar uma tela nova, inclua o arquivo.
