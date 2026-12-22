; Plan 2.3, safe failure (U6): scratch/memmodels/vec2.ll (vector element
; operations on pointers) with an assertion. Under a struct memory model
; (--horn-bv2-widemem) opsem puts an extract-value of a bit-vector into the
; loaded value, so into the assertion check (not the vacuity check), and
; neither encoder takes it. Seen 2026-11-27 on d9de616c: the z3 vacuity
; solver passes the vacuity check, then its marshal throws ("Not convertable
; to Z3: struct(...)") and seahorn exits 1. The Bitwuzla adapter refuses
; the assertion, so smt-bw must print "assertion failed (unknown)", never
; "passed", and go on. Default memory model: no struct, both decide (sat).
; EXPECT --horn-bv2-widemem z3 => vacuity passed (sat)
; EXPECT --horn-bv2-widemem smt-bw => vacuity passed (sat); assertion failed (unknown)
; EXPECT z3 => vacuity passed (sat); assertion failed (sat)
; EXPECT smt-bw => vacuity passed (sat); assertion failed (sat)
target datalayout = "e-m:o-p:32:32-f64:32:64-f80:128-n8:16:32-S128"
target triple = "i386-apple-macosx10.13.0"

declare i32 @nd()
declare void @verifier.assert(i1)
declare void @seahorn.fail()

define i32 @main() {
entry:
  %x = alloca i32, align 4
  %y = alloca i32, align 4
  %n = call i32 @nd()
  store i32 %n, ptr %x
  %v0 = insertelement <2 x ptr> <ptr null, ptr null>, ptr %x, i32 0
  %v1 = insertelement <2 x ptr> %v0, ptr %y, i32 1
  %p = extractelement <2 x ptr> %v1, i32 0
  %r = load i32, ptr %p, align 4
  %c = icmp eq i32 %r, %n
  br label %verifier.error

verifier.error:
  call void @verifier.assert(i1 %c)
  call void @seahorn.fail()
  ret i32 42
}
