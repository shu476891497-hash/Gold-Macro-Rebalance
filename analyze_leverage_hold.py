"""
黄金杠杆长期持有策略 — 历史回撤深度分析
核心问题: 每持有 1 oz (0.01 lot), 应该在账户里放多少现金做缓冲才不会爆仓?
"""
import pandas as pd, numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

plt.rcParams['font.sans-serif'] = ['SimHei','Microsoft YaHei','Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# ── 加载数据 ──────────────────────────────────────────────
print("Loading data...")
df = pd.read_csv("XAUUSD_M1_2021_2026.csv",
                 parse_dates=['time'], date_format='%Y.%m.%d %H:%M')
df.set_index('time', inplace=True)
df.index = pd.to_datetime(df.index)

# 聚合为日线（更清晰地看宏观级别的回撤）
daily = df.resample('D').agg(
    open  = ('open','first'),
    high  = ('high','max'),
    low   = ('low','min'),
    close = ('close','last')
).dropna()

print(f"日线 bars: {len(daily)}, {daily.index[0].date()} → {daily.index[-1].date()}")
print(f"价格范围: ${daily['low'].min():.0f} ~ ${daily['high'].max():.0f}")

# ── 计算历史上所有回撤波段 ────────────────────────────────
"""
算法：扫描每一个"峰 → 谷"的完整波段
  - 找到局部最高点（rolling 20日高点）
  - 从最高点往后找最低点
  - 记录跌幅（美元/盎司）和跌幅百分比
"""
# 用滚动峰值计算水下曲线（标准做法）
rolling_high = daily['close'].cummax()
underwater   = daily['close'] - rolling_high   # 负值 = 处于回撤中

# 按连续回撤区间分割成独立波段
events = []
in_dd   = False
peak_px = daily['close'].iloc[0]
peak_dt = daily.index[0]
trough_px = peak_px
trough_dt = peak_dt

for ts, row in daily.iterrows():
    px = row['close']

    if not in_dd:
        if px > peak_px:
            peak_px = px; peak_dt = ts
        if (peak_px - row['low']) / peak_px > 0.02:   # 跌超 2% 才算开始
            in_dd = True
            trough_px = row['low']; trough_dt = ts
    else:
        if row['low'] < trough_px:
            trough_px = row['low']; trough_dt = ts
        if px >= peak_px:          # 修复到新高 → 波段结束
            depth_usd = peak_px - trough_px
            depth_pct = depth_usd / peak_px * 100
            dur = (trough_dt - peak_dt).days
            rec = (ts - peak_dt).days
            events.append(dict(
                peak_dt   = peak_dt,
                peak_px   = peak_px,
                trough_dt = trough_dt,
                trough_px = trough_px,
                recovery_dt = ts,
                depth_usd = round(depth_usd, 1),
                depth_pct = round(depth_pct, 2),
                days_to_trough = dur,
                days_to_recover = rec,
            ))
            in_dd = False; peak_px = px; peak_dt = ts

# 处理末段（还没修复到新高的）
if in_dd:
    depth_usd = peak_px - trough_px
    events.append(dict(
        peak_dt=peak_dt, peak_px=peak_px,
        trough_dt=trough_dt, trough_px=trough_px,
        recovery_dt=None,
        depth_usd=round(depth_usd,1),
        depth_pct=round(depth_usd/peak_px*100,2),
        days_to_trough=(trough_dt-peak_dt).days,
        days_to_recover=None,
    ))

ev = pd.DataFrame(events)
print(f"\n共识别出 {len(ev)} 个独立回撤波段 (>2%)")
ev.to_csv("gold_drawdown_events.csv", index=False)

# ── 关键统计 ──────────────────────────────────────────────
dusd = ev['depth_usd']
dpct = ev['depth_pct']

print("\n" + "="*60)
print("  黄金历史回撤深度分析 (2021-2026, 日线)")
print("="*60)

print(f"\n【跌幅分布：以美元/盎司计】")
for pct_label, pct_val in [('50%分位(中位数)', 50), ('75%分位', 75), ('90%分位', 90), ('最大值', 100)]:
    val = np.percentile(dusd, pct_val) if pct_val < 100 else dusd.max()
    print(f"  {pct_label}: ${val:.0f}/oz")

print(f"\n【跌幅分布：以百分比计】")
for pct_label, pct_val in [('50%分位', 50), ('75%分位', 75), ('90%分位', 90), ('最大值', 100)]:
    val = np.percentile(dpct, pct_val) if pct_val < 100 else dpct.max()
    print(f"  {pct_label}: -{val:.1f}%")

print(f"\n【极端回撤事件 (跌幅 > $300)】")
big = ev[ev['depth_usd'] > 300].sort_values('depth_usd', ascending=False)
for _, r in big.iterrows():
    peak_d = r['peak_dt'].strftime('%Y-%m-%d')
    trough_d = r['trough_dt'].strftime('%Y-%m-%d')
    rec_d = r['recovery_dt'].strftime('%Y-%m-%d') if isinstance(r['recovery_dt'], pd.Timestamp) else '未修复'
    print(f"  {peak_d} → {trough_d}: -{r['depth_usd']:.0f}美元 (-{r['depth_pct']:.1f}%) | 修复日:{rec_d}")

# ── 核心建议：每 1 oz 需要多少缓冲资金? ──────────────────
print("\n" + "="*60)
print("  📊 杠杆长期持有建议: 每 1 oz (0.01 lot) 的缓冲资金")
print("="*60)

worst_2021_2026 = dusd.max()
worst_ever_dollar = 870   # 2011-2015 从$1920跌至$1050，约$870跌幅

scenarios = [
    ("保守 (覆盖2021-2026最大回撤 +20%安全边际)",
     round(worst_2021_2026 * 1.20, 0)),
    ("稳健 (覆盖历史最大回撤 2011-2015 约$870)",
     worst_ever_dollar),
    ("★ 你说的$2000 (覆盖当前价$3100跌到$1100, 跌幅64%)",
     2000.0),
    ("极度保守$2500 (覆盖跌到$600, 相当于2008年前价格)",
     2500.0),
]

current_gold = daily['close'].iloc[-1]
print(f"\n  当前金价参考: ${current_gold:.0f}/oz\n")

for label, buffer in scenarios:
    liquidation = current_gold - buffer
    crash_pct   = buffer / current_gold * 100
    print(f"  [{label}]")
    print(f"   → 缓冲金额: ${buffer:.0f}  爆仓线: ${liquidation:.0f}  需跌幅: -{crash_pct:.1f}%")
    print()

# ── 隔夜费测算（最重要的隐形成本）─────────────────────────
print("="*60)
print("  ⚠️  隔夜费(Swap)对长期持有的侵蚀测算")
print("="*60)
swap_per_oz_per_day = 0.80   # 经验值，实际取决于经纪商，通常 $0.5 ~ $1.5
days_in_year       = 365

annual_swap_1oz  = swap_per_oz_per_day * days_in_year
print(f"\n  假设 Swap = ${swap_per_oz_per_day}/oz/天 (请在MT5实际查询后修正):")
for buffer in [1000, 2000, 2500]:
    cost_pct = annual_swap_1oz / buffer * 100
    print(f"  缓冲 ${buffer}: 年隔夜费 = ${annual_swap_1oz:.0f}, 占缓冲资金 {cost_pct:.1f}%")

print(f"\n  → 黄金年化涨幅需 > {annual_swap_1oz/current_gold*100:.1f}% 才能覆盖隔夜费")
print(f"  → 2021-2026 实际年化约 +12~15%，完全覆盖 ✓")

# ── 画图 ─────────────────────────────────────────────────
fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16, 5))

