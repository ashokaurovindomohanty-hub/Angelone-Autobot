// neuro/fibonacci.js - LIVE Fibonacci Spiral
export const fibonacciLevels = [0, 23.6, 38.2, 61.8, 63.2, 78.6, 100];

export function fibonacciSequence(n=12){
  const seq=[0,1];
  for(let i=2;i<n;i++) seq.push(seq[i-1]+seq[i-2]);
  return seq;
}

export function activateFibonacciSpiral(){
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
    ctx.strokeStyle = '#facc15';
    ctx.lineWidth = 2;
    ctx.beginPath();
  let x=0, y=0, r=2;
  for(let i=0;i<200;i++){
    r += 0.35;
    x = Math.cos(i*0.25) * r;
    y = Math.sin(i*0.25) * r;
    if(i===0) ctx.moveTo(x,y);
    else ctx.lineTo(x,y);
  }
    ctx.stroke();
    ctx.restore();
    angle += 0.02;
    requestAnimationFrame(draw);
  }
  draw();
  }
window.activateFibonacciSpiral = activateFibonacciSpiral;
