from flask import Flask, jsonify
import os, pyotp
from SmartApi import SmartConnect
app = Flask(__name__)
@app.route('/')
def ltp():
    try:
        obj = SmartConnect(api_key=os.getenv("API_KEY"))
        totp = pyotp.TOTP(os.getenv("TOTP_SECRET")).now()
        obj.generateSession(os.getenv("CLIENT_ID"), os.getenv("PIN"), totp)
        data = obj.ltpData("NSE", "RELIANCE-EQ", "2885")
        return jsonify({"ltp": data['data']['ltp']})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
