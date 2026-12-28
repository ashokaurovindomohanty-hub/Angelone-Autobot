from qiskit import QuantumCircuit
qc = QuantumCircuit(7)
qc.h(range(7))
print(qc.draw())
