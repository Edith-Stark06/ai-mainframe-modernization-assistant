       IDENTIFICATION DIVISION.
       PROGRAM-ID. TOLLCALC.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-VEHICLE-CLASS  PIC 9 VALUE 1.
       01 WS-DISTANCE       PIC 9(4) VALUE 0.
       01 WS-TOLL           PIC 9(5) VALUE 0.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM RATE-TOLL.
           DISPLAY WS-TOLL.
           STOP RUN.
       RATE-TOLL.
           IF WS-VEHICLE-CLASS = 3
               COMPUTE WS-TOLL = WS-DISTANCE * 25
           ELSE
               IF WS-VEHICLE-CLASS = 2
                   COMPUTE WS-TOLL = WS-DISTANCE * 15
               ELSE
                   COMPUTE WS-TOLL = WS-DISTANCE * 5
               END-IF
           END-IF.
