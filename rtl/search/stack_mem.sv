module stack_mem 
import chess_pkg::*;
(
    input logic clk,

    input logic frame_we,
    input logic [5:0] frame_waddr,
    input frame_t frame_wdata,
    input logic [5:0] frame_raddr,
    output frame_t frame_rdata,

    input logic move_we,
    input logic [5:0] move_wply,
    input logic [7:0] move_widx,
    input move_t move_wdata,
    input logic [5:0] move_rply,
    input logic [7:0] move_ridx,
    output move_t move_rdata,

    input logic sc_we,
    input logic [7:0] sc_widx,
    input logic [5:0] sc_wdata,
    output logic [5:0] sc_rdata
);

frame_t frames [0:MAX_PLY-1];

always_ff @(posedge clk) begin
    if (frame_we) begin
        frames[frame_waddr] <= frame_wdata;
    end
    frame_rdata <= frames[frame_raddr];
end

move_t moves [0:(MAX_PLY*MAX_MOVES)-1];

always_ff @(posedge clk) begin
    if (move_we) begin
        moves[{move_wply,move_widx}] <= move_wdata;
    end
    move_rdata <= moves[{move_rply,move_ridx}];
end

logic [5:0] scores [0:(MAX_PLY*MAX_MOVES)-1];

always_ff @(posedge clk) begin
    if (sc_we) begin
        scores[{move_wply, sc_widx}] <= sc_wdata;
    end
    sc_rdata <= scores[{move_rply, move_ridx}];
end
endmodule 