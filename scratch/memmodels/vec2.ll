; Plan 2.1 (review): vector element operations on pointers. Under a struct
; memory model (--horn-bv2-widemem, -extra-widemem, -fatmem) opsem treats a
; pointer (a struct) as a bit-vector here, so extract-value of a
; bit-vector reaches the solver: smt-z3 exits with 'Not convertable to Z3',
; smt-bw must refuse it and answer unknown. Default model: sat.
target datalayout = "e-m:o-p:32:32-f64:32:64-f80:128-n8:16:32-S128"
target triple = "i386-apple-macosx10.13.0"

declare i32 @nd()
declare void @verifier.assume(i1)
declare void @verifier.assume.not(i1)
declare void @seahorn.fail()
declare void @verifier.error()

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
  %c = icmp ne i32 %r, %n
  call void @verifier.assume(i1 %c)
  br label %verifier.error

verifier.error:
  call void @seahorn.fail()
  ret i32 42
}
