; Assumption on n makes the failure branch impossible.
target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx16.0.0"
declare i8 @nd()
declare void @verifier.assume(i1)
declare void @seahorn.fail()

define i32 @main() {
entry:
  %n = call i8 @nd()
  %ok = icmp eq i8 %n, 0
  call void @verifier.assume(i1 %ok)
  br label %head
head:
  %never = icmp ne i8 %n, 0
  br i1 %never, label %fail, label %head
fail:
  call void @seahorn.fail()
  br label %ret
ret:
  ret i32 0
}
