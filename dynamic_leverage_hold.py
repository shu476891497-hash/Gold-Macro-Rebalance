"""
动态杠杆持有策略 — 多 Buffer Ratio 对比回测
修正: Buy & Hold 基准用同等 1 oz 实物（$1,849初始）
新增: buffer_ratio = 50% / 40% / 35% / 30% 四组对比
"""
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from scipy.optimize import brentq

plt.rcParams['font.sans-serif'] = ['SimHei','Microsoft YaHei','Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

SWAP_PER_DAY  = 0.06     # 0.01 lot (1oz) 隔夜费 $/天
REBALANCE_DAY = 7        # 每7天调整一次

# ── 加载数据 ───────────────────────────────────────────
print("Loading data...")
df = pd.read_csv("XAUUSD_M1_2021_2026.csv",
                 parse_dates=['time'], date_format='%Y.%m.%d %H:%M')
df.set_index('time', inplace=True)
df.index = pd.to_datetime(df.index)

weekly = df['close'].resample('W').last().dropna().reset_index()
weekly.columns = ['date', 'price']

entry_price = weekly['price'].iloc[0]
final_price = weekly['price'].iloc[-1]
total_days  = (weekly['date'].iloc[-1] - weekly['date'].iloc[0]).days
total_years = total_days / 365.25

print(f"区间: {weekly['date'].iloc[0].date()} → {weekly['date'].iloc[-1].date()}")
print(f"入场: ${entry_price:.0f}/oz  当前: ${final_price:.0f}/oz  ({total_years:.1f}年)")

# ── IRR 计算函数 ─────────────────────────────────────
def calc_irr(cash_flows):
    """cash_flows: [(days, amount)] 负=付出 正=收回"""
    d = np.array([cf[0] for cf in cash_flows])
    a = np.array([cf[1] for cf in cash_flows])
    y = d / 365.25
    def npv(r):
        return np.sum(a / (1 + r) ** y)
    try:
        return brentq(npv, -0.99, 500.0) * 100
    except:
        return None

# ── 核心模拟函数 ────────────────────────────────────
def simulate(buffer_ratio):
    """
    全程持有 1 oz，每周调整账户现金，维持净值 = 金价 × buffer_ratio
    返回所有关键指标和时间序列
    """
    initial_buffer = entry_price * buffer_ratio
    balance = initial_buffer

    cash_flows  = [(0, -initial_buffer)]
    deposits    = []
    withdrawals = []
    equity_curve = []
    liquidated  = False
    liquidation_date = None

    for i, row in weekly.iterrows():
        price = row['price']
        date  = row['date']
        days  = (date - weekly['date'].iloc[0]).days

        # Swap
        balance -= SWAP_PER_DAY * REBALANCE_DAY

        # 净值
        floating_pnl = price - entry_price
        equity = balance + floating_pnl

        # 爆仓检测
        if equity <= 0:
            liquidated = True
            liquidation_date = date
            cash_flows.append((days, 0))  # 全亏完
            break

        required = price * buffer_ratio
        diff = equity - required

        if diff > 1:      # 提现
            balance -= diff
            cash_flows.append((days, +diff))
            withdrawals.append((date, diff))
        elif diff < -1:   # 补仓
            deposit = -diff
            balance += deposit
            cash_flows.append((days, -deposit))
            deposits.append((date, deposit))

        equity_curve.append({'date': date, 'price': price,
                             'equity': balance + floating_pnl,
                             'required': required})

    if not liquidated:
        final_equity = balance + (final_price - entry_price)
        cash_flows.append((total_days, +final_equity))
    else:
        final_equity = 0

    total_deposited  = initial_buffer + sum(a for _, a in deposits)
    total_withdrawn  = sum(a for _, a in withdrawals)
    total_swap       = SWAP_PER_DAY * total_days

    irr = calc_irr(cash_flows) if not liquidated else -100
    ec  = pd.DataFrame(equity_curve).set_index('date') if equity_curve else pd.DataFrame()

    return {
        'buffer_ratio':    buffer_ratio,
        'initial_buffer':  initial_buffer,
        'total_deposited': total_deposited,
        'total_withdrawn': total_withdrawn,
        'final_equity':    final_equity,
        'net_profit':      (total_withdrawn + final_equity) - total_deposited,
        'total_swap':      total_swap,
        'irr':             irr,
        'n_deposits':      len(deposits),
        'n_withdrawals':   len(withdrawals),
        'liquidated':      liquidated,
        'liquidation_date':liquidation_date,
        'ec':              ec,
        'deposits':        deposits,
        'withdrawals':     withdrawals,
    }

# ── 修正 Buy & Hold 基准 ──────────────────────────────
# 公平比较: 用 $entry_price 买 1 oz 实物，等待到 $final_price
bnh_invest   = entry_price        # $1,849 买 1 oz 实物
bnh_final    = final_price        # $4,407
bnh_profit   = bnh_final - bnh_invest   # $2,558
bnh_irr      = ((bnh_final / bnh_invest) ** (1 / total_years) - 1) * 100

print(f"\nBuy & Hold 基准 (1 oz 实物):")
print(f"  投入: ${bnh_invest:.0f} → 价值: ${bnh_final:.0f} | 利润: ${bnh_profit:.0f} | 年化: {bnh_irr:.1f}%")

# ── 运行四种 Buffer Ratio ─────────────────────────────
buffer_ratios = [0.50, 0.40, 0.35, 0.30]
results = []

print("\n" + "="*72)
print("  动态杠杆持有 — Buffer Ratio 对比")
print(f"  Swap=${SWAP_PER_DAY}/oz/天 | 入场=${entry_price:.0f} | 出场=${final_price:.0f}")
print("="*72)

for ratio in buffer_ratios:
    r = simulate(ratio)
    results.append(r)
    liq_str = f"⚠️ 爆仓于{r['liquidation_date'].strftime('%Y-%m')}" if r['liquidated'] else "✓"
    print(f"\n  【Buffer {ratio*100:.0f}%】爆仓线 = 跌{ratio*100:.0f}% | 初始存入 ${r['initial_buffer']:.0f}")
    print(f"    总投入: ${r['total_deposited']:.0f}  总提现: ${r['total_withdrawn']:.0f}  "
          f"最终取回: ${r['final_equity']:.0f}")
    print(f"    净利润: ${r['net_profit']:.0f}  Swap: ${r['total_swap']:.0f}")
    print(f"    补仓次数: {r['n_deposits']}  提现次数: {r['n_withdrawals']}")
    print(f"    ★ IRR年化: {r['irr']:.1f}%  {liq_str}")

print(f"\n  Buy & Hold (1 oz实物) 年化: {bnh_irr:.1f}%")

# ── 可视化 ─────────────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
colors_map = {0.50: '#2196F3', 0.40: '#4CAF50', 0.35: '#FF9800', 0.30: '#F44336'}

# 图1: 各方案 IRR 对比柱状图
ax1 = axes[0, 0]
labels  = [f"Buffer\n{int(r['buffer_ratio']*100)}%" for r in results]
irrs    = [r['irr'] for r in results]
colors  = [colors_map[r['buffer_ratio']] for r in results]
bars = ax1.bar(labels, irrs, color=colors, width=0.5, edgecolor='white')
ax1.axhline(bnh_irr, color='gold', linewidth=2, linestyle='--', label=f'BnH 1oz实物 {bnh_irr:.1f}%')
for bar, val in zip(bars, irrs):
    ax1.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.5,
             f'{val:.1f}%', ha='center', fontsize=12, fontweight='bold')
