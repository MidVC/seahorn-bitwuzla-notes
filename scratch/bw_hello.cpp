#include <bitwuzla/cpp/bitwuzla.h>
#include <iostream>
int main() {
  bitwuzla::TermManager tm;
  bitwuzla::Options options;
  options.set(bitwuzla::Option::PRODUCE_MODELS, true);
  bitwuzla::Bitwuzla solver(tm, options);
  const auto bv8 = tm.mk_bv_sort(8);
  const auto x = tm.mk_const(bv8, "x");
  const auto sum = tm.mk_term(bitwuzla::Kind::BV_ADD, {x, tm.mk_bv_one(bv8)});
  solver.assert_formula(tm.mk_term(bitwuzla::Kind::EQUAL, {sum, tm.mk_bv_zero(bv8)}));
  const auto result = solver.check_sat();
  std::cout << result << '\n';
  if (result != bitwuzla::Result::SAT) return 1;
  const auto value = solver.get_value(x).str();
  std::cout << "x = " << value << '\n';
  return value == "#b11111111" ? 0 : 1;
}
