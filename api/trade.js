import { SmartAPI } from "smartapi-javascript";
import { authenticator } from "otplib";
export default async function handler(req,res){
  const { ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_PASSWORD, ANGEL_TOTP_SECRET } = process.env
  if(!ANGEL_API_KEY) return res.status(500).json({error:"Secrets missing in Vercel"})
  try {
    const smart_api = new SmartAPI({ api_key: ANGEL_API_KEY });
    const totp = authenticator.generate(ANGEL_TOTP_SECRET);
    await smart_api.generateSession(ANGEL_CLIENT_ID, ANGEL_PASSWORD, totp);
    const orderParams = {
      variety: "NORMAL",
      tradingsymbol: req.query.symbol || "RELIANCE-EQ",
      symboltoken: "2885",
      transactiontype: req.query.side || "BUY",
      exchange: "NSE",
      ordertype: req.query.price ? "LIMIT" : "MARKET",
      producttype: "DELIVERY",
      duration: "DAY",
      price: req.query.price || "0",
      quantity: req.query.qty || "2"
    };
    const data = await smart_api.placeOrder(orderParams);
    return res.json({status:"placed", data});
  } catch(e){
    return res.status(500).json({error: e.message});
  }
}
