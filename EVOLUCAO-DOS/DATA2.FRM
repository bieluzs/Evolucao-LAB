/TELA RESIDENT
        S E N H A ..... T R E V I S A N  "voce possui 3 tentativas"
        ----------------------------------------------------------



Entre com a Senha :











/*
#INCLUDE READKBD.MAC
#INCLUDE DIFHORA.MAC

STRING  SENHA 4
INTEGER CONTADOR

CALC 0 TO CONTADOR

PAGE TELA

SCREENMODE 2 ON
GOSUB ALTA_INTENSIDADE

REPEAT
        GOTOXY 05 21


        READ_KBD SENHA 4 AFTER 05 SECONDS GOSUB TEMPO ECHO

        IF_ SENHA NE "BLUE" BEGIN
            INCREMENT CONTADOR
            GOTOXY  05 30
            SHOW    "Senha digitada : " SENHA
            GOTOXY  10 21
            GOSUB BAIXA_INTENSIDADE
            SHOW    CONTADOR " Tentativa ja foi usada"
            GOTOXY  15 21
            PAUSE   "Tecle <RETURN> p/ continuar, TECLE <ESC> p/ ABORTAR"
            CLEARXY 05 21
            GOTOXY  05 21
            SHOW   "                           "
            GOSUB ALTA_INTENSIDADE
        END
        IF_ CONTADOR GE 3 BEGIN
            GOTOXY 10 21
            SHOW "Aguarde, !!!!!  -  Retornando ao MENU PRINCIPAL"
            MOVE 1 TO NEXT_MENU
            ABORT
        END
        IF_ SENHA EQ "BLUE" BEGIN
            GOTOXY 10 21
            SHOW   "Aguarde !!!!!!"
            MOVE 7 TO NEXT_MENU
            ABORT
        END
LOOP

TEMPO:
    GOTOXY 15 21
    PAUSE  "Voce demorou demais para digitar a senha, Tecle <ENTER>"
    CLEARXY 15 21
 RETURN

KEYPROC KEY.ESCAPE
        MOVE 1 TO NEXT_MENU
        ABORT
    RETURN

BAIXA_INTENSIDADE:

         SCREENMODE 2
         RETURN

ALTA_INTENSIDADE:

         SCREENMODE 112
         RETURN
