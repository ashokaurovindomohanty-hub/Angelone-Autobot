import { fibonacciLevels } from './fibonacci.js';
import { getMemory, learn, power } from '../core/brain.js';
import { saveToVault } from '../memory/vault.js';
const ideas = [
 "Launch AI trading bot for AngelOne",
 "Build sci-fi portfolio to attract clients",
 "Automate daily market report",
 "Create quantum vault for strategies",
 "Generate content with AI agents"
];
export function synapse(){
 return ideas[Math.floor(Math.random()*ideas.length)];
}
export function updateWeight(signal, weight=0.5, learningRate=0.1){
  // Hebbian-style update
  return weight + learningRate * signal * (1 - weight);
}
export function linkMemory(synapseId){
  const mem = getMemory(synapseId);
  if(mem){
    console.log(`Synapse ${synapseId} linked to memory:`, mem);
    return { linked: true, data: mem };
  }
  return { linked: false };
}
export function decaySignal(signal, decayRate=0.02, interval=100){
  let current = signal;
  const timer = setInterval(() => {
    current *= (1 - decayRate);
    if(current < 0.01){
      current = 0;
      clearInterval(timer);
    }
    document.dispatchEvent(new CustomEvent('synapseDecay', { detail: current }));
  }, interval);
  return timer;
}
export function fireThreshold(signal, threshold=0.63){
  if(signal >= threshold){
    document.dispatchEvent(new Event('synapseFired'));
    return true;
  }
  return false;
}
export function autoSaveSynapse(synapseId, data){
  const payload = {
    id: synapseId,
    timestamp: Date.now(),
    fibonacci: fibonacciLevels,
    data
  };
  saveToVault(payload);
  console.log(`Synapse ${synapseId} auto-saved to vault`);
  return payload;
}
