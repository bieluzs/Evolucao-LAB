/TELA RESIDENT
ษออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออหออออออออออป
บ  Manutencao de Arquivo de Erros do Dataflex Da Moveis Trevisan   บ FLEXERRS บ
ฬออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออสออออออออออน
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ ERRO     Descricao do Erro                        Notas                     บ
บ ออออออออ ออออออออออออออออออออออออออออออออออออออออ ออออออออออออออออออออออออ  บ
บ                                                                             บ
บ [_____.] ________________________________________ ________________________  บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ     ________________________________________________________________ _      บ
บ                                                                             บ
บ                                                                             บ
บ             ______________________________________________                  บ
บ                                                                             บ
บ                                                                             บ
บ                    Pressione <HELP> para assistencia                        บ
ศอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออผ
/SUPPORT HELP
ษออออออออออออออออออออออออออออออออออออออออออออออออออหออออออออออป
บ MANUTENCAO DO ARQUIVO DE ERROS DATAFLEX - HELP   บ FLEXERRS บ
ฬออออออออออออออออออออออออออออออออออออออออออออออออออสออออออออออน
บ                                                             บ
บ  O arquivo de erros do DataFlex foi desenhado para permitir บ
บ  a modificacao das mensagens de erro padrao do DataFlex co- บ
บ  mo tambem permitir ao usuario que cadastre mensagens espe- บ
บ  cificas para sua aplicacao.                                บ
บ                                                             บ
บ  O numero da mensagem de erro e alocado pelo DataFlex.      บ
บ                                                             บ
บ  Caso voce queira criar sua propria mensagem de erro, nao   บ
บ  digite nada na janela do numero do erro e preencha o texto บ
บ  da mensagem.                                               บ
บ                                                             บ
บ  Pressione qq tecla para voltar a tela de Entrada de Dados  บ
ศอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออผ
/*
// =========================================================================
//          Este modulo pode ser distribuido com licencas de RUNTIME
// =========================================================================

// Este programa usa a macro ENTERGROUP para modificar o arquivo de ERROS.

CLEARSCREEN

PAGE SET TELA    AT 0 0
PAGE SET SUPPORT AT 1 2 COLORS 112 112

AUTOPAGE TELA
NAME ERRNUM DESCR NOTE
NAME COMMENT ANS PRESSKEY



STRING TMPSTR
INDICATOR OLDREC
INDICATOR SAVEIT
INDICATOR FLXKEYS_ON

OPEN FLEXERRS

START:

  // Inicializa buffer e tela

  CLEAR FLEXERRS
  CLEARFORM ERRNUM THRU NOTE           // Inicializa tela com sublinhados
  BLANKFORM COMMENT THRU PRESSKEY      // Inicializa linhas de comentarios

  INDICATE FLXKEYS_ON TRUE



  ENTERGROUP
    AUTOPAGE TELA
    ENTRY FLEXERRS.RECNUM              {AUTOFIND,RETAIN}
    ENTRY FLEXERRS.ERROR_DESCR
    ENTRY FLEXERRS.NOTE

    INDICATE FLXKEYS_ON FALSE


    INDICATE OLDREC STATUS FLEXERRS
    INDICATE SAVEIT TRUE

    [NOT OLDREC] BEGIN
      MOVE "Este erro nao foi cadastrado. Voce gostaria de cria-lo (S,N):" TO COMMENT
      MOVE "S" TO ANS
      ACCEPT ANS                         {CAPSLOCK,CHECK="SN "}
      INDICATE SAVEIT AS ANS EQ "S"
    END

    REREAD
  ENDGROUP

  [SAVEIT] SAVE FLEXERRS
  UNLOCK

  // Se for novo erro, mostrar o numero do erro assinalado.

  [NOT OLDREC SAVEIT] BEGIN
    MOVE "Seu novo erro, foi assinalado com o numero:  " TO TMPSTR
    APPEND TMPSTR FLEXERRS.RECNUM
    MOVE TMPSTR TO COMMENT
    BLANKFORM ANS
    MOVE "Favor pressionar <ENTER> para continuar" TO PRESSKEY
    ACCEPT ANS
  END

GOTO START

KEYPROC KEY.HELP
  HELP
  ENTAGAIN
RETURN

KEYPROC KEY.ESCAPE
ABORT



KEYPROC KEY.CLEAR
  [FLXKEYS_ON] RETURN START
  ENTAGAIN
RETURN

KEYPROC KEY.DELETE
  [FLXKEYS_ON] BEGIN
    IF NOT STATUS FLEXERRS ERROR 71
    [NOT ERR] BEGIN
      REREAD
        DELETE FLEXERRS
      UNLOCK
    END
    RETURN START
  END
  ENTAGAIN
RETURN

