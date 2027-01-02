       IDENTIFICATION DIVISION.
       PROGRAM-ID. CLAIMPAY.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-SEVERITY-CODE  PIC 9 VALUE 0.
       01 WS-PAYOUT-AMOUNT  PIC 9(6) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-PAYOUT.
           DISPLAY WS-PAYOUT-AMOUNT.
           STOP RUN.
       RATE-PAYOUT.
           IF WS-SEVERITY-CODE = 3
               MOVE 10000 TO WS-PAYOUT-AMOUNT
           ELSE
               IF WS-SEVERITY-CODE = 2
                   MOVE 3000 TO WS-PAYOUT-AMOUNT
               ELSE
                   IF WS-SEVERITY-CODE = 1
                       MOVE 500 TO WS-PAYOUT-AMOUNT
                   ELSE
                       MOVE 0 TO WS-PAYOUT-AMOUNT
                   END-IF
               END-IF
           END-IF.
