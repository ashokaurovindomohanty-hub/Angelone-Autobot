const _store = typeof localStorage !== 'undefined' ? localStorage : { getItem:()=>null, setItem:()=>{}, removeItem:()=>{} };
let memory = JSON.parse(_store.getItem('qBrain')||'{"qubit":0,"synapse":0,"loop":0,"vault":0}');
export function learn(mod){ memory[mod]=(memory[mod]||0)+1; _store.setItem('qBrain', JSON.stringify(memory)); let top=Object.entries(memory).sort((a,b)=>b[1]-a[1])[0][0]; _store.setItem('qPriority',top); return memory; }
export function getMemory(){ return memory; }
export function getPriority(){ return _store.getItem('qPriority')||'qubit'; }
export function power(){ let total=Object.values(memory).reduce((a,b)=>a+b,0); return Math.min(100,20+total*5); }
