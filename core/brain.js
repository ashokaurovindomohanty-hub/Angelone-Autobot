let memory = JSON.parse(localStorage.getItem('qBrain')||'{"qubit":0,"synapse":0,"loop":0,"vault":0}');
export function learn(mod){
 memory[mod] = (memory[mod]||0)+1;
 localStorage.setItem('qBrain', JSON.stringify(memory));
 // Brain assigns priority
 let top = Object.entries(memory).sort((a,b)=>b[1]-a[1])[0][0];
 localStorage.setItem('qPriority', top);
 return memory;
}
export function getMemory(){ return memory; }
export function getPriority(){ return localStorage.getItem('qPriority')||'qubit'; }
export function power(){
 let total = Object.values(memory).reduce((a,b)=>a+b,0);
 return Math.min(100, 20 + total*5);
}
