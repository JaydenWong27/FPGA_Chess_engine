module search_fsm 
import chess_pkg::*;
# (
    parameter string PST_FILE = "pst_init.hex"
    ) (
    input logic clk,
    input logic rst_n,

// commands
    input logic start,
    input position_t root_pos,
    input logic [5:0] depth,
    output logic done,
    output move_t best_move,
    output score_t best_score,
    output logic [31:0] nodes,
    output logic [31:0] cycles,

// movegen

    output logic mg_start,
    output position_t mg_pos,
    input logic mg_move_valid,
    input move_t mg_move,
    input logic mg_done,

// eval

    output logic ev_start,
    output position_t ev_pos,
    input logic ev_done,
    input score_t ev_score,

// frame stack and move lists

    output logic frame_we,
    output logic [5:0] frame_waddr,
    output frame_t frame_wdata,
    output logic [5:0] frame_raddr,
    input frame_t frame_rdata,

    output logic move_we,
    output logic [5:0] move_wply,
    output logic [7:0] move_widx,
    output move_t move_wdata,
    output logic [5:0] move_rply,
    output logic [7:0] move_ridx,
    input move_t move_rdata,

    output logic sc_we,
    output logic [7:0] sc_widx,
    output logic [5:0] sc_wdata,
    input logic [5:0] sc_rdata
);

function automatic [5:0] lsb(input logic [63:0] x);
    logic [5:0] position_last_one;
    position_last_one = '0;
    for (int i = 63; i >= 0; i--) begin
        if(x[i] == 1'b1) begin
            position_last_one = i;
        end
    end
    return position_last_one;
endfunction

typedef enum logic [3:0] {
    IDLE,
    ROOT_EVAL,
    ROOT_WAIT,
    NODE,
    QS_STAND,
    GEN,
    NEXT,
    SCAN,
    PICK,
    FETCH,
    PUSH,
    RETURN,
    POP_WAIT,
    UPDATE,
    DONE
}  search_state_t;

search_state_t state;

frame_t cur;

logic [5:0] ply;
logic [5:0] root_depth;

logic [7:0] scan_j;
logic [5:0] best_sc;
logic [7:0] best_slot;

logic chk;

move_t killer1[0:MAX_PLY-1];
move_t killer2 [0:MAX_PLY-1];
logic is_k1, is_k2, front;
logic cur_quiet;

score_t result;

position_t child_pos;
square_t king_sq;
logic in_check;

make_move u_make (
    .pos(cur.pos),
    .move(cur.move),
    .new_pos(child_pos)
);

score_t delta;

eval_delta #(.PST_FILE(PST_FILE)) u_delta(
    .pos(cur.pos),
    .move(cur.move),
    .delta(delta)
);


assign king_sq = lsb(cur.pos.bb[BB_KINGS] & cur.pos.bb[BB_WHITE + cur.pos.state.stm]);

legality u_check (
    .pos(cur.pos),
    .sq(king_sq),
    .by(!cur.pos.state.stm),
    .attacked(in_check)
);

logic qs;
logic stand_cut;
logic tactical;
logic [7:0] total;
logic keep;
score_t stand;

logic [2:0] att_idx, vic_idx;
logic vic_found;
logic [2:0] victim;
logic [5:0] mvv;

always_comb begin
    att_idx = '0;
    vic_idx = '0;
    vic_found = 1'b0;
    for (int i = 0; i <= 5; i++) begin
        if (cur.pos.bb[i][mg_move.from_sq])
            att_idx = i;
        if (cur.pos.bb[i][mg_move.to_sq]) begin
            vic_idx = i;
            vic_found = 1'b1;
        end
    end

    if (mg_move.flags == FLAG_EN_PASSANT_CAPTURE)
        victim = 3'd1;
    else if (vic_found)
        victim = vic_idx + 3'd1;
    else   
        victim = 3'd0;

    mvv = {victim, 3'b000} + (6'd6 - att_idx);
end

assign stand = cur.pos.state.stm ? -cur.eval_w : cur.eval_w;
assign keep = mg_move_valid && (!qs || tactical || chk);
assign stand_cut = (!chk && stand >= cur.beta) || (ply == MAX_PLY - 1);
assign qs = (ply >= root_depth);
assign tactical = mg_move.flags[2] | mg_move.flags[3];
assign is_k1 = !qs && !tactical && (mg_move == killer1[ply]);
assign is_k2 = !qs && !tactical && (mg_move == killer2[ply]) && !is_k1;
assign front = tactical || is_k1 || is_k2;
assign cur_quiet = !(cur.move.flags[2] | cur.move.flags[3]);
assign total = cur.ncap + cur.nquiet;
assign mg_pos = cur.pos;
assign ev_pos = cur.pos;

assign mg_start = ((state == NODE) && !qs)
               || ((state == QS_STAND) && !stand_cut);
