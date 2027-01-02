       IDENTIFICATION DIVISION.
       PROGRAM-ID. ATTNDBON.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-DAYS-ABSENT  PIC 9(3) VALUE 0.
       01 WS-BONUS-AMOUNT PIC 9(5) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-BONUS.
           DISPLAY WS-BONUS-AMOUNT.
           STOP RUN.
       RATE-BONUS.
           IF WS-DAYS-ABSENT = 0
               MOVE 2000 TO WS-BONUS-AMOUNT
           ELSE
               IF WS-DAYS-ABSENT <= 2
                   MOVE 500 TO WS-BONUS-AMOUNT
               ELSE
                   MOVE 0 TO WS-BONUS-AMOUNT
               END-IF
           END-IF.
