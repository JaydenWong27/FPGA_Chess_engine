.PHONY: compile elab run clean

SRCS = ../../rtl/common/chess_pkg.sv ../../rtl/eval/eval_delta.sv tb_eval_delta.sv

compile:
	xvlog -sv $(SRCS)

elab: compile
	xelab -timescale 1ns/1ps tb_eval_delta -s tb_eval_delta

run: elab
	xsim tb_eval_delta -R -log eval_delta.log

clean:
	rm -rf xsim.dir *.log *.jou *.pb *.wdb