ax1.set_title('IRR 年化收益率对比', fontsize=12)
ax1.set_ylabel('年化收益率 (%)')
ax1.legend(fontsize=10); ax1.grid(True, alpha=0.3, axis='y')
ax1.set_ylim(0, max(irrs)*1.25)

# 图2: 账户净值曲线
ax2 = axes[0, 1]
for r in results:
    if not r['ec'].empty:
        r['ec']['equity'].plot(ax=ax2, label=f"Buffer {int(r['buffer_ratio']*100)}%",
                               color=colors_map[r['buffer_ratio']], linewidth=1.5)
# 金价作为参考
weekly.set_index('date')['price'].plot(ax=ax2, color='gold', linestyle='--',
                                        linewidth=1, alpha=0.6, label='金价 (/oz)')
ax2.set_title('账户净值走势', fontsize=12)
ax2.set_ylabel('净值 ($)')
ax2.legend(fontsize=9); ax2.grid(True, alpha=0.3)
ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f'${x:,.0f}'))

# 图3: 初始资金需求 vs IRR
ax3 = axes[1, 0]
init_buffers = [r['initial_buffer'] for r in results]
irr_vals = [r['irr'] for r in results]
sc = ax3.scatter(init_buffers, irr_vals, s=150,
                  c=[colors_map[r['buffer_ratio']] for r in results], zorder=5)
ax3.axhline(bnh_irr, color='gold', linestyle='--', label=f'BnH {bnh_irr:.1f}%')
for r in results:
    ax3.annotate(f"Buffer {int(r['buffer_ratio']*100)}%\n${r['initial_buffer']:.0f}",
                 (r['initial_buffer'], r['irr']),
                 textcoords='offset points', xytext=(10, -10), fontsize=9)
ax3.set_title('初始资金需求 vs IRR (越左越高越好)', fontsize=12)
ax3.set_xlabel('初始存入 ($)'); ax3.set_ylabel('IRR (%)')
ax3.legend(fontsize=9); ax3.grid(True, alpha=0.3)

# 图4: 总计现金流比较
ax4 = axes[1, 1]
x = np.arange(len(results))
w = 0.22
bar1 = ax4.bar(x - w*1.5, [r['initial_buffer'] for r in results], w,
               color='#607D8B', label='初始存入', alpha=0.8)
bar2 = ax4.bar(x - w*0.5, [sum(a for _,a in r['deposits']) for r in results], w,
               color='#F44336', label='累计补仓', alpha=0.8)
bar3 = ax4.bar(x + w*0.5, [r['total_withdrawn'] for r in results], w,
               color='#4CAF50', label='累计提现', alpha=0.8)
bar4 = ax4.bar(x + w*1.5, [r['final_equity'] for r in results], w,
               color='#2196F3', label='最终取回', alpha=0.8)
ax4.set_xticks(x)
ax4.set_xticklabels([f"Buffer {int(r['buffer_ratio']*100)}%" for r in results])
ax4.set_title('各方案现金流分布', fontsize=12)
ax4.set_ylabel('金额 ($)')
ax4.legend(fontsize=9); ax4.grid(True, alpha=0.3, axis='y')
ax4.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x,_: f'${x:,.0f}'))

plt.suptitle(f'动态杠杆持有 Buffer Ratio 对比 | Swap=${SWAP_PER_DAY}/oz/天 | {total_years:.1f}年', fontsize=13)
plt.tight_layout()
plt.savefig("dynamic_leverage_sensitivity.png", dpi=150, bbox_inches='tight')
plt.close()
print("\n✅ 图表: dynamic_leverage_sensitivity.png")
