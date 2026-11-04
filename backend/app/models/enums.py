import enum


class InstrumentKind(str, enum.Enum):
    STOCK = "stock"
    ETF = "etf"


class BarInterval(str, enum.Enum):
    INTRADAY = "intraday"
    DAILY = "1day"


class BarSource(str, enum.Enum):
    PROVIDER = "provider"
    SNAPSHOT = "snapshot"
    EOD_QUOTE = "eod_quote"


class FetchStatus(str, enum.Enum):
    RUNNING = "running"
    OK = "ok"
    PARTIAL = "partial"
    FAILED = "failed"
