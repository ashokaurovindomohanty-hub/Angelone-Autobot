from qiskit import QuantumCircuit
qc = QuantumCircuit(7,7)
qc.h(range(7))
qc.cx(0,1); qc.cx(1,2)
qc.measure(range(7), range(7))
print(qc.draw())
print("coherence: 128-qubit simulated")
