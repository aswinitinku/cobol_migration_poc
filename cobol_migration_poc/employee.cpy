* EMPLOYEE RECORD COPYBOOK
      * This copybook defines the structure of employee records
      * in a mainframe COBOL system
       01  EMPLOYEE-RECORD.
           05  EMP-ID                PIC 9(6).
           05  EMP-NAME              PIC X(30).
           05  EMP-SALARY            PIC S9(7)V99 COMP-3.
           05  HIRE-YEAR             PIC 9(4).
           05  HIRE-MONTH            PIC 9(2).
           05  HIRE-DAY              PIC 9(2).
           05  EMP-DEPT-CODE         PIC X(4).
           05  EMP-STATUS            PIC X(1).
           05  EMP-PHONE             PIC 9(10).
           05  EMP-BONUS             PIC S9(5)V99 COMP-3.
           05  EMP-UNION-INFO        PIC X(10).