       IDENTIFICATION DIVISION.
       PROGRAM-ID. MEMBDISC.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-MEMBER-YEARS  PIC 9(2) VALUE 0.
       01 WS-DISCOUNT-PCT  PIC 9(3) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-RENEWAL.
           DISPLAY WS-DISCOUNT-PCT.
           STOP RUN.
       RATE-RENEWAL.
           IF WS-MEMBER-YEARS >= 10
               MOVE 25 TO WS-DISCOUNT-PCT
           ELSE
               IF WS-MEMBER-YEARS >= 5
                   MOVE 15 TO WS-DISCOUNT-PCT
               ELSE
                   IF WS-MEMBER-YEARS >= 1
                       MOVE 5 TO WS-DISCOUNT-PCT
                   ELSE
                       MOVE 0 TO WS-DISCOUNT-PCT
                   END-IF
               END-IF
           END-IF.
