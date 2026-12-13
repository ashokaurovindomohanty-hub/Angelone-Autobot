export async function qubit(){
 try{
  let [c, s] = await Promise.all([
   fetch('https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=inr').then(r=>r.json()),
   fetch('/api/qubit').then(r=>r.json()).catch(()=>({qubit:""}))
  ])
  let crypto = `BTC ₹${c.bitcoin.inr.toLocaleString()} | ETH ₹${c.ethereum.inr.toLocaleString()}`
  let stocks = s.qubit ? ` | ${s.qubit}` : ""
  return crypto + stocks
 }catch(e){
  return "QUBIT CORE → Superposition active. Entangling states...";
 }
}
