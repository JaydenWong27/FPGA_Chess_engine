module eval_delta 
import chess_pkg::*;
#(
    parameter string PST_FILE = "pst_init.hex"
) (

    input position_t pos,
    input move_t move,
    output score_t delta

);

logic signed [15:0] pst_rom [0:383];
initial $readmemh(PST_FILE, pst_rom);

// The PST reads happen outside contrib(), one assign per lookup (see pst_* below).
// With the read inside the function, Vivado gave all five calls one shared ROM address, so
// every lookup returned the same entry and quiet moves got delta = 0 on the board even though
// RTL simulation was correct. A function must not read a module-level memory.
function automatic logic [8:0] pst_addr(input logic black, input logic [2:0] idx, input square_t sq);
    return {idx, black ? (sq ^ 6'd56) : sq};
endfunction

function automatic score_t contrib(input logic black, input logic [2:0] idx, input logic signed [15:0] pst);
    int v;
    v = piece_value(idx + 1) + pst;
    return black ? score_t'(-v) : score_t'(v);
endfunction

logic us;
square_t frm, to;
logic [2:0] mover;
logic [2:0] victim;
logic [2:0] arrive;
logic is_ep, is_promo, is_castle, is_kside, has_victim;
square_t ep_sq, rook_from, rook_to;

always_comb begin
    us = pos.state.stm;
    frm = move.from_sq;
    to = move.to_sq;

    mover = '0;
    victim = '0;
    for (int i = 0; i <= 5; i++) begin
        if (pos.bb[i][frm]) mover = i;
        if (pos.bb[i][to]) victim = i;
    end

    is_ep = (move.flags == FLAG_EN_PASSANT_CAPTURE);
    is_promo = move.flags[FLAG_BIT_PROMO];
    is_castle = (move.flags == FLAG_CASTLE_KING_SIDE) || (move.flags == FLAG_CASTLE_QUEEN_SIDE);
    is_kside = (move.flags == FLAG_CASTLE_KING_SIDE);
    has_victim = move.flags[FLAG_BIT_CAPTURE] && !is_ep;

    arrive = is_promo ? (3'd1 + move.flags[1:0]) : mover;

    ep_sq = us? (to + 6'd8) : (to - 6'd8);
    rook_from = is_kside ? (frm + 6'd3) : (frm - 6'd4);
    rook_to = is_kside ? (frm + 6'd1) : (frm - 6'd1);
end

// One ROM read per lookup, each with its own address
logic signed [15:0] pst_from, pst_to, pst_victim, pst_ep, pst_rook_from, pst_rook_to;
assign pst_from      = pst_rom[pst_addr(us,  mover,  frm)];
assign pst_to        = pst_rom[pst_addr(us,  arrive, to)];
assign pst_victim    = pst_rom[pst_addr(!us, victim, to)];
assign pst_ep        = pst_rom[pst_addr(!us, 3'd0,   ep_sq)];
assign pst_rook_from = pst_rom[pst_addr(us,  3'd3,   rook_from)];
assign pst_rook_to   = pst_rom[pst_addr(us,  3'd3,   rook_to)];

always_comb begin
    int d;

    d = -contrib(us, mover, pst_from);

    d = d + contrib(us, arrive, pst_to);

    if (is_ep)
        d = d - contrib(!us, 3'd0, pst_ep);
    else if (has_victim)
        d = d - contrib(!us, victim, pst_victim);

    if (is_castle) begin
        d = d - contrib(us, 3'd3, pst_rook_from);
        d = d + contrib(us, 3'd3, pst_rook_to);
    end

    delta = score_t'(d);
end

endmodule