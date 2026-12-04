/*
// Este programa mostra o nome de cada Flex-Key pressionada no teclado.
// E' um programa extremamente simples, dando a ideia, tambem, de como
// testar Flex-Keys que nao tenham KEYPROC.
SHOWLN "Pressione '!' para sair..."
STRING STR 1
OUTRO:
INKEY STR
TOPO:
[KEY.CALCULATE] SHOWLN " KEY.CALCULATE " 
[KEY.CLEAR]     SHOWLN " KEY.CLEAR " 
[KEY.DELETE]    SHOWLN " KEY.DELETE " 
[KEY.DOWN]      SHOWLN " KEY.DOWN " 
[KEY.ESCAPE]    SHOWLN " KEY.ESCAPE " 
[KEY.FIELD]     SHOWLN " KEY.FIELD " 
[KEY.FIND]      SHOWLN " KEY.FIND " 
[KEY.HELP]      SHOWLN " KEY.HELP " 
[KEY.LEFT]      SHOWLN " KEY.LEFT " 
[KEY.NEXT]      SHOWLN " KEY.NEXT " 
[KEY.PREVIOUS]  SHOWLN " KEY.PREVIOUS " 
[KEY.PRINT]     SHOWLN " KEY.PRINT " 
[KEY.RETURN]    SHOWLN " KEY.RETURN " 
[KEY.RIGHT]     SHOWLN " KEY.RIGHT " 
[KEY.SAVE]      SHOWLN " KEY.SAVE " 
[KEY.SFIND]     SHOWLN " KEY.SFIND " 
[KEY.UP]        SHOWLN " KEY.UP " 
[KEY.USER]      SHOWLN " KEY.USER " 
[KEY.USER2]     SHOWLN " KEY.USER2 " 
IF STR EQ "!" SYSTEM
GOTO OUTRO
