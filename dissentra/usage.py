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
    STATES = frozenset({"reserved", "dispatched", "completed", "failed_known", "unknown", "uncertain", "settled"})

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
            # Additive RC4 columns for durable dispatch-specific reconciliation (F03).
            cols = {row[1] for row in db.execute("PRAGMA table_info(modelverse_admissions)").fetchall()}
            for col, ddl in (
                ("run_id", "TEXT"),
                ("attempt_key", "TEXT"),
                ("response_digest", "TEXT"),
                ("updated_at", "TEXT"),
            ):
                if col not in cols:
                    db.execute(f"ALTER TABLE modelverse_admissions ADD COLUMN {col} {ddl}")

    def reserve(self, reservation, account, amount, day=None, *, run_id=None, attempt_key=None):
        day = day or utc_day()
        ceiling = cap(self.settings.get("MODELVERSE_METERED_ACCOUNT_DAILY_CREDITS"), "0.25")
        world = cap(self.settings.get("MODELVERSE_METERED_GLOBAL_DAILY_CREDITS"), "0.40")
        stamp = datetime.now(timezone.utc).isoformat()
        with self.store.connection(write=True) as db:
            rows = db.execute(
                "SELECT account,amount FROM modelverse_admissions WHERE utc_day=? AND state != 'failed_known'",
                (day,),
            ).fetchall()
            spent = sum(Decimal(value) for _, value in rows)
            account_spend = sum(Decimal(value) for owner, value in rows if owner == account)
            if spent + amount > world or account_spend + amount > ceiling:
                raise ProviderError("daily_credit_cap", "The local daily account or global credit cap has been reached.")
            db.execute(
                "INSERT INTO modelverse_admissions(reservation, utc_day, account, amount, state, run_id, attempt_key, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (reservation, day, account, str(amount), "reserved", run_id, attempt_key, stamp),
            )

    def mark_dispatched(self, reservation):
        stamp = datetime.now(timezone.utc).isoformat()
        with self.store.connection(write=True) as db:
            db.execute(
                "UPDATE modelverse_admissions SET state='dispatched', updated_at=? WHERE reservation=? AND state='reserved'",
                (stamp, reservation),
            )

    def mark_failed_known(self, reservation):
        """Release only provably unbilled local rejections (never timeout/network/5xx!)."""
        stamp = datetime.now(timezone.utc).isoformat()
        with self.store.connection(write=True) as db:
            db.execute(
                "UPDATE modelverse_admissions SET state='failed_known', amount='0', updated_at=? "
                "WHERE reservation=? AND state='reserved'",
                (stamp, reservation),
            )

    def has_unknown_for_attempt(self, run_id: str, attempt_key: str) -> bool:
        with self.store.connection() as db:
            row = db.execute(
                "SELECT 1 FROM modelverse_admissions WHERE run_id=? AND attempt_key=? "
                "AND state IN ('dispatched', 'uncertain', 'unknown') LIMIT 1",
                (run_id, attempt_key),
            ).fetchone()
        return row is not None

    def settle(self, reservation, actual, *, response_digest=None):
        stamp = datetime.now(timezone.utc).isoformat()
        with self.store.connection(write=True) as db:
            if actual is None:
                db.execute(
                    "UPDATE modelverse_admissions SET state='uncertain', response_digest=COALESCE(?, response_digest), updated_at=? "
                    "WHERE reservation=? AND state IN ('reserved', 'dispatched')",
                    (response_digest, stamp, reservation),
                )
                return
            db.execute(
                "UPDATE modelverse_admissions SET state='settled', amount=?, response_digest=COALESCE(?, response_digest), updated_at=? "
                "WHERE reservation=? AND state IN ('reserved', 'dispatched', 'uncertain', 'unknown')",
                (str(actual), response_digest, stamp, reservation),
            )

    def summary(self):
        day = utc_day()
        report = {}
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT account,amount,state FROM modelverse_admissions WHERE utc_day=?", (day,)).fetchall()
        for account, amount, state in rows:
            counts = report.setdefault(account, {
                "settled": Decimal(0), "reserved": Decimal(0), "dispatched": Decimal(0),
                "uncertain": Decimal(0), "unknown": Decimal(0), "failed_known": Decimal(0),
            })
            counts[state if state in counts else "uncertain"] += Decimal(amount)
        return {"unit": "Adaption credits", "local_window_utc": day,
                "next_local_window_utc": (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat(),
                "provider_balance": None,
                "accounts": {account: {state: str(amount) for state, amount in counts.items()}
                             for account, counts in report.items()}}
