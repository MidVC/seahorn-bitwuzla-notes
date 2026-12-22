; One trip updates either x or y. Reaching the error would require both.
target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx16.0.0"
declare void @seahorn.fail()
declare void @verifier.assume(i1)
declare i1 @nd_bool()
define i32 @main() {
entry:
  br label %head
head:
  %i = phi i32 [0, %entry], [%next, %a], [%next, %b]
  %x = phi i32 [0, %entry], [%x, %a], [1, %b]
  %y = phi i32 [0, %entry], [1, %a], [%y, %b]
  %next = add i32 %i, 1
  %first = icmp eq i32 %i, 0
  br i1 %first, label %choose, label %check
choose:
  %choice = call i1 @nd_bool()
  br i1 %choice, label %a, label %b
a:
  br label %head
b:
  br label %head
check:
  %one = icmp eq i32 %x, 1
  %two = icmp eq i32 %y, 1
  %bad = and i1 %one, %two
  call void @verifier.assume(i1 %bad)
  call void @seahorn.fail()
  br label %out
out:
  ret i32 0
}
