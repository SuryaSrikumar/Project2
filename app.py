from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import os
import json
from dotenv import load_dotenv
from simulation import MarketSimulation, Portfolio

load_dotenv()

app = FastAPI()

# Multi-asset state
sim = MarketSimulation()
portfolio = Portfolio(initial_cash=100000.0)

PURDUE_API_URL = os.getenv("PURDUE_API_URL")
PURDUE_API_KEY = os.getenv("PURDUE_API_KEY")

class TradeRequest(BaseModel):
    ticker: str
    action: str 
    asset_type: str 
    qty: int
    strike: float = None
    expiry: int = 30

def call_purdue_llm(messages, is_json=False):
    headers = {"Authorization": f"Bearer {PURDUE_API_KEY}", "Content-Type": "application/json"}
    body = {
        "model": os.getenv("DEFAULT_MODEL", "llama3.1:latest"),
        "messages": messages,
        "stream": False
    }
    if is_json: body["response_format"] = {"type": "json_object"}
    try:
        response = requests.post(PURDUE_API_URL, headers=headers, json=body, timeout=10)
        return response.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return f"LLM Error: Could not reach trading floor assistant. ({str(e)})"

@app.get("/api/state")
async def get_state():
    market_data = {}
    for t, a in sim.assets.items():
        market_data[t] = {
            "price": a.current_price,
            "history": a.price_history[-50:]
        }
    return {
        "market": market_data,
        "portfolio": {
            "cash": portfolio.cash,
            "positions": portfolio.positions,
            "net_worth": portfolio.history[-1]
        }
    }

@app.post("/api/step")
async def step_sim(crisis_ticker: str = None):
    prices = sim.step_all(crisis_ticker=crisis_ticker)
    net_worth = portfolio.update_pnl(prices, sim.get_greeks)
    return {"prices": prices, "net_worth": net_worth}

@app.post("/api/trade")
async def trade(req: TradeRequest):
    greeks = sim.get_greeks(req.ticker, req.strike, req.expiry, req.asset_type) if req.asset_type != 'future' else {"price": sim.assets[req.ticker].current_price}
    price = greeks['price']
    
    qty = req.qty if req.action == 'buy' else -req.qty
    success = portfolio.add_position(req.ticker, req.asset_type, qty, price, req.strike, req.expiry)
    
    if not success:
        raise HTTPException(status_code=400, detail="Insufficient margin for this trade.")
    return {"status": "success", "price": price}

@app.get("/api/edu/tutorial")
async def get_tutorial(step: int = 0):
    msgs = [
        {"role": "system", "content": "You are a professional Pit Trader. Teach the student about complex options strategies and greeks."},
        {"role": "user", "content": f"Explain trading concept step {step}. Focus on risk management."}
    ]
    return {"content": call_purdue_llm(msgs)}

@app.get("/api/chain")
async def get_chain(ticker: str):
    asset = sim.assets[ticker]
    price = asset.current_price
    # Generate a dummy chain around ATM
    strikes = [round(price * factor / 10) * 10 for factor in [0.95, 0.98, 1.0, 1.02, 1.05]]
    chain = []
    for s in strikes:
        call = sim.get_greeks(ticker, s, 30, 'call')
        put = sim.get_greeks(ticker, s, 30, 'put')
        chain.append({"strike": s, "call": call, "put": put})
    return chain

if os.path.exists("static"):
    app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)
