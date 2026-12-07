#!/usr/bin/env python3
import sys
import json
import math

def main():
    assets = ["ETH", "SOL", "RAY"]
    
    # History of closes per asset
    closes = {a: [] for a in assets}
    
    # Positions and pending orders
    shares = {a: 0 for a in assets}
    latest_close = {a: 0 for a in assets}
    pending_order = {a: None for a in assets} # {"action": "buy"/"sell", "pct": N, "qty": N}
    last_trade_step = {a: -999 for a in assets}
    
    # Balance in pBTC (1 BTC = 10^12 pBTC)
    BTC_UNIT = 1_000_000_000_000
    btc_balance = BTC_UNIT
    
    step_counter = 0
    equity_peak = float(BTC_UNIT)
    brake_active = False
    
    # EMA parameters
    fast_span = 8
    slow_span = 21
    fast_alpha = 2.0 / (fast_span + 1)
    slow_alpha = 2.0 / (slow_span + 1)
    
    fast_ema = {a: 0.0 for a in assets}
    slow_ema = {a: 0.0 for a in assets}
    
    for line in sys.stdin:
        line = line.strip()
        if not line:
            print(json.dumps({"action": "hold"}))
            sys.stdout.flush()
            continue
        
        try:
            candle = json.loads(line)
            asset = candle["asset"]
            c_open = int(candle["open"])
            c_close = int(candle["close"])
        except Exception:
            print(json.dumps({"action": "hold"}))
            sys.stdout.flush()
            continue
        
        # Increment step counter once per distinct step (when first asset "ETH" appears)
        if asset == assets[0]:
            step_counter += 1
        
        # 1. Fill pending order for this asset using current candle's open
        if pending_order[asset] is not None:
            order = pending_order[asset]
            pending_order[asset] = None
            
            # Total holdings E in pBTC
            E = btc_balance
            for a in assets:
                E += shares[a] * latest_close[a] // BTC_UNIT
            
            pct = order["pct"]
            action = order["action"]
            
            if action == "buy":
                spend = math.floor(E * pct / 100)
                if spend <= btc_balance and spend > 0:
                    net_spend = math.floor(spend * 9970 / 10000)
                    if c_open > 0:
                        qty = math.floor(net_spend * BTC_UNIT / c_open)
                        if qty > 0:
                            btc_balance -= spend
                            shares[asset] += qty
                            last_trade_step[asset] = step_counter
            elif action == "sell":
                qty = order.get("qty", shares[asset])
                qty = min(shares[asset], qty)
                if qty > 0 and c_open > 0:
                    proceeds = math.floor(qty * c_open / BTC_UNIT)
                    net_proceeds = math.floor(proceeds * 9970 / 10000)
                    shares[asset] -= qty
                    btc_balance += net_proceeds
                    last_trade_step[asset] = step_counter

        # 2. Update latest close and EMA history
        latest_close[asset] = c_close
        closes[asset].append(c_close)
        
        if fast_ema[asset] == 0.0:
            fast_ema[asset] = float(c_close)
            slow_ema[asset] = float(c_close)
        else:
            fast_ema[asset] = fast_alpha * c_close + (1.0 - fast_alpha) * fast_ema[asset]
            slow_ema[asset] = slow_alpha * c_close + (1.0 - slow_alpha) * slow_ema[asset]
            
        # 3. Calculate current total holdings E and drawdown
        E = btc_balance
        for a in assets:
            E += shares[a] * latest_close[a] // BTC_UNIT
            
        if E > equity_peak:
            equity_peak = float(E)
            
        drawdown = (equity_peak - E) / equity_peak if equity_peak > 0 else 0.0
        
        # Drawdown brake re-arm logic
        if brake_active:
            if drawdown <= 0.02:
                brake_active = False
        else:
            if drawdown > 0.05:
                brake_active = True
        
        # 4. Decision logic
        decision = {"action": "hold"}
        
        # Require at least 25 candles per asset before trading
        history_ready = all(len(closes[a]) >= 25 for a in assets)
        
        if history_ready:
            if brake_active:
                if shares[asset] > 0:
                    qty = shares[asset]
                    decision = {"action": "sell", "pct": 100, "qty": qty}
            else:
                in_uptrend = fast_ema[asset] > slow_ema[asset]
                active_positions = sum(1 for a in assets if shares[a] > 0)
                
                # Cross-sectional momentum: return over last 16 candles
                returns = {}
                for a in assets:
                    if len(closes[a]) >= 16:
                        returns[a] = (closes[a][-1] - closes[a][-16]) / closes[a][-16]
                    else:
                        returns[a] = 0.0
                
                sorted_assets = sorted(assets, key=lambda x: returns[x], reverse=True)
                top_asset_1 = sorted_assets[0]
                top_asset_2 = sorted_assets[1]
                
                cooldown_elapsed = (step_counter - last_trade_step[asset]) >= 12
                
                if shares[asset] == 0:
                    spend = math.floor(E * 50 / 100)
                    can_afford = spend <= btc_balance
                    
                    if (in_uptrend 
                        and (asset == top_asset_1 or asset == top_asset_2) 
                        and returns[asset] > 0.005 
                        and cooldown_elapsed 
                        and btc_balance > (BTC_UNIT * 0.1) 
                        and active_positions < 2 
                        and can_afford):
                        decision = {"action": "buy", "pct": 50}
        
        if decision["action"] != "hold":
            pending_order[asset] = decision
        else:
            pending_order[asset] = None
        
        # Output decision without qty field (engine expects action and pct)
        out_decision = {"action": decision["action"]}
        if "pct" in decision:
            out_decision["pct"] = decision["pct"]
        print(json.dumps(out_decision))
        sys.stdout.flush()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(json.dumps({"action": "hold"}))
        sys.stdout.flush()
