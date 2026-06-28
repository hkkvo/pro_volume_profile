# Pro Volume Profile Engine

A professional-grade, high-performance Python engine for calculating **Volume Profile** and **Market Profile (Time Price Opportunity / TPO)** from first principles.

## 🚀 Detailed Features

- **Extremely Fast O(log N) Performance**: Built on top of `sortedcontainers`, the engine maintains state in highly optimized sorted dictionaries. This allows for blazing fast inserts and reads, making it suitable for live, real-time tick processing.
- **Volume Profile & TPO**: Simultaneously calculates traditional Volume Profile and Time Price Opportunity (Market Profile) distributions.
- **Value Area & POC**: Accurately computes the Point of Control (POC), Value Area High (VAH), and Value Area Low (VAL) dynamically based on user-defined percentages (default 70%).
- **Multi-Source Support**: Can build profiles using either high-resolution **Tick Data** or lower-resolution **OHLCV Candles**.
- **Advanced Candle Distribution Models**: When feeding OHLCV candles, it supports 5 different mathematical models to distribute volume inside the candle:
  1. `Close`: 100% volume assigned to the close.
  2. `Uniform`: Volume distributed equally from high to low.
  3. `Weighted`: Higher weighting given to body/close vs wicks.
  4. `Body/Wick`: Specific distribution rules for candle anatomy.
  5. `Adaptive`: Uses a triangular distribution based on price action momentum.
- **Event-Driven Architecture**: Native Pub/Sub event system allows you to listen for `POC_CHANGED`, `VA_CHANGED`, and `PROFILE_COMPLETED` events in live systems.
- **Built-in Data Parsers**: Comes with robust parsers for loading standard CSV/JSON trading data files.

## 📦 Installation

```bash
pip install pro-volume-profile
```

## 📊 Supported Data Formats & Sample Data

The engine includes built-in parsers (`DataLoader`, `OHLCVParser`, `TickParser`) that can automatically read standard CSV files.

### 1. OHLCV Candle Data (Sample CSV)
Your historical candle data should look like this (`candles.csv`):
```csv
timestamp,open,high,low,close,volume
2023-10-01 09:30:00,150.00,151.00,149.50,150.25,5000
2023-10-01 09:35:00,150.25,150.80,150.10,150.50,3200
```

### 2. Tick Data (Sample CSV)
If you have high-resolution quote data (bid/ask), it should look like this (`ticks.csv`). **Note: This format is perfectly aligned with raw tick data downloaded from Dukascopy.**
```csv
timestamp,askPrice,bidPrice,askVolume,bidVolume
1738533600000,150.25,150.24,100,150
1738533600123,150.26,150.25,50,200
1738533601012,150.26,150.24,200,50
```

---

## 💻 How to Use

### 1. Configuration
First, initialize the configuration. You can customize the tick size (step), the value area percentage, and how candles distribute volume.

```python
from decimal import Decimal
from volume_profile.config import VolumeProfileConfig, DistributionModel
from volume_profile.orchestrator import VolumeProfileEngine

config = VolumeProfileConfig(
    tick_size=Decimal("0.01"),          # The price increment for your asset (e.g. $0.01 for stocks)
    value_area_pct=Decimal("0.70"),     # 70% of volume for Value Area
    distribution_model=DistributionModel.ADAPTIVE
)

engine = VolumeProfileEngine(config)
```

### 2. Loading Data via Built-in Parsers
You can use the built-in `DataLoader` to parse your CSV files directly into the engine's required objects.

```python
from volume_profile.data.loader import DataLoader

# Load OHLCV Candles
loader = DataLoader(config)
candles = loader.load_ohlcv("candles.csv")

for candle in candles:
    engine.on_candle(candle)

# OR Load Ticks
ticks = loader.load_ticks("ticks.csv")
for tick in ticks:
    engine.on_trade_tick(tick)
```

### 3. Fetching the Results
At any time, you can ask the engine for the current calculated profiles.

```python
# Get the full profile data
result = engine.get_current_profile()

print(f"Point of Control (POC): {result.volume_profile.poc}")
print(f"Value Area High (VAH): {result.volume_profile.vah}")
print(f"Value Area Low (VAL): {result.volume_profile.val}")

# Access the raw price bins for visualization
for price_level in result.volume_profile.prices:
    print(f"Price: {price_level.price}, Volume: {price_level.total_volume}")
```

### 4. Using Events (Advanced / Live Trading)
If you are building a live trading bot, you can listen for changes instead of polling.

```python
from volume_profile.events.event_system import EventType

def on_poc_shift(event):
    print(f"POC shifted to: {event.data['new_poc']}")

# Subscribe to the event
engine.event_system.subscribe(EventType.POC_CHANGED, on_poc_shift)
```
