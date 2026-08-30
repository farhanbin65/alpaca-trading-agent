from datetime import datetime
from core.account import get_account_info
from core.contracts import get_candidate_puts, select_contract
from core.risk_gate import passes_risk_gate
from core.execution import place_cash_secured_put
from config import TICKER


def run():
    account_info = get_account_info()
    print(f"[{datetime.now()}] Account: {account_info}")

    contracts = get_candidate_puts(TICKER)
    print(f"Found {len(contracts)} candidate put contracts for {TICKER}")

    contract = select_contract(contracts)
    if contract is None:
        print("No suitable contract found. Exiting.")
        return

    ok, reason = passes_risk_gate(contract, account_info)
    if not ok:
        print(f"REJECTED: {contract.symbol} — {reason}")
        return

    order = place_cash_secured_put(contract)
    print(f"EXECUTED: {contract.symbol} — order id {order.id}")


if __name__ == "__main__":
    run()