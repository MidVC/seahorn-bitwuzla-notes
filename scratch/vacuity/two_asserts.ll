; Plan 2.3: two assertions in a row. The first holds, the second does not
; (a = 7 is possible). Each assertion's checks start from a reset solver
; (only -inc keeps the vacuity check's formulas for the assertion check),
; so the second vacuity check must not see the first's negated
; consequent, which is unsat.
; EXPECT default => vacuity passed (sat); assertion passed (unsat); vacuity passed (sat); assertion failed (sat)
; EXPECT z3 => vacuity passed (sat); assertion passed (unsat); vacuity passed (sat); assertion failed (sat)
; EXPECT smt-z3 => vacuity passed (sat); assertion passed (unsat); vacuity passed (sat); assertion failed (sat)
; EXPECT smt-bw => vacuity passed (sat); assertion passed (unsat); vacuity passed (sat); assertion failed (sat)
target datalayout = "e-m:e-p:32:32-f64:32:64-f80:32-n8:16:32-S128"
target triple = "i386-pc-linux-gnu"

declare i32 @nd()
declare void @verifier.assert(i1)
declare void @seahorn.fail()

define i32 @main() {
entry:
  %n = call i32 @nd()
  %a = and i32 %n, 255
  %c1 = icmp ult i32 %a, 256
  call void @verifier.assert(i1 %c1)
  %c2 = icmp ne i32 %a, 7
  call void @verifier.assert(i1 %c2)
  br label %verifier.error

verifier.error:
  call void @seahorn.fail()
  ret i32 42
}
