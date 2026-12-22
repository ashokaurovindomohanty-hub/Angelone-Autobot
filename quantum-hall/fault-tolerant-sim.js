const PHYSICAL_QUBIT_COUNT = 1_000_000;
const MAX_DEMO_QUBITS = 40;
const DEMO_LOGICAL_QUBITS = 5;
const MAX_SPARSE_AMPLITUDES = 65_536;

const complex = (re, im = 0) => ({ re, im });
const add = (a, b) => complex(a.re + b.re, a.im + b.im);
const scale = (a, factor) => complex(a.re * factor, a.im * factor);

export class SparseStateVector {
  constructor(qubitCount = MAX_DEMO_QUBITS) {
    if (!Number.isInteger(qubitCount) || qubitCount < 1 || qubitCount > MAX_DEMO_QUBITS) {
      throw new RangeError(`Demo state vectors support 1-${MAX_DEMO_QUBITS} qubits.`);
    }
    this.qubitCount = qubitCount;
    this.amplitudes = new Map([[0n, complex(1)]]);
  }

  applyX(qubit) {
    this.#validateQubit(qubit);
    const mask = 1n << BigInt(qubit);
    const next = new Map();
    for (const [basis, amplitude] of this.amplitudes) next.set(basis ^ mask, amplitude);
    this.amplitudes = next;
  }

  applyH(qubit) {
    this.#validateQubit(qubit);
    const mask = 1n << BigInt(qubit);
    const next = new Map();
    const factor = 1 / Math.sqrt(2);
    for (const [basis, amplitude] of this.amplitudes) {
      const unchanged = basis & ~mask;
      const signed = (basis & mask) === 0n ? amplitude : scale(amplitude, -1);
      next.set(unchanged, add(next.get(unchanged) ?? complex(0), scale(amplitude, factor)));
      const flipped = unchanged | mask;
      next.set(flipped, add(next.get(flipped) ?? complex(0), scale(signed, factor)));
    }
    if (next.size > MAX_SPARSE_AMPLITUDES) {
      throw new RangeError('Sparse-state amplitude limit reached.');
    }
    this.amplitudes = next;
  }

  measure(qubit, random = Math.random) {
    this.#validateQubit(qubit);
    const mask = 1n << BigInt(qubit);
    let probabilityOne = 0;
    for (const [basis, amplitude] of this.amplitudes) {
      if ((basis & mask) !== 0n) probabilityOne += amplitude.re ** 2 + amplitude.im ** 2;
    }
    const outcome = random() < probabilityOne ? 1 : 0;
    const probability = outcome ? probabilityOne : 1 - probabilityOne;
    const normalization = probability > 0 ? 1 / Math.sqrt(probability) : 0;
    for (const [basis, amplitude] of this.amplitudes) {
      if (Number((basis & mask) !== 0n) !== outcome) this.amplitudes.delete(basis);
      else this.amplitudes.set(basis, scale(amplitude, normalization));
    }
    return outcome;
  }

  applyT1Relaxation(qubit, elapsedMicroseconds, t1Microseconds, random = Math.random) {
    this.#validateQubit(qubit);
    if (!(elapsedMicroseconds >= 0) || !(t1Microseconds > 0)) {
      throw new RangeError('Elapsed time must be non-negative and T1 must be positive.');
    }
    const mask = 1n << BigInt(qubit);
    const decayProbability = 1 - Math.exp(-elapsedMicroseconds / t1Microseconds);
    const jump = new Map();
    const noJump = new Map();
    let jumpProbability = 0;
    let noJumpProbability = 0;
    for (const [basis, amplitude] of this.amplitudes) {
      if ((basis & mask) !== 0n) {
        const jumpAmplitude = scale(amplitude, Math.sqrt(decayProbability));
        const noJumpAmplitude = scale(amplitude, Math.sqrt(1 - decayProbability));
        const relaxedBasis = basis & ~mask;
        jump.set(relaxedBasis, add(jump.get(relaxedBasis) ?? complex(0), jumpAmplitude));
        noJump.set(basis, noJumpAmplitude);
        jumpProbability += jumpAmplitude.re ** 2 + jumpAmplitude.im ** 2;
        noJumpProbability += noJumpAmplitude.re ** 2 + noJumpAmplitude.im ** 2;
      } else {
        noJump.set(basis, amplitude);
        noJumpProbability += amplitude.re ** 2 + amplitude.im ** 2;
      }
    }
    const relaxed = random() < jumpProbability;
    const probability = relaxed ? jumpProbability : noJumpProbability;
    const selected = relaxed ? jump : noJump;
    const normalization = probability > 0 ? 1 / Math.sqrt(probability) : 0;
    this.amplitudes = new Map(
      [...selected].map(([basis, amplitude]) => [basis, scale(amplitude, normalization)]),
    );
    return relaxed;
  }

  #validateQubit(qubit) {
    if (!Number.isInteger(qubit) || qubit < 0 || qubit >= this.qubitCount) {
      throw new RangeError('Qubit index is outside the configured demo slice.');
    }
  }
}

