       IDENTIFICATION DIVISION.
       PROGRAM-ID. CURRFEE.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-EXCHANGE-AMOUNT  PIC 9(7) VALUE 0.
       01 WS-FEE              PIC 9(5) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-FEE.
           DISPLAY WS-FEE.
           STOP RUN.
       RATE-FEE.
           IF WS-EXCHANGE-AMOUNT > 500000
               MOVE 1000 TO WS-FEE
           ELSE
               IF WS-EXCHANGE-AMOUNT > 50000
                   MOVE 2500 TO WS-FEE
               ELSE
                   MOVE 500 TO WS-FEE
               END-IF
           END-IF.
