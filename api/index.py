import os, json, traceback
try:
    import pyotp
    from SmartApi import SmartConnect
except Exception as e:
    def handler(request):
        return {"statusCode":500,"body":json.dumps({"import_error":str(e)})}
else:
    def handler(request):
        try:
            obj = SmartConnect(api_key=os.getenv("API_KEY"))
            totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now() if os.getenv("TOTP_SECRET") else ""
            obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
            data = obj.ltpData("NSE","RELIANCE-EQ","2885")
            return {"statusCode":200,"headers":{"Content-Type":"application/json"},"body":json.dumps({"ltp":data['data']['ltp']})}
        except Exception as e:
            return {"statusCode":500,"headers":{"Content-Type":"application/json"},"body":json.dumps({"error":str(e),"trace":traceback.format_exc()[:500]})}
