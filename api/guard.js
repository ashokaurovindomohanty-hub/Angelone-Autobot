import { verify } from '../core/auth.js'
export default function handler(req,res){
  if(!verify(req)) return res.status(401).json({blocked:true})
  res.json({secure:true, coherence:"128-qubit"})
}
