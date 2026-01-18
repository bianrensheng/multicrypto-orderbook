# MultiCrypto 多交易所聚合订单簿 / MultiCrypto Orderbook

> 专业的多交易所聚合订单簿系统，参考美股多ECN市场展示模式，聚合多个主流加密货币交易所的订单簿数据 | Professional multi-exchange aggregated orderbook system, displaying orderbook data from multiple mainstream cryptocurrency exchanges in a multi-ECN market style

## 📖 项目介绍 / Project Description

**中文**: MultiCrypto 是一个专业的多交易所聚合订单簿系统，参考美股多ECN市场的展示模式（如 Sterling Trader Pro），将多个主流加密货币交易所的订单簿数据聚合显示。支持现货和永续合约，支持币对自动匹配，自动处理精度差异和合约面值转换。使用 ccxt 统一接口，降低维护成本，易于扩展新交易所。

**English**: MultiCrypto is a professional multi-exchange aggregated orderbook system that displays orderbook data from multiple mainstream cryptocurrency exchanges in a multi-ECN market style (similar to Sterling Trader Pro). It supports spot and perpetual contracts, automatic symbol matching, precision handling, and contract size conversion. Uses ccxt unified interface for easy maintenance and extensibility.

## ✨ 功能特性 / Features

- 🏢 **多交易所支持** - 支持 Binance、Bybit、Gate.io、OKX、Hyperliquid、Bitget、KuCoin 等主流交易所 | Support for Binance, Bybit, Gate.io, OKX, Hyperliquid, Bitget, KuCoin and more
- 📊 **多ECN展示模式** - 类似美股专业交易软件，每个交易所单独一行显示，便于观察跨市场流动性 | Multi-ECN display mode, each exchange on a separate row for easy cross-market liquidity observation
- 💹 **现货与合约** - 支持现货和永续合约订单簿，合约市场自动显示资金费率 | Support for both spot and perpetual contract orderbooks, with funding rate display for futures
- 🔍 **币对自动匹配** - 输入币种名称，自动查找所有提供该币对的交易所 | Automatic symbol matching by base currency
- 🎨 **多种颜色方案** - 支持同价位同颜色（美股风格）或不同交易所不同颜色 | Multiple color schemes: same price level same color or different exchanges different colors
- ⚙️ **精度自动处理** - 自动处理不同交易所的精度差异和合约面值（张转币） | Automatic precision handling and contract size conversion
- 🔄 **实时刷新** - 5秒自动刷新订单簿数据 | Auto-refresh orderbook data every 5 seconds
- 📱 **响应式设计** - 支持桌面端和移动端访问 | Responsive design for desktop and mobile

## 🚀 在线演示 / Live Demo

由于需要后端服务器支持，请参考下方安装说明本地运行 | Since a backend server is required, please refer to the installation instructions below to run locally.

## 📖 使用说明 / Usage

### 环境要求 / Requirements

```bash
pip install flask flask-cors ccxt
```

或使用 requirements.txt | Or use requirements.txt:

```bash
pip install -r requirements.txt
```

### 首次使用：采集市场数据 / First Time: Collect Market Data

**重要**: 首次使用前，建议运行数据采集脚本将所有交易所的币对列表、精度、面值等信息保存到本地。这样可以大幅提升搜索速度，避免每次都实时加载。

**Important**: Before first use, it's recommended to run the data collection script to save all exchange symbol lists, precision, and contract size information locally. This greatly improves search speed and avoids real-time loading each time.

```bash
# 如果没有采集脚本，可以跳过此步骤，系统会实时获取数据
# If you don't have a collection script, you can skip this step, the system will fetch data in real-time
```

### 启动服务器 / Start Server

```bash
python3 multicrypto_server.py
```

服务器将在 `http://localhost:8001` 启动 | Server will start at `http://localhost:8001`

### 访问前端 / Access Frontend

浏览器打开：`http://localhost:8001/` | Open in browser: `http://localhost:8001/`

### 操作步骤 / Steps

1. **搜索币对** - 在"币对搜索"输入框中输入币种名称（如：BTC），点击"搜索币对"按钮 | Enter base currency name (e.g., BTC) and click "Search Symbol"
2. **选择交易所** - 勾选要显示的交易所（可多选）| Select exchanges to display (multiple selection)
3. **选择市场类型** - 选择"现货"或"合约" | Choose "Spot" or "Contract"
4. **加载订单簿** - 点击"加载订单簿"按钮，系统会聚合所选交易所的订单簿数据并显示 | Click "Load Orderbook" to aggregate and display orderbook data
5. **查看订单簿** - 订单簿以多ECN模式展示，每个交易所单独一行 | View orderbook in multi-ECN mode, each exchange on a separate row

## 🎨 视觉说明 / Visual Guide

**订单簿展示模式** | **Orderbook Display Mode**:
- **买盘（Bids）**：按价格从高到低排序，每个交易所单独一行 | **Bids**: Sorted by price high to low, each exchange on a separate row
- **卖盘（Asks）**：按价格从低到高排序，每个交易所单独一行 | **Asks**: Sorted by price low to high, each exchange on a separate row
- **交易所标识**：每行第一列显示交易所名称 | **Exchange Label**: First column shows exchange name
- **深度条**：通过颜色条显示相对流动性 | **Depth Bar**: Shows relative liquidity through color bars
- **价格颜色**：可选择同价位同颜色（美股风格）或不同交易所不同颜色 | **Price Colors**: Choose same price same color (US stock style) or different exchanges different colors

**合约资金费率** | **Futures Funding Rate**:
- 合约模式下自动显示各交易所的资金费率和下次结算时间 | Automatically displays funding rate and next settlement time for each exchange in futures mode

## 🛠️ 技术栈 / Tech Stack

- **后端** | **Backend**: Flask + Flask-CORS + ccxt
- **前端** | **Frontend**: HTML5 + CSS3 + JavaScript (Vanilla)
- **数据源** | **Data Source**: ccxt unified exchange API interface
- **架构** | **Architecture**: RESTful API (支持后续扩展 WebSocket | Supports future WebSocket extension)

## 📊 数据来源 / Data Source

本项目使用 [ccxt](https://docs.ccxt.com/) 统一接口获取各交易所的公开市场数据（订单簿、币对列表、市场信息等）。所有数据均为公开数据，无需 API 密钥。

This project uses [ccxt](https://docs.ccxt.com/) unified interface to fetch public market data (orderbook, symbol lists, market info, etc.) from various exchanges. All data is public and no API keys are required.

### 支持的交易所 / Supported Exchanges

- **Binance** - 全球最大的加密货币交易所 | World's largest cryptocurrency exchange
- **Bybit** - 领先的衍生品交易所 | Leading derivatives exchange
- **Gate.io** - 全球知名的加密货币交易所 | Globally renowned cryptocurrency exchange
- **OKX** - 全球领先的加密货币交易所 | Global leading cryptocurrency exchange
- **Hyperliquid** - 去中心化永续合约交易所 | Decentralized perpetual contract exchange
- **Bitget** - 全球知名的数字资产交易平台 | Globally renowned digital asset trading platform
- **KuCoin** - 面向全球的数字货币交易所 | Global cryptocurrency exchange

## 📸 预览 / Preview

![screenshot](screenshot.png)

## 📄 许可证 / License

MIT License - 可自由使用和修改 | Free to use and modify
