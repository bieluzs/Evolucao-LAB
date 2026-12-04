/E8 
±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±
±±±±±±± LIVRO DE REGISTRO         ±±±±±±±±±±       REGISTRO No. (______.) ±±±±±
±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±
±±ÚÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄ¿±±
±±³ DATA DE ENTRADA: __/__/____                                             ³±±
±±³                                                                         ³±±
±±³ DENTISTA : ______. ____________________________________________________ ³±±
±±³                                                                         ³±±
±±³ PACIENTE : ______. _________________________________________________    ³±±
±±³                                                                         ³±±
±±³ SERVICOS : ______. _________________________________________________    ³±±
±±³                                                                         ³±±
±±³                    _________________________________________________    ³±±
±±³                                                                         ³±±
±±³ COR : ______. _________________  ANTAGONICO: ______. _________________  ³±±
±±³                                                                         ³±±
±±³ CERA: ______. _________________  METAL: ______. ______________________  ³±±
±±³                                                                         ³±±
±±³ DATA DA ENTREGA: __/__/____      VALOR: ___,___.__                      ³±±
±±³                                                                         ³±±
±±³ OBS: _________________________________________________________________  ³±±
±±³                                                                         ³±±
±±ÀÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÄÙ±±
±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±±
/*
PAGE E8 
OPEN E1
OPEN E2
OPEN E3
OPEN E4
OPEN E5
OPEN E6
OPEN E7
OPEN E8
ENTER E8
AUTOPAGE E8 
  ENTRY E8.RECNUM    E8.1   {AUTOFIND}
  ENTRY E8.DATAE     E8.2
  ENTRY E1.RECNUM    E8.3   {AUTOFIND}
  ENTRY E1.NOME      E8.4   {AUTOFIND,SKIPFOUND} 
  ENTRY E2.RECNUM    E8.5   {AUTOFIND} 
  ENTRY E2.PACIENTE  E8.6   {AUTOFIND,SKIPFOUND} 
  ENTRY E3.RECNUM    E8.7   {AUTOFIND} 
  ENTRY E3.DESC1     E8.8   {AUTOFIND,SKIPFOUND} 
  ENTRY E3.DESC2     E8.9   {AUTOFIND,SKIPFOUND}
  ENTRY E4.RECNUM    E8.10   {AUTOFIND} 
  ENTRY E4.COR       E8.11   {AUTOFIND,SKIPFOUND} 
  ENTRY E5.RECNUM    E8.12   {AUTOFIND} 
  ENTRY E5.ANTA      E8.13   {AUTOFIND,SKIPFOUND} 
  ENTRY E6.RECNUM    E8.14   {AUTOFIND} 
  ENTRY E6.CERA      E8.15   {AUTOFIND,SKIPFOUND} 
  ENTRY E7.RECNUM    E8.16   {AUTOFIND} 
  ENTRY E7.DESC      E8.17   {AUTOFIND,SKIPFOUND} 
  ENTRY E8.DATAS     E8.18
  ENTRY E8.VALOR     E8.19
  ENTRY E8.OBS       E8.20
  RETURN
ENTEREND
ABORT
