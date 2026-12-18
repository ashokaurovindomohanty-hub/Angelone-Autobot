// neuro/fibonacci.js - Fibonacci Spiral for SYNAPSE DOME
export const fibonacciLevels = [0, 23.6, 38.2, 61.8, 63.2, 78.6, 100];
export function fibonacciSequence(n=12){
  const seq=[0,1];
  for(let i=2;i<n;i++) seq.push(seq[i-1]+seq[i-2]);
  return seq;
}
export function activateFibonacciSpiral(){
  const dome = document.getElementById('synapse-dome');
  const bar = document.getElementById('synapseBar');
  if(dome) dome.classList.add('active-spiral');
  if(bar) bar.classList.add('active-spiral');
  console.log("Fibonacci Spiral Activated - 63.2% Golden Level");
}
window.activateFibonacciSpiral = activateFibonacciSpiral;
