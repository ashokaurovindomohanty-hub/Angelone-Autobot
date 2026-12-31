import fs from 'fs'
import { SmartAPI } from 'smartapi-javascript'
import totp from 'totp-generator'
async function fetchLivePrices(){
  const smart = new SmartAPI({ api_key: process.env.API_KEY })
  const token = totp(process.env.TOTP_SECRET)
  await smart.generateSession(process.env.CLIENT_ID, process.env.PIN, token)
  
  const holdings = await smart.getHolding()
  const prices = {}
  for(const h of holdings.data){
    prices[h.tradingsymbol] = h.ltp
  }
  return prices
}
export async function generateDailyReport(){
  const prices = await fetchLivePrices()
  const report = {
    date: new Date().toISOString().slice(0,10),
    prices,
    generatedAt: new Date().toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})
  }
  fs.writeFileSync('data/daily_report.json', JSON.stringify(report, null, 2))
  console.log("Live report saved:", report)
}
generateDailyReport() 
