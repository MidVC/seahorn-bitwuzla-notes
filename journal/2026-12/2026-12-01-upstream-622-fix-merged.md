# Upstream fixed seahorn#622; #618's CI failed until our test followed

SeaHorn branch `bitwuzla-support`. 2026-12-01.

- [OBS 2026-12-01] After the push of `d620c4ba` (plan 2.1 to 2.3) to #618,
  the `bitwuzla` CI job failed on one unit test: `bitwuzla.encoding check`,
  `units_bitwuzla.cpp:1553`,
  `CHECK(own(mknary<BMUL>(ExprVector{x, y, z})) == EncodingVerdict::DIFFERENT)`.
  The other 54 test cases passed, the time-limit test that the Z3 bug can
  fail among them. The `test`, `lint`, `clang-format` and `licensing` jobs
  passed.
- [FACT] **The cause is upstream's fix of our bug report #622.** CI tests
  the PR merged with the current `dev18`, which had gained `84714fbb` (Arie
  Gurfinkel, 2026-11-29): "fix(expr): fold n-ary bvmul and bvxor in the z3
  and yices marshallers". Our test recorded the old behaviour (Z3's
  encoder kept two factors, so the formula check said DIFFERENT). Now Z3's
  encoding has all three factors, as Bitwuzla's does, and the check says
  SAME. The issue #622 is still open upstream.
- The same upstream batch has `5373d078`, "build the Yices backend with
  Yices >= 2.7" (our parked Yices 2.7.0 item), and sea-mlir fixes.
- **Done (local, not pushed):** merged `upstream/dev18` (`975486fc`, no
  conflicts), and changed the test to expect SAME for a three-factor bvmul
  and bvxor (`0547b859`). `units_bitwuzla`: 55 of 55 test cases.
- [OBS 2026-12-01] `verify_all.sh --clam` on `0547b859`: **VERIFY ALL:
  PASS**, every row
  (`~/builds/seahorn/results/verify-2026-12-01-1025-0547b859/`). The numbers
  are those of the run on `d620c4ba`, except units 12814 assertions (the
  bvxor check added) and the selfcheck core replay with 167 sat and 4
  unknown instead of 168 and 3 (replays under a 60 s limit; the row passes).
- **Pushed** to #618 on 2026-12-01 (`d620c4ba..8e83574b`), with the plan
  3.1 commit on top.
- The fuzzer still builds n-ary operators only for `BAND`, `BOR` and `BADD`
  (Z3's encoder used to drop the others' arguments). Now `BMUL` and `BXOR`
  could join it. Not done.
