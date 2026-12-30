# Six-person demonstration guide
Allow roughly one minute per person. Run verify_pg.py and operations.py before presenting. Use actual output for the evidence portions.

1. **Nardos** — Open page 2. Trace Commodity → Series → Observation → Case. Explain why two quotes can share a market and date if the series or flag differs. Show how both observation keys determine every attribute and why a missing parent is rejected.
2. **Getnet** — Show the SHA-256 gate and the original 66,125 records. Explain why five rows with missing locations still qualify. Show the duplicate and invalid-price fixtures, then the zero-new-rows reimport and preserved review history.
3. **Beamlak** — Run compare. In Q3 the gaps are 1,496, 2,999 and 3,533. Their sum divided by three is 2,676. Show the February deletion test and why lagging a calendar with gaps prevents invalid comparisons.
4. **Guluma** — File the September case twice. Show its queue position. Resolve it and explain what the waiting transaction sees. Show the trigger and both rollback and audit evidence.
5. **Nati** — Use the analyst account to reopen status. Show a rejected filing and a reviewer denied an UPDATE on source prices. Explain why parameter binding and database privileges address different risks. Compare the unchanged original quote with the case decision.
6. **Miraj** — Display the plans and name the actual access and join methods. Explain why index use is cost dependent. Show original versus restored counts and history. Explain how WAL handles a crash after a durable commit.

Close with the limitation that only five Amhara markets qualify for the chosen series. A large gap identifies a question for a reviewer. It does not establish that the quoted price is wrong.
