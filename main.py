# main.py
import os
from fastapi import FastAPI, Depends, HTTPException, Header
import uvicorn
APP_PASSWORD = os.getenv("APP_PASSWORD")
app = FastAPI()
def verify(x_app_password: str = Header(None)):
    if x_app_password != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="Unauthorized")
@app.get("/")
def health():
    return {"status": "AngelOne-Autobot running"}
@app.get("/price")
def price(symbol: str, _=Depends(verify)):
    # return live price from your AngelOne logic
    return {"symbol": symbol, "price": "..."}
@app.post("/api/order")
def place_order(order: dict, _=Depends(verify)):
    # your real order logic here - now protected
    return {"status": "order placed", "order": order}
import pyotp
from SmartApi import SmartConnect
@app.get("/holdings")
def holdings(_=Depends(verify)):
    obj=SmartConnect(api_key=os.getenv("API_KEY"))
    totp=pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
    obj.generateSession(os.getenv("CLIENT_ID"),os.getenv("PIN"),totp)
    return obj.holding()
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
