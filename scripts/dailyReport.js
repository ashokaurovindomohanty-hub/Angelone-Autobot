import fs from 'fs'
async function fetchPrices(){
  // mock for now - replace with your AngelOne API later
  return {
    BTC: 68200,
    ETH: 3850,
    RELIANCE: 1485,
    TATASTEEL: 142,
    PTC: 178
  }
}
export async function generateDailyReport(){
  const data = await fetchPrices()
  const report = {
    date: new Date().toISOString().slice(0,10),
    prices: data,
    generatedAt: new Date().toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})
  }
  fs.writeFileSync('data/daily_report.json', JSON.stringify(report, null, 2))
  console.log("Report saved:", report.date, report)
}
generateDailyReport()
