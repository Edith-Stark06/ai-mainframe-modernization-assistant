       IDENTIFICATION DIVISION.
       PROGRAM-ID. SHIPINSR.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-DECLARED-VALUE  PIC 9(7) VALUE 0.
       01 WS-PREMIUM         PIC 9(6) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-PREMIUM.
           DISPLAY WS-PREMIUM.
           STOP RUN.
       RATE-PREMIUM.
           IF WS-DECLARED-VALUE > 100000
               MOVE 5000 TO WS-PREMIUM
           ELSE
               IF WS-DECLARED-VALUE > 20000
                   MOVE 1200 TO WS-PREMIUM
               ELSE
                   IF WS-DECLARED-VALUE > 1000
                       MOVE 300 TO WS-PREMIUM
                   ELSE
                       MOVE 0 TO WS-PREMIUM
                   END-IF
               END-IF
           END-IF.
