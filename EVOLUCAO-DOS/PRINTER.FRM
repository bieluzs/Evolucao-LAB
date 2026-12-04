/TELA
ษอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออป
บ                                                                             บ
บ                   _______________________________________                   บ
บ                        CONTROLE CARACTERES IMPRESSAO                        บ
บ                                                                             บ
บ                                                                             บ
บ         OPCOES:                                                             บ
บ                   1- COMPRIMIDA               10- 10 CPP                    บ
บ                   2- NORMAL                   11- 12 CPP                    บ
บ                   3- DUPLA                    12- 15 CPP                    บ
บ                   4- ITALICO                  13- 17.1 CPP                  บ
บ                   5- NAO ITALICO              14- 20 CPP                    บ
บ                   6- SUBLINHADO               15- RESETA QUALQUER MODO      บ
บ                   7- NAO SUBLINHADO           16- MAXIMO 80 COLUNAS         บ
บ                   8- CARTA                                                  บ
บ                   9- NAO CARTA                                              บ
บ                                                                             บ
บ                   ENTRE COM SUA OPCAO: [_.]                                 บ
บ                                                                             บ
บ                                                                             บ
บ                     Para sair pressione a tecla ESCAPE                      บ
ศอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออผ
/FINAL
ษอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออป
บ                   _______________________________________                   บ
บ                                                                             บ
บ                        CONTROLE CARACTERES IMPRESSAO                        บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                    SUA IMPRESSORA ESTA AGORA CONFIGURADA                    บ
บ                    NAO ESQUECA DE VOLTAR A IMPRESSORA AO                    บ
บ                    SEU STATUS NORMAL  ASSIM QUE TERMINAR                    บ
บ                               SEU RELATORIO.                                บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ  <ENTER> Retorna ao MENU         <ESCAPE> Retorna ao Sistema Operacional _  บ
ศอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออผ
/*
#COMMAND CABEC inl#gdor 
     STRING saux 40 
     INTEGER iaux 
     REGISTRATION saux 
     MOVE saux TO !1 
     LENGTH saux TO iaux 
     MOVE ((40-iaux)/2) TO iaux 
     MOVE "" TO saux 
     PAD saux TO saux iaux 
     INSERT saux IN !1 AT 1 
#ENDCOMMAND 
CABEC tela.1 
MOVE tela.1 TO final.1 
DESPOOL 
STRING s s1 1 
OUTFILE 
KEYPROC KEY.ESCAPE GOSUB termina
MOVE 15 TO tela.2 

denovo:

ACCEPT tela.2 {range=1,16} 
ON tela.2 GOSUB compr normal dupla italico naoital subl naosubl carta naocarta cpp10 cpp12 cpp15 cpp17 cpp20 cancela col80 
CLEARFORM tela.2 
GOTO denovo 

compr:

CHARACTER 15 TO s 
WRITE s 
RETURN 

normal:

CHARACTER 18 TO s 
WRITE s 
RETURN 

dupla:

CHARACTER 14 TO s 
WRITE s  
RETURN 

italico:

CHARACTER 27 TO s 
APPEND s '4' 
WRITE s  
RETURN 

naoital:

CHARACTER 27 TO s 
APPEND s '5' 
WRITE s  
RETURN 

subl:

CHARACTER 27 TO s 
APPEND s '-' 1 
WRITE s  
RETURN 

naosubl:

CHARACTER 27 TO s 
APPEND s '-' 0 
WRITE s  
RETURN 

carta:

CHARACTER 27 TO s 
APPEND s 'G' 
WRITE s  
RETURN 

naocarta:

CHARACTER 27 TO s 
APPEND s 'H' 
WRITE s  
RETURN 

cpp10:

CHARACTER 27 TO s 
APPEND s '[' 1 
WRITE s 
RETURN 

cpp12:

CHARACTER 27 TO s 
APPEND s '[' 2 
WRITE s  
RETURN 

cpp15:

CHARACTER 27 TO s 
APPEND s '[' 3 
WRITE s  
RETURN 

cpp17:

CHARACTER 27 TO s 
APPEND s '[' 4 
WRITE s  
RETURN 

cpp20:

CHARACTER 27 TO s 
APPEND s '[' 5 
WRITE s 
RETURN 

cancela:

CHARACTER 27 TO s 
APPEND s '@' 
WRITE s 
RETURN 

col80:

CHARACTER 27 TO s 
APPEND s 'QP' 
WRITE s 
RETURN 

termina:

//KEYPROC KEY.ESCAPE GOSUB vaisystem
///KEYPROC KEY.RETURN GOSUB vaimenu
ACCEPT final.2
[KEY.ESCAPE] GOTO VAISYSTEM
[KEY.RETURN] GOTO VAIMENU
//
KEYPROC KEY.CLEAR
ENTAGAIN
RETURN

vaimenu:

ABORT
RETURN

vaisystem:

SYSTEM
RETURN
