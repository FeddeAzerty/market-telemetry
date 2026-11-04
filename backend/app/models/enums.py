import enum


class InstrumentKind(enum.StrEnum):
    STOCK = "stock"
    ETF = "etf"


class BarInterval(enum.StrEnum):
    INTRADAY = "intraday"
    DAILY = "1day"


class BarSource(enum.StrEnum):
    PROVIDER = "provider"
    SNAPSHOT = "snapshot"
    EOD_QUOTE = "eod_quote"


class FetchStatus(enum.StrEnum):
    RUNNING = "running"
    OK = "ok"
    PARTIAL = "partial"
    FAILED = "failed"
