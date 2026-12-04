/TELA
INTERCOMP Interamericana de Computacao Ltda			       ENTERDEF
컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴컴�


		   ESTE UTILITARIO GERA UMA CONFIGURACAO
	       COM MACRO 'ENTER' A PARTIR DE UM ARQUIVO '.DEF'



	     Entre o nome do arquivo .DEF : ______________

Entre o nome da configuracao a ser criada : ______________

					    ________________________
/*
INDICATOR ADATE ANUM
INTEGER ITEMP FLDLEN CUR_PAGE CUR_LINE DEC_PTS
STRING TMPSTR FIELD 15 TYPE 1 FLEX_NAME 10 COMMENT 4 regnome 40 COMPILA 1
number regserie
registration regnome regserie
trim regnome to regnome
MOVE " " TO COMMENT
CHARACTER 47 TO TYPE
APPEND COMMENT TYPE TYPE " "

cmdline tela.1
   trim tela.1 to tmpstr
cmdline tela.2
indicate batch as tela.2 ne ""
if tmpstr ne "" move tmpstr to tela.1
cmdline compila

again:
     BLANKFORM TELA.3
outravez:
[~ batch] clearform tela.1 thru tela.2
[~ batch] ACCEPT TELA.1 {required}
	  uppercase tela.1 to tela.1
	  trim tela.1 to tela.1
	  indicate tem as '.' in tela.1
[~ tem]   APPEND tela.1 '.DEF'
	  DIRECT_INPUT tela.1
[SEQEOF] [batch] begin
		    show tela.1 " nao encontrado !!!"
		    for pageend from 1 to 500
		       loop
		    abort
		 end
[seqeof]  begin
	     move tela.1 to tela.3
	     APPEND tela.3 " nao encontrado !!!"
	     goto outravez
	  end
blankFORM TELA.3
[~ batch] ACCEPT TELA.2 {capslock,required}

     CLEARSCREEN
     DIRECT_OUTPUT TELA.2

     FOR ITEMP FROM 1 TO 4
	  READLN
	  LOOP

     READLN TMPSTR
     MID TMPSTR TO TMPSTR 10 30
     TRIM TMPSTR TO FLEX_NAME

     FOR ITEMP FROM 1 TO 9
	  READLN
	  LOOP

     MOVE 2 TO CUR_PAGE
     MOVE 1 TO CUR_LINE
     WRITELN "/TELA  Programa:" tela.2 ",  Macro ENTER gerada pelo 'ENTERDEF' (c)INTERCOMP"
     SHOWLN  "/TELA  Programa:" tela.2 ",  Macro ENTER gerada pelo 'ENTERDEF' (c)INTERCOMP"
     writeln "Arquivo: " flex_name ", Usuario: " regnome ", No.Serie: " regserie
     showln  "Arquivo: " flex_name ", Usuario: " regnome ", No.Serie: " regserie
	increment cur_line
     WRITELN "REGISTRO No.   <_______.>"
     SHOWLN  "REGISTRO No.   <_______.>"

	  REPEAT
	       IF CUR_LINE GE 23 BEGIN
		    WRITELN "/TELA" CUR_PAGE
		    SHOWLN  "/TELA" CUR_PAGE
		    INCREMENT CUR_PAGE
		    MOVE 0 TO CUR_LINE
		    END
	       READLN TMPSTR
	       IF TMPSTR LE " " GOTO XNEXT
	       MID TMPSTR TO FLDLEN 3 19
	       MID TMPSTR TO FIELD 15 56
	       MID TMPSTR TO TYPE 1 24
	       INDICATE ADATE AS TYPE EQ "D"
	       INDICATE ANUM AS TYPE EQ "N"
	       MOVE 0 TO DEC_PTS
[ANUM]	       MOVE (FLDLEN * 2) TO FLDLEN
[ANUM]	       MID TMPSTR TO DEC_PTS 1 34
[ANUM]	       MOVE (FLDLEN - DEC_PTS) TO FLDLEN
[ANUM]	       IF DEC_PTS EQ 0 MOVE (FLDLEN-1) TO FLDLEN//se nao tiver decimais tirar um underline da string-GILSON
	       TRIM FIELD TO TMPSTR
	       REPEAT
		    REPLACE "_" IN TMPSTR WITH "-"
[FOUND] 	    LOOP
	       PAD TMPSTR TO TMPSTR 15
	       WRITE TMPSTR
	       WRITE "|"
	       SHOW TMPSTR "|"
[NOT ADATE]    FOR ITEMP FROM 1 TO FLDLEN
		    WRITE "_"
		    SHOW "_"
		    LOOP
[ADATE]        WRITE "__/__/__"
[ADATE]        SHOW "__/__/__"
[ANUM]	       WRITE "."
[ANUM]	       SHOW "."
[ANUM]	       FOR ITEMP FROM 1 TO DEC_PTS
		    WRITE "_"
		    SHOW "_"
		    LOOP
	       WRITELN "|"
	       SHOWLN  "|"
	       INCREMENT CUR_LINE
	       LOOP

XNEXT:
	  MOVE 2 TO CUR_PAGE
	  MOVE 1 TO CUR_LINE
	  DIRECT_INPUT tela.1
	  FOR ITEMP FROM 1 TO 14
	       READLN
	       LOOP

	  WRITELN "/*                                     " COMMENT "indica final da imagens (telas)"
	  SHOWLN  "/*                                     " COMMENT "indica final da imagens (telas)"
	  WRITELN "OPEN  " FLEX_NAME "                        " COMMENT "abre arquivo"
	  SHOWLN  "OPEN  " FLEX_NAME "                        " COMMENT "abre arquivo"
	  WRITELN
	  SHOWLN
	  WRITELN "ENTER " FLEX_NAME "                        "  COMMENT " macro ENTER"
	  SHOWLN  "ENTER " FLEX_NAME "                        "  COMMENT " macro ENTER"
	  WRITELN
	  SHOWLN
	  WRITELN "      AUTOPAGE TELA " "                  " COMMENT "enderecamento automatico da janelas"
	  SHOWLN  "      AUTOPAGE TELA " "                  " COMMENT "enderecamento automatico da janelas"
	  WRITELN "      ENTRY " FLEX_NAME ".RECNUM {AUTOFIND}" COMMENT "se existe, mostra"
	  SHOWLN  "      ENTRY " FLEX_NAME ".RECNUM {AUTOFIND}" COMMENT "se existe, mostra"
	increment cur_line

	  REPEAT
	       IF CUR_LINE GE 23 BEGIN
	  WRITELN
	  SHOWLN
		    WRITELN "      AUTOPAGE TELA" CUR_PAGE "                 " COMMENT "enderecamento automatico da janelas"
		    SHOWLN  "      AUTOPAGE TELA" CUR_PAGE "                 " COMMENT "enderecamento automatico da janelas"
		    INCREMENT CUR_PAGE
		    MOVE 0 TO CUR_LINE
		    END
	       READLN TMPSTR
	       IF TMPSTR LE " " GOTO ENTRY.DONE
	       MID TMPSTR TO FIELD 15 56
	       WRITELN "      ENTRY " FLEX_NAME "." FIELD
	       SHOWLN  "      ENTRY " FLEX_NAME "." FIELD
	       INCREMENT CUR_LINE
	       LOOP
ENTRY.DONE:

	  WRITELN "      RETURN" "                         " COMMENT "final da seccao ENTRY"//VEIO FALTANDO-GILSON
	  SHOWLN  "      RETURN" "                         " COMMENT "final da seccao ENTRY"//VEIO FALTANDO-GILSON
	  WRITELN "ENTEREND" "                             " COMMENT "finaliza macro ENTER"
	  SHOWLN  "ENTEREND" "                             " COMMENT "finaliza macro ENTER"
	  WRITELN "ABORT" "                                " COMMENT "abandona esta configuracao"
	  SHOWLN  "ABORT" "                                " COMMENT "abandona esta configuracao"
[batch] if compila in "Cc" runprogram "dfcomp" tela.2
[batch] abort
close_input
close_output
goto again


KEYPROC KEY.ESCAPE
	  ABORT

KEYPROC KEY.FIELD
KEYPROC KEY.UP
	  BACKFIELD
	  RETURN

KEYPROC KEY.HELP
ENTAGAIN
RETURN
