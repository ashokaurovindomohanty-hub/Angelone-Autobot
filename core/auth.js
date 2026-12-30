export function verify(req){
  if(!process.env.QUANTUM_KEY) return true;
  return req.headers['x-quantum-key'] === process.env.QUANTUM_KEY;
}
