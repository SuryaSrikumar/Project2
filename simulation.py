import numpy as np
from scipy.stats import norm

class AssetSimulation:
    def __init__(self, ticker, initial_price, mu=0.05, sigma=0.2, dt=1/252):
        self.ticker = ticker
        self.current_price = initial_price
        self.mu = mu
        self.sigma = sigma
        self.dt = dt
        self.price_history = [initial_price]
        
    def step(self, is_crisis=False):
        z = np.random.standard_normal()
        drift = (self.mu - 0.5 * self.sigma**2) * self.dt
        diffusion = self.sigma * np.sqrt(self.dt) * z
        
        jump = 0
        if is_crisis or np.random.poisson(0.5 * self.dt) > 0:
            jump = np.random.normal(-0.15, 0.1)
        
        self.current_price *= np.exp(drift + diffusion + jump)
        self.price_history.append(self.current_price)
        return self.current_price

class MarketSimulation:
    def __init__(self):
        self.assets = {
            '/ES': AssetSimulation('/ES', 5800.0, sigma=0.15),  # S&P 500
            '/NQ': AssetSimulation('/NQ', 21000.0, sigma=0.22), # Nasdaq
            '/CL': AssetSimulation('/CL', 75.0, sigma=0.35)     # Crude Oil
        }
        self.selected_ticker = '/ES'

    def step_all(self, crisis_ticker=None):
        results = {}
        for ticker, asset in self.assets.items():
            results[ticker] = asset.step(is_crisis=(ticker == crisis_ticker))
        return results

    def get_greeks(self, ticker, strike, expiry_days, option_type, r=0.04):
        asset = self.assets.get(ticker)
        F = asset.current_price
        T = max(expiry_days / 365.0, 0.0001)
        sigma = asset.sigma
        
        d1 = (np.log(F / strike) + (0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)
        
        # Price (Black-76)
        exp_rT = np.exp(-r * T)
        if option_type == 'call':
            price = exp_rT * (F * norm.cdf(d1) - strike * norm.cdf(d2))
            delta = exp_rT * norm.cdf(d1)
        else:
            price = exp_rT * (strike * norm.cdf(-d2) - F * norm.cdf(-d1))
            delta = -exp_rT * norm.cdf(-d1)
            
        gamma = exp_rT * norm.pdf(d1) / (F * sigma * np.sqrt(T))
        vega = F * exp_rT * norm.pdf(d1) * np.sqrt(T) / 100 # per 1% change
        theta = (- (F * sigma * exp_rT * norm.pdf(d1)) / (2 * np.sqrt(T)) 
                 + r * F * exp_rT * norm.cdf(d1 if option_type == 'call' else -d1)) / 365
        
        return {
            "price": float(price),
            "delta": float(delta),
            "gamma": float(gamma),
            "theta": float(theta),
            "vega": float(vega)
        }

class Portfolio:
    def __init__(self, initial_cash=100000.0):
        self.cash = initial_cash
        self.positions = [] # [{'ticker', 'type', 'qty', 'entry_price', 'strike', 'expiry'}]
        self.history = [initial_cash]

    def add_position(self, ticker, p_type, qty, price, strike=None, expiry=None):
        cost = qty * price
        # Margin logic (simplified: 10% for futures, 100% for options)
        margin_req = abs(cost) if p_type != 'future' else abs(qty * price * 0.1)
        
        if self.cash >= margin_req:
            self.cash -= cost
            self.positions.append({
                'ticker': ticker,
                'type': p_type,
                'qty': qty,
                'entry_price': price,
                'strike': strike,
                'expiry': expiry
            })
            return True
        return False

    def update_pnl(self, market_state, greeks_func):
        total_value = self.cash
        for pos in self.positions:
            ticker = pos['ticker']
            curr_f = market_state[ticker]
            if pos['type'] == 'future':
                total_value += pos['qty'] * (curr_f - pos['entry_price'])
            else:
                greeks = greeks_func(ticker, pos['strike'], pos['expiry'], pos['type'])
                total_value += pos['qty'] * greeks['price']
        
        self.history.append(total_value)
        return total_value
