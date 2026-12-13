export async function qubit(){
 try{
  let r = await fetch('https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=inr')
  let d = await r.json()
  return `BTC ₹${d.bitcoin.inr.toLocaleString()} | ETH ₹${d.ethereum.inr.toLocaleString()}`
 }catch(e){ return "QUBIT CORE → Superposition active. Entangling states..."; }
}
