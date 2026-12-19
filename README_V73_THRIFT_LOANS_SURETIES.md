# Thrift loan surety update (V73)

In the Thrift Management dashboard, use **Require surety?** when recording a loan. Select one or two active registered members. The system checks that the selected surety count matches the requested number and that a member does not guarantee their own loan.

Members can see their own active thrift loans and active surety commitments on the Member Dashboard, including repayment entries and remaining principal/interest balance. A non-member borrower's active loan is visible to the member(s) who signed as surety. The loan remains in the active dashboard sections until fully repaid.

The existing Railway startup sequence runs `ensure_thrift_schema`, which creates the new surety table and adds the new nullable field to an existing thrift-loan table without deleting loan data. For a local database, run:

```bash
python manage.py ensure_thrift_schema
```
