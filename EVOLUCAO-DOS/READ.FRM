/GFILE (updated 6/4/86 -- MAD)
   ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ

        Primeiramente, selecione o arquivo DataFlex que recebera os dados.
                ________________________________________________


  NUMERO        NOME DATAFLEX                         NOME BASE
  ออออออ    ออออออออออออออออออออออ    ออออออออออออออออออออออออออออออออออออออออ
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________
   __.      ______________________    ________________________________________

        Por favor, digite o numero do arquivo que recebera os dados: __.
           (PgDn para mais, PgUp para recomecar. Help Disponivel)
/FILEHELP HELP
ษอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออป
บ -------------------------  SELECAO DE ARQUIVOS  ------------------------- บ
บ                                                                           บ
บ Este utilitario ira auxilia-lo na construcao de programas para ler arqui- บ
บ vo ASCII padrao para um arquivo DataFlex ja existente.                    บ
บ                                                                           บ
บ Nesta secao selecione o arquivo DataFlex que recebera os dados.           บ
บ Digite o numero correspondente ao arquivo desejado.                       บ
บ                                                                           บ
บ Se seu arquivo nao esta na lista, pressione REGISTRO POSTERIOR para ver   บ
บ mais arquivos.                                                            บ
บ                                                                           บ
บ Para repetir a lista do inicio, pressione REGISTRO ANTERIOR               บ
บ                                                                           บ
บ                                                                           บ
บ Pressione qualquer tecla para retornar ao menu de selecao.                บ
ศอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออผ
/PARAM
      ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ

      Este utilitario ira auxilia-lo na criacao de programas para a carga
      de dados oriundos de um arquivo ASCII para um arquivo DataFlex


      ARQUIVO DATAFLEX QUE RECEBERA OS DADOS: ________



      Agora digite o nome do arquivo ASCII de onde os dados serao lidos:

      ARQUIVO ASCII: _________________________________



      O programa fonte que sera gerado deve possuir um nome. Digite o
      nome do arquivo que contera o programa fonte. CUIDADO... caso
      o nome do arquivo dado seja de um arquivo ja existente, este
      sera destruido.

      NOME DO PROGRAMA: ________________________________________
/FMAT
    ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ

     Alguns arquivos ASCII cada elemento em uma linha, ou seja, cada
     registro contem multiplas linhas. Este seria um arquivo delimitado
     por linha.

     Outros arquivos tem seus elementos contidos em uma unica linha
     separados por virgula. Este seria um arquivo delimitado por virgula.

     DIGITE "L" PARA UM ARQUIVO DELIMITADO POR LINHA;
         OU "V" PARA UM ARQUIVO DELIMITADO POR VIRGULA: _


     Voce pode selecionar quais elementos do arquivo ASCII irao para o
     arquivo DataFlex, ou dizer ainda que o arquivo ASCII possue os mesmos
     elementos do arquivo DataFlex.

     Para que o arquivo ASCII seja lido para um arquivo DataFlex com definicao
     identica, o arquivo ASCII deve possuir o mesmo numero de elementos,
     os mesmos tipos de campos e a mesma ordem que o arquivo DataFlex.

     O ARQUIVO ASCII E' IDENTICO AO ARQUIVO DATAFLEX ? (S/N): _
/FMAT2
     ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ




     Antes de comecar a selecao dos campos que irao ao arquivo DataFlex, voce
     deve saber quantos campos existem em cada registro do arquivo ASCII.




     QUANTOS CAMPOS POSSUE O ARQUIVO ASCII? __.

/NAMES
                        ฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤ       ARQUIVO: __________

  CAMPO#  NOME             CAMPO#  NOME              CAMPO#  NOME
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________
     __.  _______________     __.  _______________      __.  _______________

      CAMPO __. DO ARQUIVO ASCII VAI PARA O CAMPO# __. DO ARQUIVO DATAFLEX

   REGISTRO POSTERIOR para mais campos        REGISTRO ANTERIOR recomeca campos
   RETURN despreza o campo do arquivo ASCII   ESCAPE para encerrar
/FIELDHELP HELP
ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ

                         Help de Selecao de campos

ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ

Nesta secao voce deve selecionar em que campo do arquivo DataFlex o campo
do arquivo ASCII devera entrar.

"CAMPO" se refere ao arquivo ASCII, comecando no campo (Numero 1).
Selecione o numero do campo no arquivo __________ que deve receber
o campo do arquivo ASCII.

Se o campo que voce deseja nao esta sendo mostrado, pressionando a tecla
REGISTRO POSTERIOR, mais campos poderao ser vistos. Pressionando REGISTRO
ANTERIOR, volta-se para a primeira tela de selecao de campos.

