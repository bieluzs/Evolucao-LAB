/X1   (JFW, 2/11/85)
ษอออออออออออหออออออออออออออออออออออออออออออออออออออออออออออออหออออออออออออออออป
บ INTERCOMP บ Interamericana de Computacao Ltda              บ      FDTAG     บ
ฬอออออออออออสออออออออออออออออออออออออออออออออออออออออออออออออสออออออออออออออออน
บ Conversor de .FD para .TAG                                                  บ
บ                                                                             บ
บ                                                                             บ
บ                                                                             บ
บ   ษอออออออออออออออออออออออออป                                               บ
บ   บNome Base do Arquivo .FD:วฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฤฟ             บ
บ   ศอออออออออออออออออออออออออผ                              ฺฤฤลฤฤฤฤฤฤฤฤฤฤฤฟ บ
บ                                                          ฺฤมฤฤมฤฤฤฤฤฤฤฤฤฟ ณ บ
บ                                                          ณ ____________ รฤู บ
บ                                                          ภฤฤฤฤฤฤฤฤฤฤฤฤฤฤู   บ
บ                                                                             บ
บ   ษอออออออออออออออออออออออออออออออออออออออออออออออออป                       บ
บ   บVerifique se o Nome do Arquivo .TAG esta correto:วฤฤฤฤฤฤฤฤฤฟ             บ
บ   ศอออออออออออออออออออออออออออออออออออออออออออออออออผ      ฺฤฤลฤฤฤฤฤฤฤฤฤฤฤฟ บ
บ                                                          ฺฤมฤฤมฤฤฤฤฤฤฤฤฤฟ ณ บ
บ                                                          ณ ____________ รฤู บ
บ                                                          ภฤฤฤฤฤฤฤฤฤฤฤฤฤฤู   บ
บ                                                                             บ
บ                       Esta' correto ? <S/N>: _                              บ
บ                                                        ____________________ บ
ศอออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออออผ
/*
// Variables
STRING          IN1 TMP FINAL           // input, temp, output respectively.
INTEGER         LONG                        // How many characters to waist.
NUMBER          PLACE

XTOP:   BLANKFORM X1.4

        // Accept root name of file.
        ACCEPT X1.1
                TRIM X1.1 TO TMP
                APPEND TMP ".TAG"
                MOVE TMP TO X1.2

        // Verify that the tag file is correct.
        ACCEPT X1.2
                MOVE "S" TO X1.3

        // Offer chance to re-edit.
        ACCEPT X1.3 {CAPSLOCK,CHECK="SN"}
                IF X1.3 EQ "N" GOTO XTOP
                TRIM X1.1 TO IN1
                APPEND IN1 ".FD"

        // Make sure that fd file exists.
        DIRECT_INPUT IN1
        [SEQEOF] error 100 "ARQ.INEXIST."
        [SEQEOF] ABORT

        // Open output tag file.
        DIRECT_OUTPUT X1.2

        // Waist first and second line (recnum is not a field).
        READLN IN1
        READLN IN1
        [SEQEOF] GOTO XEND

        REPEAT
                MOVE "" TO IN1
                READLN IN1
                [SEQEOF] GOTO XEND

                // Only deal with text after the period.
                 POS "." IN IN1 TO PLACE
                MID IN1 TO FINAL 50 (PLACE + 1)

                // Waist characters after the space.
                POS " " IN FINAL TO PLACE
                MID FINAL TO FINAL (PLACE - 1) 1

                // Whats left is the field.
                WRITELN FINAL 
                MOVE FINAL TO X1.4
        UNTIL [FALSE]

        // Do another fd file.
XEND:   GOTO XTOP   

KEYPROC KEY.ESCAPE
        ABORT

KEYPROC KEY.HELP
        ENTAGAIN
        RETURN

KEYPROC KEY.UP
KEYPROC KEY.FIELD
BACKFIELD
RETURN

