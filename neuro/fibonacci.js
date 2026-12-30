import { updateWeight, linkMemory, decaySignal, fireThreshold, autoSaveSynapse } from './synapse.js';
// neuro/fibonacci.js - LIVE Fibonacci Spiral
export const fibonacciLevels = [0, 23.6, 38.2, 61.8, 63.2, 78.6, 100];

export function fibonacciSequence(n=12){
  const seq=[0,1];
  for(let i=2;i<n;i++) seq.push(seq[i-1]+seq[i-2]);
  return seq;
}

let synapseWeight = 0.5;
export function activateFibonacciSpiral(){
  let signal = 0.65; // simulated signal
  synapseWeight = updateWeight(signal, synapseWeight);
  const canFire = fireThreshold(signal); // check but don't block
  if(canFire){
    linkMemory('synapse-28');
    autoSaveSynapse('synapse-28', { signal, weight: synapseWeight });
  }
  decaySignal(signal);
  const dome = document.getElementById('synapse-dome');
  const bar = document.getElementById('synapseBar');
  const canvas = document.getElementById('fibCanvas');
  if(dome) dome.classList.add('active-spiral');
  if(bar) bar.classList.add('active-spiral');
  if(!canvas) return;
  canvas.style.display='block';
  const ctx = canvas.getContext('2d');
  let angle=0;
  function draw(){
    ctx.clearRect(0,0,canvas.width,canvas.height);
    ctx.save();
    ctx.translate(canvas.width/2, canvas.height/2);
    ctx.rotate(angle);
  for(let i=0;i<500;i++){
    const r = 3.8 * Math.sqrt(i);
    const theta = i * 137.508 * Math.PI/180;
    const x = Math.cos(theta) * r;
    const y = Math.sin(theta) * r;
    const size = 2 + r*0.015;
    ctx.fillStyle = `hsl(${42 + i*0.25}, 100%, ${62}%)`;
    ctx.shadowBlur = 6;
    ctx.shadowColor = '#facc15';
    ctx.beginPath();
    ctx.arc(x,y,size,0,Math.PI*2);
    ctx.fill();
  }
  ctx.restore();
  angle += 0.006;
  requestAnimationFrame(draw);
}
draw();
}
window.activateFibonacciSpiral = activateFibonacciSpiral;
// auto-run loop — keeps spiral glowing for 1 or 5 logics
if(!window._fibLoop){
  window._fibLoop = setInterval(()=> {
    if(document.getElementById('synapse-dome')?.classList.contains('active-spiral')){
      // keep decaying and re-firing gently
      decaySignal(0.65);
    }
  }, 1500);
}
// auto-start on load
activateFibonacciSpiral();
