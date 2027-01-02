       IDENTIFICATION DIVISION.
       PROGRAM-ID. ENERGYTF.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-UNITS-USED   PIC 9(5) VALUE 0.
       01 WS-CHARGE       PIC 9(6) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-ENERGY.
           DISPLAY WS-CHARGE.
           STOP RUN.
       RATE-ENERGY.
           IF WS-UNITS-USED > 500
               COMPUTE WS-CHARGE = WS-UNITS-USED * 12
           ELSE
               IF WS-UNITS-USED > 100
                   COMPUTE WS-CHARGE = WS-UNITS-USED * 8
               ELSE
                   COMPUTE WS-CHARGE = WS-UNITS-USED * 5
               END-IF
           END-IF.
