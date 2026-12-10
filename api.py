from SmartApi import SmartConnect
import pyotp
API_KEY="YOUR_API_KEY"
CLIENT_ID="YOUR_CLIENT_ID"
PIN="YOUR_PIN"
TOTP_SECRET="YOUR_TOTP_SECRET"
obj=SmartConnect(api_key=API_KEY)
totp=pyotp.TOTP(TOTP_SECRET).now()
data=obj.generateSession(CLIENT_ID, PIN, totp)
print(data)
# placeOrder logic uses BUY_PRICE/SELL_PRICE from dashboard
