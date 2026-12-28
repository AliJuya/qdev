from __future__ import annotations

from qbridge.contracts.accounts import AccountSnapshot


class AccountRegistry:
    def __init__(self) -> None:
        self._accounts: dict[str, AccountSnapshot] = {}

    def put(self, snapshot: AccountSnapshot) -> None:
        self._accounts[snapshot.account.account_id] = snapshot

    def get(self, account_id: str) -> AccountSnapshot | None:
        return self._accounts.get(account_id)