Pressione qualquer tecla para retornar a tela de selecao de campos
/GOCOMP
ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ Utilitario READ ฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤ



                               Seu programa



                              esta completo !


              Voce pode compila-lo agora ou edita-lo primeiro.


                              Compila ? (S/N) _
/*
clearscreen

// =========================================================================
//          THIS MODULE MAY BE DISTRIBUTED WITH RUNTIME LICENSES
// =========================================================================

 // declarations, names, initializations
        PAGE SET GFILE    AT 0 0 COLORS 1 1
        PAGE SET FILEHELP AT 4 2 COLORS 1 1
               STRING TAGFILE 40 TAGNAME 40 ELEMENT 20 CMPILE 1 FLEXNAME 40 REM 2
               INTEGER FIELD#
               NUMBER LINEC
               INDICATE FIRST TRUE
               CHARACTER 47 TO REM
               APPEND REM REM
               MOVE 1 TO LINEC
               NAME NAMES.92 LINE
               NAME NAMES.93 ELEMENT#
               DISPLAY 'Digite o numero pedido antes de continuar.' TO GFILE.1

 // get file names
GETNAME:
               MOVE 0 TO FILENUMBER
NAMELP:        BLANKFORM GFILE.2 THRU GFILE.38
               PAGE GFILE

               FOR WINDOWINDEX FROM 0 TO 33
NEXT_ONE:
                       FILELIST NEXT
[FOUND]                BEGIN
                         FILELIST PATHNAME TO TAGFILE FLEXNAME
                         IF TAGFILE EQ '' GOTO NEXT_ONE
                         MOVE FILENUMBER TO GFILE.2&
                         MOVE FLEXNAME TO GFILE.3&
                         MOVE TAGFILE TO GFILE.4&
                         MOVE (WINDOWINDEX + 2) TO WINDOWINDEX
                       END
[FOUND]        LOOP
[NOT FOUND]    MOVE '<<< Fim dos Arquivos >>>' TO GFILE.3&

ACCNAME:
               BLANKFORM GFILE.38
               ACCEPT GFILE.38
[KEY.NEXT][FOUND] GOTO NAMELP
[KEY.NEXT]     GOTO ACCNAME
[KEY.PREVIOUS] GOTO GETNAME
               IF GFILE.38 EQ '' GOTO ACCNAME
               FILELIST GFILE.38
               FILELIST PATHNAME TO TAGFILE PARAM.1
               MOVE PARAM.1 TO FIELDHELP.1
               IF TAGFILE EQ '' BEGIN
                       MOVE GFILE.1 TO GFILE.1  // light up message
                       GOTO ACCNAME
               END

  // open tags
               INTEGER FLDNUM
               APPEND TAGFILE ".TAG"
OPENTAG:
               INDICATE ENDTAG FALSE
               DIRECT_INPUT TAGFILE
               MOVE 0 TO FLDNUM
[SEQEOF]       BEGIN
                       ERROR 101 "ARQ INEXISTENTE"
                       GOTO ACCNAME
               END
[FIRST]        BEGIN
                       ACCEPT PARAM.2 {CAPSLOCK,REQUIRED}
                       ACCEPT PARAM.3 {CAPSLOCK,REQUIRED}
                       ACCEPT FMAT.1 {CAPSLOCK,CHECK='L:V'}
                       ACCEPT FMAT.2 {CAPSLOCK,CHECK='S:N'}
                       INDICATE COMMA AS FMAT.1 EQ 'V'
                       DIRECT_OUTPUT PARAM.3
                       WRITELN '/*'
                       WRITELN 'CLEARSCREEN'
                       WRITELN
                       WRITELN 'STRING TEMSTR'
                       WRITELN 'NUMBER RECS '
                       WRITELN
                       WRITELN 'DIRECT_INPUT "' PARAM.2 '"'
                       WRITELN '[SEQEOF] ERROR 75 "' PARAM.2 '"'
                       WRITELN '[SEQEOF] ABORT'
                       WRITELN
                       WRITELN 'OPEN ' PARAM.1
                       WRITELN
                       WRITELN 'REPEAT'
                       IF FMAT.2 EQ 'S' GOTO ONE_TO_ONE //skip selections
                       ACCEPT FMAT2.1                    {RANGE=1,255}
                END



// read tags
                BLANKFORM NAMES
                PAGE NAMES
                MOVE PARAM.1 TO NAMES.1
                INDICATE FIRST FALSE
DISTAG:
                BLANKFORM NAMES.2 THRU NAMES.91
                FOR WINDOWINDEX FROM 0 TO 89
XTAG:                  READLN TAGNAME
[SEQEOF]               INDICATE ENDTAG TRUE
[NOT SEQEOF]           BEGIN
                            IF TAGNAME LT 'A' GOTO XTAG // bypass "@" fields
                            INCREMENT FLDNUM
                            MOVE FLDNUM TO NAMES.2&
                            MOVE TAGNAME TO NAMES.3&
                            INCREMENT WINDOWINDEX
                       END
[NOT SEQEOF]    LOOP

 // get line
                REPEAT
                   MOVE LINEC TO LINE
                   REPEAT
ACCELEM:              CLEARFORM ELEMENT#
                      ACCEPT ELEMENT#   {RANGE=0,255}
[KEY.NEXT][ENDTAG]    GOTO ACCELEM
[KEY.NEXT]            GOTO DISTAG
[KEY.PREVIOUS]        GOTO OPENTAG
                      INDICATE BLANK AS ELEMENT# EQ 0
[BLANK][NOT COMMA]    WRITELN '    READLN TEMSTR'
[BLANK][COMMA]        WRITELN '    READ TEMSTR'
[BLANK]               GOTO ENDLOOP2
                      MOVE 0 TO WINDOWINDEX
                      FOR WINDOWINDEX FROM 0 TO 89
                         INDICATE LASTIF FALSE
                         IF NAMES.2& EQ ELEMENT# BEGIN
                            CLEARFORM NAMES.2&
                            MOVE NAMES.3& TO ELEMENT
[COMMA]                     WRITELN '    READ ' PARAM.1 '.' ELEMENT
[NOT COMMA]                 WRITELN '    READLN ' PARAM.1 '.' ELEMENT
                            INCREMENT WINDOWINDEX
                            INDICATE LASTIF TRUE
                            GOTO ENDLOOP
                         END
                         INCREMENT WINDOWINDEX
                      LOOP
                   LOOP
ENDLOOP:
[NOT LASTIF]       CLEARFORM ELEMENT#
ENDLOOP2:          MOVE (LINEC+1) TO LINEC
                UNTIL LINEC GT FMAT2.1
                GOTO FINISH

ONE_TO_ONE:     //direct transfer to identically-defined file
                INDICATE FIRST FALSE
                REPEAT
                        READLN TAGNAME
[COMMA][NOT SEQEOF]     WRITELN '    READ ' PARAM.1 '.' TAGNAME
[NOT COMMA][NOT SEQEOF] WRITELN '    READLN ' PARAM.1 '.' TAGNAME
                UNTIL [SEQEOF]

KEYPROC KEY.ESCAPE
FINISH:         CLEARSCREEN
[FIRST]         ABORT
[COMMA]         WRITELN '    READLN'
                WRITELN
                WRITELN '    [NOT SEQEOF] BEGIN'
                WRITELN '       SAVERECORD ' PARAM.1
                WRITELN '       CLEAR ' PARAM.1
                WRITELN '       SHOW "*"'
                WRITELN '       MOVE (RECS + 1) TO RECS'
                WRITELN '    END'
                WRITELN
                WRITELN '    KEYCHECK BEGIN ' REM ' Se uma tecla for pressionada'
                WRITELN '       SHOWLN ' REM ' verifica se o operador quer desistir'
                WRITELN '       SHOWLN "UMA TECLA FOI PRESSIONADA COM " RECS " REGISTROS GRAVADOS"'
                WRITELN '       SHOW "PRESSIONE QUALQUER TECLA PARA CONTINUAR OU ESCAPE PARA CANCELAR"'
                WRITELN '       INKEY TEMSTR'
                WRITELN '       [KEY.ESCAPE] ABORT'
                WRITELN '    END'
                WRITELN 'UNTIL [SEQEOF]'
                WRITELN
                WRITELN '// Mostra quantos registros foram lidos'
                WRITELN 'SHOWLN '
                WRITELN 'SHOWLN RECS " REGISTROS FORAM ADICIONADOS NO ARQUIVO ' PARAM.1 '"'
                WRITELN 'SHOW "PRESSIONE QUALQUER TECLA PARA CONTINUAR "'
                WRITELN 'INKEY TEMSTR'
                WRITELN 'ABORT'
[KEY.ESCAPE]    ABORT

 //  give operator option to compile generated code
                PAGE GOCOMP
                INTEGER TMP
                LENGTH PARAM.3 TO TMP
                GOTOXY 6 ((79-TMP) / 2)
                SHOW PARAM.3
                DISPLAY 'S' TO GOCOMP.1
                ACCEPT GOCOMP.1 {CAPSLOCK,CHECK='SN'}
                IF GOCOMP.1 MATCH 'S' RUNPROGRAM 'DFCOMP' PARAM.3
                ABORT

  //  define action of function keys

KEYPROC KEY.FIELD
[FIRST]         BACKFIELD
                RETURN

KEYPROC KEY.HELP
                HELP
                ENTAGAIN
                RETURN

