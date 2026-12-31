export default async function handler(req, res){
  const report = await fetch(`${process.env.VERCEL_URL}/data/daily_report.json`).then(r=>r.json()).catch(()=>null)
  // mock fallback
  const pnl = -5551 // replace with live calc later: sum((ltp - avg)*qty)
  const threshold = parseInt(req.query.threshold || "-5000")
  
  const triggered = pnl <= threshold
  res.status(200).json({ 
    pnl, 
    threshold, 
    triggered, 
    message: triggered ? `P&L ${pnl} hit threshold ${threshold}` : `P&L ${pnl} safe`,
    expires: "15:30 IST today"
  })
}
