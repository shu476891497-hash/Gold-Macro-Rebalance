# Dynamic Leveraged Hold (XAUUSD Macro Rebalance)

**Author:** [Shuxin](mailto:Shu47689497@gmail.com)  

## Logic
Always hold 1 oz of Gold (0.01 lot). Do not trade in and out.
Keep a 40% margin buffer (approx. $2000). 
- If Gold surges and equity goes above the target buffer, withdraw cash.
- If Gold drops and equity goes below the target buffer, deposit cash.

## Result (2021-2026)
- **Net Profit**: $2,443 (same as holding physical gold)
- **Initial Capital Required**: $740 (much lower than the $1850 physical cost)
- **IRR**: 35.8% / Year

## Start
1. Provide your own `XAUUSD_M1_2021_2026.csv` from MT5.
2. `python analyze_leverage_hold.py`
3. `python dynamic_leverage_hold.py`
4. `python run_leverage40_report.py`
