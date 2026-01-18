#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
multicrypto_server.py - 多交易所聚合订单簿服务器

使用 ccxt 统一接口，聚合多个主流交易所的订单簿数据
支持现货和合约，支持币对映射和精度转换
"""

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import ccxt
import json
import os
from decimal import Decimal
from datetime import datetime
import logging
from typing import Dict, List, Optional, Tuple

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

# 支持的交易所配置
EXCHANGE_CONFIG = {
    'binance': {
        'name': 'Binance',
        'spot_type': 'spot',
        'swap_type': 'future',
        'quote': 'USDT',
        'ccxt_class': 'binance',
        'ccxt_swap_class': 'binanceusdm',
    },
    'bybit': {
        'name': 'Bybit',
        'spot_type': 'spot',
        'swap_type': 'swap',
        'quote': 'USDT',
        'ccxt_class': 'bybit',
    },
    'gate': {
        'name': 'Gate.io',
        'spot_type': 'spot',
        'swap_type': 'swap',
        'quote': 'USDT',
        'ccxt_class': 'gateio',
    },
    'okx': {
        'name': 'OKX',
        'spot_type': 'spot',
        'swap_type': 'swap',
        'quote': 'USDT',
        'ccxt_class': 'okx',
    },
    'hyperliquid': {
        'name': 'Hyperliquid',
        'spot_type': 'spot',  # 支持现货
        'swap_type': 'swap',
        'quote': 'USDC',
        'ccxt_class': 'hyperliquid',
    },
    'bitget': {
        'name': 'Bitget',
        'spot_type': 'spot',
        'swap_type': 'swap',
        'quote': 'USDT',
        'ccxt_class': 'bitget',
    },
    'kucoin': {
        'name': 'KuCoin',
        'spot_type': 'spot',
        'swap_type': 'swap',
        'quote': 'USDT',
        'ccxt_class': 'kucoin',
        'ccxt_swap_class': 'kucoinfutures',  # KuCoin 需要使用独立的 kucoinfutures 实例
    }
}

# 数据目录（相对路径，便于移植）
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, 'data')

# 币对映射缓存（用户可自定义映射）
symbol_mapping_file = os.path.join(DATA_DIR, 'symbol_mapping.json')

# 市场信息缓存
market_info_cache = {}

# 本地市场数据缓存（从文件加载）
local_market_data_cache = {}

# 交易所实例缓存
exchange_instances = {}


def load_symbol_mapping():
    """加载币对映射配置"""
    if os.path.exists(symbol_mapping_file):
        try:
            with open(symbol_mapping_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载币对映射失败: {e}")
    return {}


def save_symbol_mapping(mapping):
    """保存币对映射配置"""
    os.makedirs(DATA_DIR, exist_ok=True)
    try:
        with open(symbol_mapping_file, 'w', encoding='utf-8') as f:
            json.dump(mapping, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"保存币对映射失败: {e}")
        return False


def load_local_market_data(exchange_id: str, market_type: str = 'spot'):
    """从本地文件加载市场数据"""
    cache_key = f"{exchange_id}_{market_type}"
    
    # 如果已缓存，直接返回
    if cache_key in local_market_data_cache:
        return local_market_data_cache[cache_key]
    
    # 读取本地文件（从 data/ 子文件夹）
    filename = f"market_data_{exchange_id}_{market_type}.json"
    filepath = os.path.join(DATA_DIR, filename)
    
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                local_market_data_cache[cache_key] = data
                logger.debug(f"从本地文件加载 {exchange_id} {market_type} 市场数据")
                return data
        except Exception as e:
            logger.warning(f"读取本地市场数据失败 {filepath}: {e}")
    
    return None


def get_exchange_instance(exchange_id: str, market_type: str = 'spot'):
    """获取交易所实例（带缓存）"""
    cache_key = f"{exchange_id}_{market_type}"
    
    if cache_key in exchange_instances:
        return exchange_instances[cache_key]
    
    config = EXCHANGE_CONFIG.get(exchange_id)
    if not config:
        return None
    
    try:
        # 根据市场类型选择交易所类
        if market_type == 'swap' and 'ccxt_swap_class' in config:
            ccxt_class_name = config['ccxt_swap_class']
        else:
            ccxt_class_name = config['ccxt_class']
        
        exchange_class = getattr(ccxt, ccxt_class_name)
        
        # 创建交易所实例
        exchange = exchange_class({
            'enableRateLimit': True,
            'options': {
                'defaultType': market_type if market_type in ['spot', 'swap', 'future'] else 'spot'
            }
        })
        
        exchange_instances[cache_key] = exchange
        return exchange
    except Exception as e:
        logger.error(f"创建交易所实例失败 {exchange_id} {market_type}: {e}")
        return None


def normalize_base_symbol(symbol_str: str) -> str:
    """标准化币对基础名称（去掉计价币和分隔符）"""
    if not symbol_str:
        return ''
    
    symbol_str = symbol_str.upper().strip()
    
    # 处理 ccxt 格式：BTC/USDT -> BTC
    if '/' in symbol_str:
        parts = symbol_str.split('/')
        if len(parts) >= 1:
            return parts[0]
    
    # 处理下划线格式：BTC_USDT -> BTC
    if '_' in symbol_str:
        parts = symbol_str.split('_')
        if len(parts) >= 1:
            return parts[0]
    
    # 处理连字符格式：BTC-USDT -> BTC
    if '-' in symbol_str:
        parts = symbol_str.split('-')
        if len(parts) >= 1:
            return parts[0]
    
    # 如果没有任何分隔符，尝试移除计价币后缀
    for quote in ['USDT', 'USDC', 'USD']:
        if symbol_str.endswith(quote):
            return symbol_str[:-len(quote)]
    
    return symbol_str


def get_active_symbols(exchange_id: str, market_type: str = 'spot') -> List[str]:
    """获取交易所的活跃币对列表（优先从本地文件读取）"""
    # 检查交易所是否支持该市场类型
    config = EXCHANGE_CONFIG.get(exchange_id)
    if config:
        if market_type == 'spot' and not config.get('spot_type'):
            return []  # 不支持现货，直接返回空列表
        if market_type == 'swap' and not config.get('swap_type'):
            return []  # 不支持合约，直接返回空列表
    
    # 优先尝试从本地文件读取
    local_data = load_local_market_data(exchange_id, market_type)
    if local_data and 'symbols' in local_data:
        logger.debug(f"{exchange_id} {market_type}: 从本地文件读取 {len(local_data['symbols'])} 个币对")
        return local_data['symbols']
    
    # 如果本地文件不存在，实时获取（回退方案）
    logger.info(f"{exchange_id} {market_type}: 本地文件不存在，实时获取币对列表...")
    exchange = get_exchange_instance(exchange_id, market_type)
    if not exchange:
        logger.warning(f"无法创建交易所实例: {exchange_id} {market_type}")
        return []
    
    try:
        logger.debug(f"开始加载 {exchange_id} {market_type} 市场数据...")
        exchange.load_markets(True)  # 强制刷新
        
        if not exchange.markets:
            logger.warning(f"{exchange_id} {market_type}: 市场数据为空")
            return []
        
        config = EXCHANGE_CONFIG[exchange_id]
        quote = config['quote']
        
        active_symbols = []
        for symbol, market in exchange.markets.items():
            # 检查是否符合条件
            try:
                if market.get('active') is True:
                    if market_type == 'spot' and market.get('type') == 'spot' and market.get('quote') == quote:
                        active_symbols.append(symbol)
                    elif market_type == 'swap':
                        # 合约：只要永续（无到期日）
                        if market.get('type') in ['swap', 'future']:
                            if market.get('quote') == quote and market.get('expiry') is None:
                                active_symbols.append(symbol)
            except Exception as e:
                logger.debug(f"处理币对 {symbol} 时出错: {e}")
                continue
        
        logger.info(f"{exchange_id} {market_type}: 获取到 {len(active_symbols)} 个活跃币对")
        if len(active_symbols) > 0:
            logger.debug(f"{exchange_id} 示例币对: {active_symbols[:5]}")
        return sorted(active_symbols)
    except Exception as e:
        logger.error(f"获取 {exchange_id} {market_type} 币对列表失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return []


def get_market_info(exchange_id: str, symbol: str, market_type: str = 'spot') -> Optional[Dict]:
    """获取币对的详细信息（精度、面值等）（优先从本地文件读取）"""
    cache_key = f"{exchange_id}_{symbol}_{market_type}"
    if cache_key in market_info_cache:
        return market_info_cache[cache_key]
    
    # 优先尝试从本地文件读取
    local_data = load_local_market_data(exchange_id, market_type)
    if local_data and 'market_info' in local_data:
        market_info = local_data['market_info'].get(symbol)
        if market_info:
            market_info_cache[cache_key] = market_info
            return market_info
    
    # 如果本地文件不存在或没有该币对，实时获取（回退方案）
    exchange = get_exchange_instance(exchange_id, market_type)
    if not exchange:
        return None
    
    try:
        exchange.load_markets(True)
        market = exchange.markets.get(symbol)
        if not market:
            return None
        
        info = {
            'symbol': symbol,
            'exchange': exchange_id,
            'type': market_type,
            'base': market.get('base'),
            'quote': market.get('quote'),
            'precision_price': str(market.get('precision', {}).get('price', 8)),
            'precision_amount': str(market.get('precision', {}).get('amount', 8)),
            'contractSize': market.get('contractSize', 1),  # 合约面值
            'active': market.get('active', False),
        }
        
        market_info_cache[cache_key] = info
        return info
    except Exception as e:
        # 处理速率限制错误（429）- 静默处理，避免日志过多
        error_str = str(e)
        if '429' in error_str or 'RateLimitExceeded' in error_str or 'Too Many Requests' in error_str:
            logger.debug(f"{exchange_id} {symbol}: 速率限制，使用缓存数据")
            # 尝试从本地数据获取
            local_data = load_local_market_data(exchange_id, market_type)
            if local_data and 'market_info' in local_data:
                market_info = local_data['market_info'].get(symbol)
                if market_info:
                    return market_info
            return None
        logger.error(f"获取市场信息失败 {exchange_id} {symbol}: {e}")
        return None


def convert_contract_amount(amount: float, contract_size: float) -> float:
    """将合约数量（张）转换为币数"""
    return amount * contract_size


def parse_orderbook_entry(entry):
    """解析订单簿条目，支持 [price, amount] 或 [price, amount, orders_count] 格式"""
    if isinstance(entry, (list, tuple)) and len(entry) >= 2:
        price = float(entry[0])
        amount = float(entry[1])
        return price, amount
    return None, None


def fetch_funding_rate(exchange_id: str, symbol: str, market_type: str = 'swap') -> Optional[Dict]:
    """获取资金费率（仅合约）"""
    # 只有合约才有资金费率
    if market_type != 'swap':
        return None
    
    exchange = get_exchange_instance(exchange_id, market_type)
    if not exchange:
        return None
    
    try:
        # 尝试获取资金费率
        funding_rate = exchange.fetch_funding_rate(symbol)
        
        if funding_rate:
            return {
                'exchange': exchange_id,
                'symbol': symbol,
                'fundingRate': funding_rate.get('fundingRate'),
                'fundingTimestamp': funding_rate.get('fundingTimestamp'),
                'fundingDatetime': funding_rate.get('fundingDatetime'),
                'nextFundingTimestamp': funding_rate.get('nextFundingTimestamp'),
                'nextFundingDatetime': funding_rate.get('nextFundingDatetime'),
                'interval': funding_rate.get('interval'),  # 结算周期（毫秒）
                'previousFundingRate': funding_rate.get('previousFundingRate'),
            }
    except AttributeError:
        # 方法不存在，跳过
        pass
    except Exception as e:
        # 静默处理错误（某些交易所可能不支持）
        logger.debug(f"获取资金费率失败 {exchange_id} {symbol}: {e}")
    
    return None


def fetch_orderbook(exchange_id: str, symbol: str, market_type: str = 'spot', limit: int = 100) -> Optional[Dict]:
    """获取订单簿数据（带错误处理）"""
    exchange = get_exchange_instance(exchange_id, market_type)
    if not exchange:
        return None
    
    try:
        # 获取市场信息
        market_info = get_market_info(exchange_id, symbol, market_type)
        if not market_info:
            return None
        
        # 获取订单簿（ccxt 统一接口）
        try:
            orderbook = exchange.fetch_order_book(symbol, limit)
        except Exception as e:
            # 处理速率限制错误（429）
            error_str = str(e)
            if '429' in error_str or 'RateLimitExceeded' in error_str or 'Too Many Requests' in error_str:
                logger.warning(f"{exchange_id} {symbol}: 速率限制，跳过本次请求")
                return None
            # 其他错误也记录但不抛出，返回 None 让调用方处理
            logger.error(f"获取订单簿失败 {exchange_id} {symbol}: {e}")
            return None
        
        # 转换合约数量（如果需要）
        contract_size = market_info.get('contractSize', 1)
        
        # 解析买盘（兼容不同格式：2元素或3元素）
        bids = []
        for entry in orderbook.get('bids', []):
            price, amount = parse_orderbook_entry(entry)
            if price is not None and amount is not None:
                if market_type == 'swap' and contract_size != 1:
                    amount = convert_contract_amount(amount, contract_size)
                bids.append([price, amount])
        
        # 解析卖盘（兼容不同格式：2元素或3元素）
        asks = []
        for entry in orderbook.get('asks', []):
            price, amount = parse_orderbook_entry(entry)
            if price is not None and amount is not None:
                if market_type == 'swap' and contract_size != 1:
                    amount = convert_contract_amount(amount, contract_size)
                asks.append([price, amount])
        
        return {
            'exchange': exchange_id,
            'symbol': symbol,
            'market_type': market_type,
            'bids': bids,
            'asks': asks,
            'timestamp': orderbook.get('timestamp'),
            'market_info': market_info
        }
    except Exception as e:
        logger.error(f"获取订单簿失败 {exchange_id} {symbol}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None


@app.route('/')
def index():
    """主页面"""
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), 'index.html')


@app.route('/api/exchanges', methods=['GET'])
def get_exchanges():
    """获取支持的交易所列表"""
    exchanges = []
    for exchange_id, config in EXCHANGE_CONFIG.items():
        exchanges.append({
            'id': exchange_id,
            'name': config['name'],
            'quote': config['quote'],
            'supports_spot': config['spot_type'] is not None,
            'supports_swap': config['swap_type'] is not None,
        })
    return jsonify(exchanges)


@app.route('/api/symbols/<exchange_id>', methods=['GET'])
def get_symbols(exchange_id: str):
    """获取交易所的活跃币对列表"""
    market_type = request.args.get('type', 'spot')  # spot or swap
    
    if exchange_id not in EXCHANGE_CONFIG:
        return jsonify({'error': '不支持的交易所'}), 400
    
    symbols = get_active_symbols(exchange_id, market_type)
    return jsonify({
        'exchange': exchange_id,
        'market_type': market_type,
        'symbols': symbols,
        'count': len(symbols)
    })


@app.route('/api/search_symbol', methods=['GET'])
def search_symbol():
    """搜索币对，返回所有提供该币对的交易所"""
    base_symbol = request.args.get('base', '').upper().strip()
    market_type = request.args.get('type', 'spot')  # spot or swap
    
    if not base_symbol:
        return jsonify({'error': '请提供币对基础名称'}), 400
    
    result = {
        'base_symbol': base_symbol,
        'market_type': market_type,
        'available_exchanges': []
    }
    
    logger.info(f"搜索币对: {base_symbol} ({market_type})")
    
    for exchange_id in EXCHANGE_CONFIG.keys():
        config = EXCHANGE_CONFIG[exchange_id]
        
        # 跳过不支持的市场类型
        if market_type == 'spot' and not config.get('spot_type'):
            continue
        if market_type == 'swap' and not config.get('swap_type'):
            continue
        try:
            symbols = get_active_symbols(exchange_id, market_type)
            logger.debug(f"{exchange_id}: 获取到 {len(symbols)} 个币对")
            
            # 优先从本地文件读取 market_info（更快速，不依赖 exchange.markets）
            local_data = load_local_market_data(exchange_id, market_type)
            has_local_market_info = local_data and 'market_info' in local_data
            
            # 查找匹配的币对
            matched_symbols = []
            for symbol in symbols:
                try:
                    base_to_match = None
                    
                    # 方法1: 优先从本地数据读取 base
                    if has_local_market_info:
                        market_info = local_data['market_info'].get(symbol)
                        if market_info:
                            base_to_match = market_info.get('base', '').upper()
                            # 如果匹配成功，直接使用本地数据
                            if base_to_match == base_symbol:
                                matched_symbols.append({
                                    'symbol': symbol,
                                    'market_info': market_info
                                })
                                logger.debug(f"匹配到 {exchange_id}: {symbol} (base={base_to_match}, 来自本地数据)")
                                continue
                    
                    # 方法2: 标准化币对名称（备用）
                    normalized_symbol = normalize_base_symbol(symbol)
                    if normalized_symbol == base_symbol:
                        # 如果本地数据中没有，尝试获取市场信息
                        market_info = get_market_info(exchange_id, symbol, market_type)
                        if not market_info and has_local_market_info:
                            market_info = local_data['market_info'].get(symbol)
                        if market_info:
                            matched_symbols.append({
                                'symbol': symbol,
                                'market_info': market_info
                            })
                            logger.debug(f"匹配到 {exchange_id}: {symbol} (base={normalized_symbol}, 标准化匹配)")
                except Exception as e:
                    logger.debug(f"处理币对 {symbol} 时出错: {e}")
                    continue
            
            if matched_symbols:
                result['available_exchanges'].append({
                    'exchange_id': exchange_id,
                    'exchange_name': EXCHANGE_CONFIG[exchange_id]['name'],
                    'symbols': matched_symbols
                })
                logger.info(f"{exchange_id}: 找到 {len(matched_symbols)} 个匹配币对")
        except Exception as e:
            logger.error(f"搜索 {exchange_id} 时出错: {e}")
            continue
    
    logger.info(f"搜索完成: 找到 {len(result['available_exchanges'])} 个交易所")
    return jsonify(result)


@app.route('/api/orderbook', methods=['GET'])
def get_orderbook():
    """获取聚合订单簿数据"""
    exchange_ids = request.args.get('exchanges', '').split(',')
    symbols = request.args.get('symbols', '').split(',')
    market_type = request.args.get('type', 'spot')
    limit = int(request.args.get('limit', 100))
    
    if not exchange_ids or not symbols or exchange_ids[0] == '' or symbols[0] == '':
        return jsonify({'error': '请提供交易所和币对参数'}), 400
    
    result = {
        'market_type': market_type,
        'orderbooks': []
    }
    
    # 修复：按索引对应关系匹配交易所和币对
    # 前端传递的 exchanges 和 symbols 应该是一一对应的（相同索引）
    processed_exchanges = set()  # 避免重复处理
    
    for i, exchange_id in enumerate(exchange_ids):
        exchange_id = exchange_id.strip()
        if not exchange_id or exchange_id not in EXCHANGE_CONFIG:
            continue
        
        # 跳过已处理的交易所（避免重复）
        if exchange_id in processed_exchanges:
            continue
        
        # 从对应位置获取币对（索引一一对应）
        symbol = None
        if i < len(symbols):
            symbol = symbols[i].strip() if symbols[i] else None
        
        # 如果索引位置没有币对，尝试从 currentSymbols 映射中查找
        # 但实际上前端应该保证一一对应，这里作为备用
        if not symbol:
            logger.debug(f"交易所 {exchange_id} 在索引 {i} 位置没有对应的币对，跳过")
            continue
        
        processed_exchanges.add(exchange_id)
        orderbook_data = fetch_orderbook(exchange_id, symbol, market_type, limit)
        if orderbook_data:
            # 如果是合约，尝试获取资金费率
            if market_type == 'swap':
                funding_rate = fetch_funding_rate(exchange_id, symbol, market_type)
                if funding_rate:
                    orderbook_data['funding_rate'] = funding_rate
            
            result['orderbooks'].append(orderbook_data)
    
    return jsonify(result)


@app.route('/api/market_info', methods=['GET'])
def get_market_info_api():
    """获取市场信息"""
    exchange_id = request.args.get('exchange')
    symbol = request.args.get('symbol')
    market_type = request.args.get('type', 'spot')
    
    if not exchange_id or not symbol:
        return jsonify({'error': '请提供交易所和币对参数'}), 400
    
    info = get_market_info(exchange_id, symbol, market_type)
    if info:
        return jsonify(info)
    else:
        return jsonify({'error': '未找到市场信息'}), 404


@app.route('/api/symbol_mapping', methods=['GET'])
def get_symbol_mapping():
    """获取币对映射配置"""
    return jsonify(load_symbol_mapping())


@app.route('/api/symbol_mapping', methods=['POST'])
def update_symbol_mapping():
    """更新币对映射配置"""
    data = request.json
    mapping = load_symbol_mapping()
    
    # 更新映射
    key = data.get('key')
    value = data.get('value')
    if key and value:
        mapping[key] = value
        if save_symbol_mapping(mapping):
            return jsonify({'success': True, 'mapping': mapping})
        else:
            return jsonify({'error': '保存失败'}), 500
    
    return jsonify({'error': '无效的参数'}), 400


@app.route('/api/test_symbols/<exchange_id>', methods=['GET'])
def test_symbols(exchange_id: str):
    """测试端点：检查币对列表加载"""
    market_type = request.args.get('type', 'spot')
    
    if exchange_id not in EXCHANGE_CONFIG:
        return jsonify({'error': '不支持的交易所'}), 400
    
    try:
        exchange = get_exchange_instance(exchange_id, market_type)
        if not exchange:
            return jsonify({'error': '无法创建交易所实例'}), 500
        
        exchange.load_markets(True)
        
        symbols = get_active_symbols(exchange_id, market_type)
        
        # 返回一些示例币对
        sample_symbols = symbols[:10] if len(symbols) > 10 else symbols
        
        return jsonify({
            'exchange': exchange_id,
            'market_type': market_type,
            'total_symbols': len(symbols),
            'sample_symbols': sample_symbols,
            'markets_loaded': len(exchange.markets) if exchange.markets else 0
        })
    except Exception as e:
        import traceback
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


if __name__ == '__main__':
    print("=" * 60)
    print("多交易所聚合订单簿服务器")
    print("=" * 60)
    print(f"服务器地址: http://localhost:8001")
    print(f"API文档: http://localhost:8001/api/exchanges")
    print("=" * 60)
    print(f"数据目录: {DATA_DIR}")
    print("=" * 60)
    
    # 确保数据目录存在
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # 设置日志级别
    logging.getLogger().setLevel(logging.INFO)
    
    app.run(host='0.0.0.0', port=8001, debug=True)