export class FaultTolerantSimulator {
  constructor({ random = Math.random } = {}) {
    this.random = random;
    this.physical = {
      modeledQubitCount: PHYSICAL_QUBIT_COUNT,
      demoSliceQubits: MAX_DEMO_QUBITS,
      physicalErrorRate: 0.003,
      t1Microseconds: 100,
      state: new SparseStateVector(MAX_DEMO_QUBITS),
    };
    this.surfaceCode = { distance: 7, cycles: 0, correctedEvents: 0 };
    this.logical = {
      advertisedCapacity: 1000,
      demoQubits: DEMO_LOGICAL_QUBITS,
      state: new SparseStateVector(DEMO_LOGICAL_QUBITS),
    };
  }

  applyNoisyX(qubit) {
    this.physical.state.applyX(qubit);
    if (this.random() < this.physical.physicalErrorRate) this.physical.state.applyX(qubit);
  }

  advanceTime(elapsedMicroseconds) {
    let relaxationEvents = 0;
    for (let qubit = 0; qubit < this.physical.demoSliceQubits; qubit += 1) {
      if (this.physical.state.applyT1Relaxation(
        qubit,
        elapsedMicroseconds,
        this.physical.t1Microseconds,
        this.random,
      )) relaxationEvents += 1;
    }
    return relaxationEvents;
  }

  stabilizerMeasurementCycle() {
    const { physicalErrorRate } = this.physical;
    const defects = [];
    for (let y = 0; y < this.surfaceCode.distance; y += 1) {
      for (let x = 0; x < this.surfaceCode.distance; x += 1) {
        if (this.random() < physicalErrorRate) defects.push({ x, y });
      }
    }
    const correction = decodeSyndromeLookup(defects, this.surfaceCode.distance);
    this.surfaceCode.cycles += 1;
    this.surfaceCode.correctedEvents += correction.length;
    return { cycle: this.surfaceCode.cycles, defects, correction };
  }

  injectMagicState() {
    return { injected: true, mode: 'stub', note: 'Magic-state preparation is not simulated.' };
  }

  logicalGroverOperator(markedItems) {
    const dimension = 2 ** this.logical.demoQubits;
    const marked = new Set(markedItems);
    if ([...marked].some((item) => !Number.isInteger(item) || item < 0 || item >= dimension)) {
      throw new RangeError(`Marked items must be in the range 0-${dimension - 1}.`);
    }
    const amplitudes = Array.from({ length: dimension }, (_, index) =>
      this.logical.state.amplitudes.get(BigInt(index)) ?? complex(0));
    for (let index = 0; index < dimension; index += 1) {
      if (marked.has(index)) amplitudes[index] = scale(amplitudes[index], -1);
    }
    const mean = amplitudes.reduce((total, amplitude) => add(total, amplitude), complex(0));
    const average = scale(mean, 1 / dimension);
    this.logical.state.amplitudes = new Map(
      amplitudes.map((amplitude, index) => [BigInt(index), add(scale(average, 2), scale(amplitude, -1))]),
    );
    return this.logical.state;
  }

  createToyPuzzleOracle(secret = 13) {
    const domainSize = 2 ** this.logical.demoQubits;
    if (!Number.isInteger(secret) || secret < 0 || secret >= domainSize) {
      throw new RangeError(`Toy oracle secret must be in the range 0-${domainSize - 1}.`);
    }
    return (candidate) => Number.isInteger(candidate) && candidate === secret;
  }
}

function decodeSyndromeLookup(defects, distance) {
  const remaining = defects.map((point) => ({ ...point }));
  const corrections = [];
  while (remaining.length > 1) {
    let best = { first: 0, second: 1, distance: Infinity };
    for (let first = 0; first < remaining.length; first += 1) {
      for (let second = first + 1; second < remaining.length; second += 1) {
        const distanceBetween = Math.abs(remaining[first].x - remaining[second].x)
          + Math.abs(remaining[first].y - remaining[second].y);
        if (distanceBetween < best.distance) best = { first, second, distance: distanceBetween };
      }
    }
    const [second] = remaining.splice(best.second, 1);
    const [first] = remaining.splice(best.first, 1);
    corrections.push({ from: first, to: second, decoder: 'nearest-pair lookup' });
  }
  if (remaining.length) {
    const defect = remaining[0];
    const boundary = defect.x <= defect.y
      ? { x: 0, y: defect.y }
      : { x: defect.x, y: 0 };
    corrections.push({
      from: defect,
      to: { x: Math.min(boundary.x, distance - 1), y: Math.min(boundary.y, distance - 1) },
      decoder: 'nearest-boundary lookup',
    });
  }
  return corrections;
}

export async function initFaultTolerantSim() {
  const status = document.getElementById('hall-status');
  if (!status) throw new Error('Fault-tolerant simulator requires #hall-status in the page.');
  status.textContent = 'FT SIM | Loading toy hardware profile...';
  await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const simulator = new FaultTolerantSimulator();
  const cycle = simulator.stabilizerMeasurementCycle();
  status.textContent = [
    `FT SIM | ${simulator.physical.modeledQubitCount.toLocaleString()} physical-qubit profile`,
    `${simulator.physical.demoSliceQubits}-qubit sparse demo | distance-${simulator.surfaceCode.distance} code`,
    `${simulator.logical.demoQubits}/${simulator.logical.advertisedCapacity} logical qubits | cycle ${cycle.cycle}`,
    'Illustrative model only; no hardware-level logical error guarantee.',
  ].join(' | ');
  return simulator;
}
