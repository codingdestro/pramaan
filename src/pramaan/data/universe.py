"""Named NSE universe for the console and quick picks."""

from dataclasses import dataclass
from typing import Literal

from pramaan.domain.models import Symbol


@dataclass(frozen=True)
class Stock:
    symbol: Symbol
    name: str
    mode: Literal["snapshot", "live"] = "live"
    quick: bool = False


UNIVERSE: tuple[Stock, ...] = (
    Stock("RELIANCE.NS", "Reliance", quick=True),
    Stock("SBIN.NS", "SBI", quick=True),
    Stock("HDFCBANK.NS", "HDFC Bank", quick=True),
    Stock("ICICIBANK.NS", "ICICI Bank", quick=True),
    Stock("TCS.NS", "TCS", quick=True),
    Stock("INFY.NS", "Infosys", quick=True),
    Stock("ITC.NS", "ITC", quick=True),
    Stock("LT.NS", "L&T", quick=True),
    Stock("BHARTIARTL.NS", "Airtel"),
    Stock("AXISBANK.NS", "Axis Bank"),
    Stock("KOTAKBANK.NS", "Kotak Bank"),
    Stock("HINDUNILVR.NS", "HUL"),
    Stock("SUNPHARMA.NS", "Sun Pharma"),
    Stock("TITAN.NS", "Titan"),
    Stock("ASIANPAINT.NS", "Asian Paints"),
    Stock("MARUTI.NS", "Maruti"),
    Stock("BAJFINANCE.NS", "Bajaj Finance"),
    Stock("ADANIPORTS.NS", "Adani Ports"),
    Stock("NTPC.NS", "NTPC"),
    Stock("POWERGRID.NS", "Power Grid"),
    Stock("ONGC.NS", "ONGC"),
    Stock("COALINDIA.NS", "Coal India"),
    Stock("WIPRO.NS", "Wipro"),
    Stock("HCLTECH.NS", "HCL Tech"),
    Stock("TECHM.NS", "Tech Mahindra"),
    Stock("DRREDDY.NS", "Dr Reddy's"),
    Stock("CIPLA.NS", "Cipla"),
    Stock("JSWSTEEL.NS", "JSW Steel"),
    Stock("TATASTEEL.NS", "Tata Steel"),
    Stock("GRASIM.NS", "Grasim"),
    Stock("ULTRACEMCO.NS", "UltraTech"),
    Stock("NESTLEIND.NS", "Nestle"),
    Stock("BRITANNIA.NS", "Britannia"),
    Stock("EICHERMOT.NS", "Eicher"),
    Stock("HEROMOTOCO.NS", "Hero"),
    Stock("BAJAJ-AUTO.NS", "Bajaj Auto"),
    Stock("INDUSINDBK.NS", "IndusInd"),
    Stock("DIVISLAB.NS", "Divi's"),
    Stock("APOLLOHOSP.NS", "Apollo Hospitals"),
    Stock("TATAMOTORS.NS", "Tata Motors"),
    Stock("DEMO.NS", "Demo", mode="snapshot", quick=True),
    Stock("SAMPLE.NS", "Sample", mode="snapshot"),
)

QUICK_PICKS: tuple[Stock, ...] = tuple(stock for stock in UNIVERSE if stock.quick)

__all__ = ["QUICK_PICKS", "UNIVERSE", "Stock"]
