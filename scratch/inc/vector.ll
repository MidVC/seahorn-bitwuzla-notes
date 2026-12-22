; A mixed-semantics exit reachable only through the assertion failure.
target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx16.0.0"
declare void @seahorn.fail()
declare void @verifier.assume(i1)
declare i1 @nd_bool()
declare <2 x i8> @llvm.umax.v2i8(<2 x i8>, <2 x i8>)
define i32 @main() {
entry:
  br label %loop
loop:
  %x = phi i32 [0, %entry], [%next, %loop]
  %next = add i32 %x, 1
  %again = call i1 @nd_bool()
  br i1 %again, label %loop, label %done
done:
  %v = call <2 x i8> @llvm.umax.v2i8(<2 x i8> <i8 7, i8 1>, <2 x i8> <i8 1, i8 7>)
  %c = bitcast <2 x i8> %v to i16
  %bad = icmp eq i16 %c, 1799
  call void @verifier.assume(i1 %bad)
  call void @seahorn.fail()
  br label %out
out:
  ret i32 0
}