assign ev_start = (state == ROOT_EVAL);
assign done = state == DONE;
assign move_we = (state == GEN) && keep;
assign move_wply = ply;
assign move_widx = front ? cur.ncap : (8'd255 - cur.nquiet);
assign move_wdata = mg_move;
assign move_rply = ply;
assign frame_we = state == PUSH;
assign frame_waddr = ply;
assign frame_wdata = cur;
assign frame_raddr = ply - 1;

assign sc_we    = ((state == GEN) && keep && front)         
               || ((state == FETCH) && (cur.idx < cur.ncap));       
assign sc_widx  = (state == GEN) ? cur.ncap : best_slot;                    
assign sc_wdata = (state == GEN) ? (tactical ? mvv : (is_k1 ? 6'd2 : 6'd1)) : 6'd0;

score_t up_score;
score_t new_best;
score_t new_alpha;

logic cutoff;

always_comb begin
    up_score = -result;
    new_best = (up_score > cur.best) ? up_score : cur.best;
    new_alpha = (up_score > cur.alpha) ? up_score : cur.alpha;
    cutoff = (new_alpha >= cur.beta);
end

always_comb begin
    if (state == SCAN)
        move_ridx = scan_j;
    else if (state == PICK)
        move_ridx = best_slot;
    else
        move_ridx = 8'd255 - (cur.idx - cur.ncap);
end

always_ff @(posedge clk) begin
    if (!rst_n) begin
        state <= IDLE;
    end else begin
        case (state) 
            IDLE:  begin // waiting for search request, 
                if (start) begin
                    cur.pos <= root_pos;
                    cur.alpha <= -INF; 
                    cur.beta <= INF;
                    cur.best <= -INF;
                    cur.best_move <= '0;
                    cur.move <= '0;
                    cur.ncap <= '0;
                    cur.nquiet <= '0;
                    cur.idx <= '0;
                    cur.eval_w <= '0;
                    ply <= '0;
                    root_depth <= depth;
                    for (int i = 0; i < MAX_PLY; i++) begin
                        killer1[i] <= '0;
                        killer2[i] <= '0;
                    end
                    state <= ROOT_EVAL;
                end
            end

            ROOT_EVAL: begin
                state <= ROOT_WAIT;
            end

            ROOT_WAIT: begin
                if (ev_done) begin
                    cur.eval_w <= cur.pos.state.stm ? -ev_score : ev_score;
                    state <= NODE;
                end
            end

            NODE: begin 
                chk <= in_check;
                if (qs) begin
                    state <= QS_STAND;
                end else begin
                    state <= GEN;
                end
            end
            QS_STAND: begin
                if (stand_cut) begin
                    result <= stand;
                    state <= RETURN;
                end else begin
                    if (!chk) begin
                        cur.best <= stand;
                        if (stand > cur.alpha)
                            cur.alpha <= stand;
                    end
                    state <= GEN;
                end
            end
            GEN: begin
                if (keep) begin
                    if (front) cur.ncap   <= cur.ncap + 1;      // was: tactical  (see step 2)
                    else       cur.nquiet <= cur.nquiet + 1;
                end
                if (mg_done) begin
                    if (total == 0) begin
                        if (qs && !chk)
                            result <= cur.best;
                        else
                            result <= chk ? score_t'(-(MATE - ply)) : score_t'(DRAW);
                        state <= RETURN;
                    end else begin
                        cur.idx <= '0;
                        state <= NEXT;
                    end
                end
            end
            NEXT: begin
                if (cur.idx == total) begin
                    result <= cur.best;
                    state <= RETURN;
                end else if (cur.idx < cur.ncap) begin
                    scan_j <= '0;
                    best_sc <= '0;
                    best_slot <= '0;
                    state <= SCAN;
                end else begin
                    state <= FETCH;
                end
            end

            SCAN: begin
                if (scan_j != 0 && sc_rdata > best_sc) begin
                    best_sc <= sc_rdata;
                    best_slot <= scan_j - 1;
                end
                if (scan_j == cur.ncap)
                    state <= PICK;
                else begin
                    scan_j <= scan_j + 1;
                end
            end

            PICK: begin
                state <= FETCH;
            end

            FETCH: begin
                cur.move <= move_rdata;
                state <= PUSH;
            end

            PUSH: begin
                cur.pos <= child_pos;
                cur.alpha <= -cur.beta;
                cur.beta <= -cur.alpha;
                cur.best <= -INF;
                cur.best_move <= '0;
                cur.move <= '0;
                cur.ncap <= '0;
                cur.nquiet <= '0;
                cur.idx <= '0;
                cur.eval_w <= cur.eval_w + delta;
                ply <= ply + 1;
                state <= NODE;

            end

            RETURN: begin
                if (ply == 0) begin
                    best_move <= cur.best_move;
                    best_score <= result;
                    state <= DONE;
                end else begin
                    ply <= ply - 1;
                    state <= POP_WAIT;
                end
            end

            POP_WAIT: begin
                cur <= frame_rdata;
                state <= UPDATE;
            end

            UPDATE: begin
                if (up_score > cur.best) begin
                    cur.best <= up_score;
                    cur.best_move <= cur.move;
                end

                cur.alpha <= new_alpha;
                cur.idx <= cur.idx + 1;

                if (cutoff) begin
                    result <= new_best;
                    state <= RETURN;

                    if (!qs && cur_quiet && (cur.move != killer1[ply])) begin
                        killer2[ply] <= killer1[ply];
                        killer1[ply] <= cur.move;
                    end
                    
                end else begin
                    state <= NEXT;
                end
            end

            DONE: begin
                state <= IDLE;
            end

            default: state <= IDLE;
        endcase
    end
end

always_ff @(posedge clk) begin
    if (!rst_n) begin
        nodes <= '0;
        cycles <= '0;
    end else if (state == IDLE && start) begin
        nodes <= '0;
        cycles <= '0;
    end else if (state != IDLE && state != DONE) begin
        cycles <= cycles + 1;
        if (state == NODE) begin
             nodes <= nodes + 1;
        end
    end
end


endmodule