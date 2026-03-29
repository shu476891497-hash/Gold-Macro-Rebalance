"""
自动连接 MT5 抓取 XAUUSD (黄金) M1 原始分钟线数据
用于重平衡策略和 CTA 策略回测分析使用。
"""
import MetaTrader5 as mt5
import pandas as pd
import datetime as dt

def main():
    print("初始化 MT5 连接...")
    if not mt5.initialize():
        print("MT5 初始化失败，请确保软件已打开且允许接口连接。")
        return
        
    symbol = "XAUUSD"
    print(f"开始抓取 {symbol} M1 数据 (2021-01-01 至今)...")
    
    utc_from = dt.datetime(2021, 1, 1)
    utc_to = dt.datetime.now()
    
    rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, utc_from, utc_to)
    mt5.shutdown()
    
    if rates is None or len(rates) == 0:
        print("获取失败，请检查你经纪商的品种名称是否为 XAUUSD (有时带有后缀如 XAUUSD.a 或 GOLD)")
        return
        
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df['time'] = df['time'].dt.strftime('%Y.%m.%d %H:%M')
    
    # 按照标准回测列名输出
    df = df[['time', 'open', 'high', 'low', 'close', 'tick_volume']]
    
    filename = "XAUUSD_M1_2021_2026.csv"
    df.to_csv(filename, index=False)
    print(f"成功攫取 {len(df):,} 条历史 K 线记录，已保存至 {filename}")

if __name__ == "__main__":
    main()
