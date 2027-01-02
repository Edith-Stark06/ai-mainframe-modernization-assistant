       IDENTIFICATION DIVISION.
       PROGRAM-ID. PARKFEE.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-HOURS-PARKED  PIC 9(3) VALUE 0.
       01 WS-FEE           PIC 9(5) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-PARKING.
           DISPLAY WS-FEE.
           STOP RUN.
       RATE-PARKING.
           IF WS-HOURS-PARKED > 24
               MOVE 5000 TO WS-FEE
           ELSE
               IF WS-HOURS-PARKED > 8
                   MOVE 2000 TO WS-FEE
               ELSE
                   IF WS-HOURS-PARKED > 1
                       MOVE 500 TO WS-FEE
                   ELSE
                       MOVE 0 TO WS-FEE
                   END-IF
               END-IF
           END-IF.
