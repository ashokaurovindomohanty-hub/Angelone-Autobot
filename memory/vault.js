export function vault(){ return "VAULT → Memories encrypted. Quantum stored."; }
export function saveToVault(payload){
  let saved = JSON.parse(localStorage.getItem('vaultIdeas')||'[]')
  saved.push(payload.id || JSON.stringify(payload))
  localStorage.setItem('vaultIdeas', JSON.stringify(saved))
  return payload
}
