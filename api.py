import os, pyotp
from SmartApi import SmartConnect
def connect():
    obj = SmartConnect(api_key=os.getenv("API_KEY"))
# patch AngelOne timeout 7s->20s
try:
    import SmartApi.smartConnect as sc
    _orig_post = sc.requests.post
    def _patched_post(*args, **kwargs):
        kwargs['timeout'] = 20
        return _orig_post(*args, **kwargs)
    sc.requests.post = _patched_post
except: pass

    obj._timeout = 20
    totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
    data = obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
    return obj, data
def place_order(obj, symbol="RELIANCE-EQ", token="2885", side="BUY", price=2500, qty=1):
    return obj.placeOrder({
        "variety":"NORMAL","tradingsymbol":symbol,"symboltoken":token,
        "transactiontype":side,"exchange":"NSE","ordertype":"LIMIT",
        "producttype":"INTRADAY","duration":"DAY","price":price,"quantity":qty
    })
