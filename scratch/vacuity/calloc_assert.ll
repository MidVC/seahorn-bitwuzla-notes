; Plan 2.3, safe failure (U6): calloc's zeroed memory is a constant array.
; In the default memory model the vacuity check then has an equality of
; constant arrays, which Bitwuzla 0.9.1 answers unknown ("Equality over
; constant arrays not fully supported yet"; as test/opsem/calloc.01.ll):
; smt-bw must print "vacuity failed (unknown)", never "passed". With
; --horn-bv2-lambdas the memory is a lambda: Bitwuzla decides, and today's
; z3 vacuity solver (logic QF_ABV) answers unknown (seen 2026-11-27 on
; d9de616c; z3 alone, with no logic, answers sat on the dumped formula).
; "default" means no --horn-bv2-vacuity-solver. The assertion holds: p[0] is nd() if nd() > -1, else calloc's 0. (The
; block verifier.error, always reached, gives BMC its error location.)
; EXPECT default => vacuity passed (sat); assertion passed (unsat)
; EXPECT z3 => vacuity passed (sat); assertion passed (unsat)
; EXPECT smt-z3 => vacuity passed (sat); assertion passed (unsat)
; EXPECT smt-bw => vacuity failed (unknown)
; EXPECT --horn-bv2-lambdas default => vacuity failed (unknown)
; EXPECT --horn-bv2-lambdas z3 => vacuity failed (unknown)
; EXPECT --horn-bv2-lambdas smt-bw => vacuity passed (sat); assertion passed (unsat)
target datalayout = "e-m:e-p:32:32-f64:32:64-f80:32-n8:16:32-S128"
target triple = "i386-pc-linux-gnu"

declare noalias ptr @calloc(i32, i32)
declare i32 @nd()
declare void @verifier.assume(i1)
declare void @verifier.assert(i1)
declare void @seahorn.fail()
declare void @verifier.error()

define i32 @main() {
entry:
  %0 = call noalias ptr @calloc(i32 5, i32 4)
  %1 = call i32 @nd()
  %2 = icmp sgt i32 %1, -1
  br i1 %2, label %set, label %verifier.error

set:
  store i32 %1, ptr %0, align 4
  br label %verifier.error

verifier.error:
  %3 = load i32, ptr %0, align 4
  %4 = icmp sgt i32 %3, -1
  call void @verifier.assert(i1 %4)
  call void @seahorn.fail()
  ret i32 42
}
