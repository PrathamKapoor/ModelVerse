"""Conservative local UTC-day metered admission. Provider balance is independent."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from .providers import ProviderError


def utc_day():
    return datetime.now(timezone.utc).date().isoformat()


def cap(value, default):
    try:
        amount = Decimal(value if value is not None else default)
    except (InvalidOperation, ValueError, TypeError):
        raise ProviderError("cost_policy", "The configured credit ceiling has an invalid value.") from None
    if not amount.is_finite() or amount < 0:
        raise ProviderError("cost_policy", "The configured credit ceiling has an invalid value.")
    return amount


class UsageLedger:
    def __init__(self, store, settings):
        self.store = store
        self.settings = settings
        with store.connection(write=True) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS modelverse_admissions (
                reservation TEXT PRIMARY KEY, utc_day TEXT NOT NULL,
                account TEXT NOT NULL, amount TEXT NOT NULL, state TEXT NOT NULL
            )""")
            db.execute("""CREATE INDEX IF NOT EXISTS modelverse_admissions_day
                          ON modelverse_admissions(utc_day, account)""")

    def reserve(self, reservation, account, amount, day=None):
        day = day or utc_day()
        ceiling = cap(self.settings.get("MODELVERSE_METERED_ACCOUNT_DAILY_CREDITS"), "0.25")
        world = cap(self.settings.get("MODELVERSE_METERED_GLOBAL_DAILY_CREDITS"), "0.40")
        with self.store.connection(write=True) as db:
            rows = db.execute(
                "SELECT account,amount FROM modelverse_admissions WHERE utc_day=?", (day,)).fetchall()
            spent = sum(Decimal(value) for _, value in rows)
            account_spend = sum(Decimal(value) for owner, value in rows if owner == account)
            if spent + amount > world or account_spend + amount > ceiling:
                raise ProviderError("daily_credit_cap", "The local daily account or global credit cap has been reached.")
            db.execute("INSERT INTO modelverse_admissions VALUES(?,?,?,?,?)",
                       (reservation, day, account, str(amount), "reserved"))

    def settle(self, reservation, actual):
        with self.store.connection(write=True) as db:
            if actual is None:
                db.execute("UPDATE modelverse_admissions SET state='uncertain' WHERE reservation=? AND state='reserved'",
                           (reservation,))
                return
            db.execute("UPDATE modelverse_admissions SET state='settled',amount=? "
                       "WHERE reservation=? AND state IN ('reserved','uncertain')", (str(actual), reservation))

    def summary(self):
        day = utc_day()
        report = {}
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT account,amount,state FROM modelverse_admissions WHERE utc_day=?", (day,)).fetchall()
        for account, amount, state in rows:
            counts = report.setdefault(account, {"settled": Decimal(0), "reserved": Decimal(0), "uncertain": Decimal(0)})
            counts[state] += Decimal(amount)
        return {"unit": "Adaption credits", "local_window_utc": day,
                "next_local_window_utc": (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat(),
                "provider_balance": None,
                "accounts": {account: {state: str(amount) for state, amount in counts.items()}
                             for account, counts in report.items()}}
