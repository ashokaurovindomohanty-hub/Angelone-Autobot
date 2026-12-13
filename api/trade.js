export default async function handler(req,res){
 const { ANGEL_API_KEY, ANGEL_CLIENT_ID, ANGEL_PASSWORD, ANGEL_TOTP_SECRET } = process.env
 if(!ANGEL_API_KEY) return res.status(500).json({error:"Secrets missing in Vercel"})
 // Placeholder for AngelOne order call - we will add real SDK next
 return res.json({status:"wired", client: ANGEL_CLIENT_ID, ready: true})
}
