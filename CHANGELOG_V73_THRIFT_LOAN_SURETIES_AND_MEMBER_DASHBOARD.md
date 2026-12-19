# Version 73 – Thrift loans, sureties and member dashboard

- Added an optional surety requirement when recording either a thrift-member or non-member loan.
- Thrift Committee Chairman and active Thrift Management Team users can choose no surety, one surety or two sureties.
- Sureties are selected from active registered association members; the borrower cannot guarantee their own loan.
- Added a dedicated loan-surety register linked to each loan.
- Member dashboard now shows the member's active thrift loans, approved repayments, outstanding principal/interest and surety names.
- Member dashboard also shows active loans for which the member has guaranteed a borrower, including non-member borrowers, repayments and outstanding balance.
- Loan and surety dashboard entries remain visible while the loan is active and disappear from the active summary when the loan is fully repaid.
- Railway startup creates the new surety table and adds the optional borrower-user field to the existing thrift-loan table using the project's existing safe schema workflow.
