       IDENTIFICATION DIVISION.
       PROGRAM-ID. SEATUPGR.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-LOYALTY-MILES   PIC 9(7) VALUE 0.
       01 WS-UPGRADE-STATUS  PIC X(8) VALUE SPACE.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM CHECK-UPGRADE.
           DISPLAY WS-UPGRADE-STATUS.
           STOP RUN.
       CHECK-UPGRADE.
           IF WS-LOYALTY-MILES >= 100000
               MOVE 'FIRSTCLS' TO WS-UPGRADE-STATUS
           ELSE
               IF WS-LOYALTY-MILES >= 50000
                   MOVE 'BUSINESS' TO WS-UPGRADE-STATUS
               ELSE
                   IF WS-LOYALTY-MILES >= 20000
                       MOVE 'PREMIUM' TO WS-UPGRADE-STATUS
                   ELSE
                       MOVE 'ECONOMY' TO WS-UPGRADE-STATUS
                   END-IF
               END-IF
           END-IF.
