module qubit_core(input clk, input rst, output reg [127:0] coherence);
always @(posedge clk) coherence <= coherence + 1;
endmodule
