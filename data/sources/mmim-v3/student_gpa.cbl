       IDENTIFICATION DIVISION.
       PROGRAM-ID. STUDGPA.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-GPA            PIC 9V99 VALUE 0.00.
       01 WS-HONOR-STATUS   PIC X(10) VALUE SPACE.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM CLASSIFY-HONORS.
           DISPLAY WS-HONOR-STATUS.
           STOP RUN.
       CLASSIFY-HONORS.
           IF WS-GPA >= 3.75
               MOVE 'HIGHHONOR' TO WS-HONOR-STATUS
           ELSE
               IF WS-GPA >= 3.25
                   MOVE 'HONORROLL' TO WS-HONOR-STATUS
               ELSE
                   IF WS-GPA >= 2.00
                       MOVE 'GOODSTAND' TO WS-HONOR-STATUS
                   ELSE
                       MOVE 'PROBATION' TO WS-HONOR-STATUS
                   END-IF
               END-IF
           END-IF.
