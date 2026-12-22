; Plan 2.3: a vacuity check that takes time. The assertion is reached only
; when the two 16-bit halves of n are factors (> 1) of 1879167733 =
; 48541 * 38713, so the vacuity check is a factoring problem (about 0.25 s
; for Bitwuzla), and it is sat. The assertion holds on that path. Added
; 2026-12-01 after the planted bug "bitwuzla time limit in wrong unit" (a
; 60 ms limit) survived: every other vacuity check here takes under 60 ms.
; EXPECT default => vacuity passed (sat); assertion passed (unsat)
; EXPECT z3 => vacuity passed (sat); assertion passed (unsat)
; EXPECT smt-z3 => vacuity passed (sat); assertion passed (unsat)
; EXPECT smt-bw => vacuity passed (sat); assertion passed (unsat)
target datalayout = "e-m:e-p:32:32-f64:32:64-f80:32-n8:16:32-S128"
target triple = "i386-pc-linux-gnu"

declare i32 @nd()
declare void @verifier.assert(i1)
declare void @seahorn.fail()

define i32 @main() {
entry:
  %n = call i32 @nd()
  %lo = and i32 %n, 65535
  %hi = lshr i32 %n, 16
  %p = mul i32 %lo, %hi
  %is = icmp eq i32 %p, 1879167733
  %lo1 = icmp ugt i32 %lo, 1
  %hi1 = icmp ugt i32 %hi, 1
  %f1 = and i1 %is, %lo1
  %f = and i1 %f1, %hi1
  br i1 %f, label %found, label %done

found:
  %again = icmp eq i32 %p, 1879167733
  call void @verifier.assert(i1 %again)
  br label %verifier.error

done:
  ret i32 0

verifier.error:
  call void @seahorn.fail()
  ret i32 42
}
