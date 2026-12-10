import os, pyotp, json
from SmartApi import SmartConnect
def handler(req, res):
    try:
        obj = SmartConnect(api_key=os.getenv("API_KEY"))
        totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
        obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
        data = obj.ltpData("NSE", "RELIANCE-EQ", "2885")
        ltp = data['data']['ltp']
        res.status_code = 200
        res.headers["Content-Type"] = "application/json"
        res.send(json.dumps({"ltp": ltp}))
    except Exception as e:
        res.status_code = 500
        res.headers["Content-Type"] = "application/json"
        res.send(json.dumps({"error": str(e)}))
