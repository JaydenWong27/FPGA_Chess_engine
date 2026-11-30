`timescale 1ns/1ps
module tb_eval_delta;
import chess_pkg::*;

position_t pos;
move_t move;
score_t delta;

eval_delta #(.PST_FILE("../../rtl/eval/pst_init.hex")) dut (
    .pos(pos),
    .move(move),
    .delta(delta)
);

initial begin
    int fd, n, checked, errors;
    string line;
    logic [527:0] p;
    logic [15:0] m, exp;

    fd = $fopen("../../vectors/eval/eval_delta.txt", "r");
    if (fd == 0) $fatal(1, "run gen_vectors.py first");

    while ($fgets(line, fd) != 0) begin
        if (line[0] == "#") continue;
        n = $sscanf(line, "%h %h %h", p, m, exp);
        if (n != 3) continue;

        pos = position_t'(p);
        move = move_t'(m);
        #1;

        checked++;
        if (delta !== exp) begin
            errors++;
            if (errorcs <= 10)
                $display("MISMATCH pos=%h move=%h got=%0d exp=%0d", p, m, delta, $signed(exp));
        end
    end
    $fclose(fd);

    $display("checked %0d moves, %0d errors", checked, errors);
    if (checked > 0 && errors == 0) $display("PASS");
    else                $display("FAIL");
    $finish;
end
endmodule