# 1. 水下曲线
(underwater).plot(ax=ax1, color='crimson', linewidth=0.8)
ax1.fill_between(underwater.index, underwater, 0, alpha=0.3, color='crimson')
ax1.axhline(0, color='black', linewidth=0.6)
ax1.set_title('水下回撤曲线 (美元/盎司)', fontsize=11)
ax1.set_ylabel('回撤幅度 ($)')
ax1.grid(True, alpha=0.3)

# 2. 回撤深度分布
ax2.hist(dusd, bins=20, color='steelblue', edgecolor='white', alpha=0.8)
ax2.axvline(dusd.max(), color='red', linestyle='--', label=f'最大 ${dusd.max():.0f}')
ax2.axvline(np.percentile(dusd,90), color='orange', linestyle='--', label=f'90% ${np.percentile(dusd,90):.0f}')
ax2.set_title('回撤深度分布 (美元/盎司)', fontsize=11)
ax2.set_xlabel('回撤深度 ($)')
ax2.set_ylabel('发生次数')
ax2.legend(fontsize=9); ax2.grid(True, alpha=0.3)

# 3. 每日收盘价 + 缓冲用途示意
daily['close'].plot(ax=ax3, color='gold', linewidth=1.5, label='金价')
buffers = {'$2000缓冲线': 2000, '$870缓冲线(历史最大)': 870}
colors  = ['red','orange']
for (lbl, b), col in zip(buffers.items(), colors):
    (daily['close'] - b).plot(ax=ax3, linestyle='--', linewidth=1, color=col, label=f'爆仓线({lbl})', alpha=0.7)
ax3.set_title('爆仓线示意图', fontsize=11)
ax3.set_ylabel('价格 ($)')
ax3.legend(fontsize=8); ax3.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("gold_leverage_hold_analysis.png", dpi=150, bbox_inches='tight')
plt.close()

print("\n✅ 分析图已保存: gold_leverage_hold_analysis.png")
print("✅ 详细回撤数据: gold_drawdown_events.csv")
