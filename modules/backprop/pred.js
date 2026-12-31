import fs from 'fs'
export function getDailyReport(){
  try{
    return JSON.parse(fs.readFileSync('data/daily_report.json','utf8'))
  } catch { return null }
}
// use it without touching existing pred logic
const report = getDailyReport()
console.log(report ? `Pred using report: ${report.date}` : "No report yet")
