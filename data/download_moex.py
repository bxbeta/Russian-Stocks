import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from http.client import RemoteDisconnected
from time import sleep
import ssl 

context = ssl.create_default_context()
context.check_hostname = False
context.verify_mode = ssl.CERT_NONE

BASE_URL = "https://iss.moex.com/iss/engines/stock/markets"

LIQUID_STOCKS = [
    "SBER", "VTBR", "MOEX", "BSPB", "LKOH",  # Сбербанк, ВТБ, Московская биржа, Банк «Санкт-Петербург», ЛУКОЙЛ
    "ROSN", "GAZP", "NVTK", "SNGS", "TATN",  # Роснефть, Газпром, НОВАТЭК, Сургутнефтегаз, Татнефть
    "GMKN", "CHMF", "NLMK", "MAGN", "PLZL",  # Норникель, Северсталь, НЛМК, ММК, Полюс
    "MTSS", "RTKM", "MGNT", "AFLT", "HYDR",  # МТС, Ростелеком, Магнит, Аэрофлот, РусГидро
]


ADDITIONAL_DIVIDEND_STOCKS = [
    "PHOR", "IRAO", "TRNFP", "HEAD", "BANEP",  # ФосАгро, Интер РАО, Транснефть, Хэдхантер, Башнефть
]

INDICES = [
    "IMOEX", "MOEXBMI",           # Рынок акций
    "MCFTR", "IRDIVTR",           # Полная доходность рынка и дивидендной группы
    "MOEXOG", "MOEXEU", "MOEXMM", # Нефть и газ, электроэнергетика, металлы
    "MOEXFN", "MOEXCN", "MOEXTN", # Финансы, потребительский сектор, транспорт
    "RGBITR",                    # ОФЗ с учётом купонов
]

TICKERS = LIQUID_STOCKS + ADDITIONAL_DIVIDEND_STOCKS + INDICES


def download_candles(ticker):
    market = "index" if ticker in INDICES else "shares/boards/TQBR"
    url = f"{BASE_URL}/{market}/securities/{ticker}/candles.json"
    rows = [] 
    
    while True: 
        params = urlencode({
            "from": "2019-01-01",
            "till": "2026-12-31", 
            "interval": 24, 
            "start": len(rows), 
            "iss.meta": "off"
        })
        
        for attempt in range(1, 4): 
            try: 
                with urlopen(f"{url}?{params}", timeout=30, context=context) as response:
                            candles = json.load(response)["candles"]
                break
            except (RemoteDisconnected, TimeoutError) as exc: 
                if attempt == 3: raise RuntimeError(f"{ticker}: не удалось скачать страницу start={len(rows)}") from exc
                sleep(attempt)
        
        if not candles["data"]:
            break
            
        for values in candles["data"]: 
            candle = dict(zip(candles['columns'], values)) 
            date = candle.pop("begin")[:10] # оставляю только дату без времени 
            rows.append({"ticker": ticker, "date": date, **candle}) 
            
    if not rows: 
        raise ValueError(f"MOEX не вернул данные для {ticker}")
        
    print(f"{ticker}: {len(rows)} строк", flush=True)
    return rows
 
        
            
    
if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = [row for batch in pool.map(download_candles, TICKERS)
                for row in batch]

    output = Path("data/raw/moex_daily.csv")
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Сохранено {len(rows)} строк в {output}")