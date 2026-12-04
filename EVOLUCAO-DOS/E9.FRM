/E9
ฑฑฑฑฑฑฑ          *TELA DE LANCAMENTOS DE CONTAS A RECEBER           ฑฑฑฑฑฑฑฑฑฑฑ
ฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑฑ
ฑฑฺฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฟฑฑ
ฑฑณ   REGISTRO  : (______.)      DATA DO LANCAMENTO : __/__/____            ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑณ   CLIENTE   : (______.) (____________________________________________)  ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑณ   FORMA PAGTO:(______.) (____________________________________________)  ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑฦอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออตฑฑ
ฑฑณ   VENCIMENTO : __/__/____        VALOR NO VENCIMENTO:  ___,___.__       ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑณ   VALOR DOS JUROS:  ___,___.__          VALOR TOTAL :  ___,___.__       ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑณ   VALOR DESCONTO :  ___,___.__       VALOR LIQUIDO  :  ___,___.__       ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑณ   DATA DE PAGAMENTO : __/__/____                                        ณฑฑ
ฑฑณ                                                                         ณฑฑ
ฑฑณ   REF.: _______________________________________________________________ ณฑฑ
ฑฑณ         Nome/banco/agencia/conta-corrente/                              ณฑฑ
ฑฑภฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤูฑฑ
/*
PAGE E9
OPEN E1
OPEN E10
OPEN E9
ENTER E9
AUTOPAGE E9
  ENTRY E9.RECNUM	E9.1    {AUTOFIND}
  ENTRY E9.DATA 	E9.2
  ENTRY E1.RECNUM	E9.3    {AUTOFIND} 
  ENTRY E1.NOME		E9.4    {AUTOFIND,SKIPFOUND} 
  ENTRY E10.RECNUM	E9.5   {AUTOFIND} 
  ENTRY E10.DESC	E9.6     {AUTOFIND,SKIPFOUND} 
  ENTRY E9.VENC 	E9.7
  ENTRY E9.VALORV 	E9.8
  ENTRY E9.VALORJ 	E9.9
  CALC (E9.8 + E9.9 ) TO E9.10
  ENTRY E9.VALORT 	E9.10
  ENTRY E9.VALORD 	E9.11
  CALC ( E9.10 - E9.11 ) TO E9.12
  ENTRY E9.VALORL 	E9.12
  ENTRY E9.DATAPG 	E9.13
  ENTRY E9.REF 		E9.14
  RETURN
ENTEREND
ABORT
