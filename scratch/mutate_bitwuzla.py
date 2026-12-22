#!/usr/bin/env python3
# Mutation test of the Bitwuzla encoder and adapter: plant one plausible bug
# at a time, rebuild units_bitwuzla, and check that some unit test fails
# ("KILLED"). A mutant that every test accepts ("SURVIVED") is a gap in the
# tests. The sources are restored after each mutant and at the end (written
# anew, so the restored file is newer than the mutant's object file).
# Only the units_bitwuzla target is rebuilt; afterwards rebuild and install
# the whole tree.
# A build that fails because OneDrive timed out a write (ninja's own logs
# live in the build tree) is retried.
# Usage: python3 -I scratch/mutate_bitwuzla.py [BUILD [NAME-REGEX]]
#
# MUTATE_MODE=lit instead rebuilds and installs seahorn for each mutant and
# runs the opsem suite with smt-bw and the formula check
# (--horn-bw-check-encoding). KILLED means the check reported DIFFERENT for
# some formula. Use it on encoder mutants: the check compares formulas, so
# it cannot see a mutant of the adapter's answers. At the end the original
# seahorn is rebuilt and installed.
#
# MUTATE_MODE=timeout (plan 2.2) runs the mutants of the time limit's
# option plumbing (MUTANTS_BMC: BmcPass.cc, SolverBmc.hh, which
# units_bitwuzla does not link): it rebuilds and installs seahorn and runs
# scratch/check_timeout.py with QUICK=1; KILLED if it fails. The units mode
# skips those mutants.
#
# MUTATE_MODE=vacuity (plan 2.3) runs the mutants of the opsem vacuity
# solver (MUTANTS_VAC: BvOpSem2.cc, BvOpSem2Context.hh): it rebuilds and
# installs seahorn and runs scratch/run_vacuity.sh with QUICK=1 (opsem2's
# assertion tests with each vacuity solver, the default against the
# binary before the change, VAC_BASELINE, and the hand inputs), judged by
# check_vacuity.py; KILLED if it fails. The units mode skips those mutants.
#
# MUTATE_MODE=options (plan 3.1) runs the mutants of Bitwuzla's engine
# options (MUTANTS_OPT: --horn-bw-opt in BitwuzlaSolverImpl.cc): it rebuilds
# and installs seahorn and units_bitwuzla, runs the option test cases of
# units_bitwuzla, then scratch/run_options.sh with QUICK=1 (hand, refuse,
# clam) judged by check_options.py; KILLED if either fails. The units mode
# skips those mutants.
#
# MUTATE_MODE=localsearch (plan 3.2) runs the mutants of local search's
# budget (MUTANTS_LS, BitwuzlaSolverImpl.cc) the same way: the local-search,
# log and engine-option test cases of units_bitwuzla, then
# scratch/run_localsearch.sh hand judged by check_localsearch.py (QUICK=1);
# KILLED if either fails. The units mode skips those mutants.
#
# MUTATE_MODE=cores (plan 3.3) runs the mutants of cores of assertions
# (MUTANTS_CORES: Solver.hh, BitwuzlaSolverImpl.cc, SolverBmc.cc, BmcPass.cc)
# the same way: the cores, script-fuzzer and engine-option test cases of
# units_bitwuzla, then scratch/run_cores.sh hand judged by check_cores.py
# (QUICK=1); KILLED if either fails. The units mode skips those mutants.
#
# MUTATE_MODE=itp (plan 3.4) runs the mutants of interpolants (MUTANTS_ITP:
# Solver.hh, MarshalBitwuzla.{hh,cc}, BitwuzlaSolverImpl.{hh,cc}, VCGen.cc,
# SolverBmc.{hh,cc}, BmcPass.cc) the same way: the interpolant, decoder,
# cores and engine-option test cases of units_bitwuzla, then
# scratch/run_itp.sh hand judged by check_itp.py (QUICK=1); KILLED if either
# fails. The units mode skips those mutants.
#
# MUTATE_MODE=cnf (plan 3.5) runs the mutants of CNF and AIGER export
# (MUTANTS_CNF: BitblastFiles.cc, BmcPass.cc, SolverBmc.cc,
# BitwuzlaSolverImpl.cc) the same way: aiger_run.sh, the bit-blasted-file
# test cases of units_bitwuzla and of units_bitwuzla-aiger, then
# scratch/run_cnf.sh hand judged by check_cnf.py (QUICK=1); KILLED if any
# fails. The units mode skips those mutants.
#
# MUTATE_MODE=quant (plan 3.6) runs the mutants of models with quantifiers
# (MUTANTS_QUANT: BitwuzlaSolverImpl.cc): the whole of units_bitwuzla, then
# scratch/check_traces.py on the examples (every counterexample replayed
# natively, none a known limitation); KILLED if either fails. The units
# mode skips those mutants.
#
# MUTATE_MODE=bench (plan 4.1) runs the mutants of the benchmark scripts
# (MUTANTS_BENCH: bench_manifest.py, bench_run.py, run_bench.sh,
# bench_check.py) in a copy of the scripts, never in scratch/, and builds
# nothing: KILLED if the copy's manifest is not the fixed one, or verify_all's
# bench row fails on it (the smoke tasks rerun for a runner mutant; a checker
# mutant judges a run of the original scripts; then bench_controls.py). The
# units mode skips those mutants.
#
# MUTATE_MODE=random (plan 1.10, criterion N5) is the same, but runs
# scratch/random_programs.py (RANDOM_N programs, default 150, seed "mutant",
# smt-bw only, no formula check) instead: KILLED means some answer differs
# from the native truth, some harness does not reach the error, or seahorn
# gave no answer. It measures the native oracle alone, without Z3. Run
# random_programs.py with the same settings on the unmutated build first:
# it must pass, or every mutant would count as caught.
#
# The original sources are also saved under BUILD/mutation-backup/ while the
# run lasts. SIGTERM and SIGHUP restore them like Ctrl-C does; if the run is
# killed outright, the backup stays, and the next run refuses to start until
# it is restored (copy it back over seahorn/) and removed.
import os, re, shutil, signal, subprocess, sys, tempfile

URA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEA = os.path.join(URA, 'seahorn')
# -- build trees live outside OneDrive (scratch/build_seahorn.sh)
BUILDS = os.environ.get('SEAHORN_BUILDS',
                        os.path.expanduser('~/builds/seahorn'))
BUILD = os.path.join(BUILDS, sys.argv[1] if len(sys.argv) > 1 else 'build')
ONLY = sys.argv[2] if len(sys.argv) > 2 else ''
MODE = os.environ.get('MUTATE_MODE', 'units')
LIT = os.environ.get('LIT', os.path.expanduser('~/opt/venvs/lit/bin/lit'))
M = 'lib/seahorn/Smt/MarshalBitwuzla.cc'
S = 'lib/seahorn/Smt/BitwuzlaSolverImpl.cc'
E = 'lib/seahorn/Smt/EncodingCheck.cc'
B = 'lib/seahorn/Smt/BitwuzlaEncodingCheck.cc'
# -- models (plan 1.5)
MI = 'lib/seahorn/Smt/BitwuzlaModelImpl.cc'
SH = 'include/seahorn/Expr/Smt/BitwuzlaSolverImpl.hh'
MH = 'include/seahorn/Expr/Smt/BitwuzlaModelImpl.hh'
# -- SMT-LIB output (plan 1.8)
SL = 'lib/seahorn/Smt/BitwuzlaSmtLib.cc'
# -- plan 2.2 (the time limit)
Z3H = 'include/seahorn/Expr/Smt/Z3SolverImpl.hh'
SOLH = 'include/seahorn/Expr/Smt/Solver.hh'
BP = 'lib/seahorn/BmcPass.cc'
SBH = 'include/seahorn/SolverBmc.hh'
# -- plan 2.3 (the opsem vacuity solver)
BO = 'lib/seahorn/BvOpSem2.cc'
BOH = 'lib/seahorn/BvOpSem2Context.hh'
# -- plan 3.3 (cores of assertions)
SB = 'lib/seahorn/SolverBmc.cc'
# -- plan 3.4
MAH = 'include/seahorn/Expr/Smt/MarshalBitwuzla.hh'
VC = 'lib/seahorn/VCGen.cc'
VCH = 'include/seahorn/VCGen.hh'
# -- plan 3.5 (CNF and AIGER export)
BBH = 'include/seahorn/BitblastFiles.hh'
BBC = 'lib/seahorn/BitblastFiles.cc'
# -- plan 3.8 (incremental BMC)
BO2H = 'include/seahorn/BvOpSem2.hh'
CMDS = 'py/sea/commands.py'
SEAPY = 'py/seapy'
# -- (plan 3.8) the builds run niced on MUTATE_JOBS cores (default 3): the
# -- machine has 24 GB, and other runs may be going
MUTATE_JOBS = os.environ.get('MUTATE_JOBS', '3')
VAC_BASELINE = os.environ.get('VAC_BASELINE', os.path.join(BUILDS, 'results',
                                                           'vacuity-baseline-d9de616c'))


def kind(case, good, bad):
    """kindOf maps `case` to `bad` instead of `good`"""
    return (f'{case} -> {bad}', M, f'    case {case}:\n      return Kind::{good};',
            f'    case {case}:\n      return Kind::{bad};')


MUTANTS = [
    # -- operator mappings
    kind('BoolOpKind::AND', 'AND', 'OR'),
    kind('BoolOpKind::OR', 'OR', 'AND'),
    kind('BoolOpKind::XOR', 'XOR', 'IFF'),
    kind('BoolOpKind::IMPL', 'IMPLIES', 'OR'),
    kind('BoolOpKind::IFF', 'IFF', 'XOR'),
    kind('CompareOpKind::EQ', 'EQUAL', 'DISTINCT'),
    kind('CompareOpKind::NEQ', 'DISTINCT', 'EQUAL'),
    kind('BvOpKind::BREDAND', 'BV_REDAND', 'BV_REDOR'),
    kind('BvOpKind::BREDOR', 'BV_REDOR', 'BV_REDAND'),
    kind('BvOpKind::BAND', 'BV_AND', 'BV_OR'),
    kind('BvOpKind::BOR', 'BV_OR', 'BV_XOR'),
    kind('BvOpKind::BXOR', 'BV_XOR', 'BV_OR'),
    kind('BvOpKind::BNAND', 'BV_NAND', 'BV_NOR'),
    kind('BvOpKind::BNOR', 'BV_NOR', 'BV_NAND'),
    kind('BvOpKind::BXNOR', 'BV_XNOR', 'BV_XOR'),
    kind('BvOpKind::BADD', 'BV_ADD', 'BV_XOR'),
    kind('BvOpKind::BSUB', 'BV_SUB', 'BV_ADD'),
    kind('BvOpKind::BNEG', 'BV_NEG', 'BV_NOT'),
    kind('BvOpKind::BMUL', 'BV_MUL', 'BV_ADD'),
    kind('BvOpKind::BUDIV', 'BV_UDIV', 'BV_SDIV'),
    kind('BvOpKind::BSDIV', 'BV_SDIV', 'BV_UDIV'),
    kind('BvOpKind::BUREM', 'BV_UREM', 'BV_SREM'),
    kind('BvOpKind::BSREM', 'BV_SREM', 'BV_SMOD'),
    kind('BvOpKind::BSMOD', 'BV_SMOD', 'BV_SREM'),
    kind('BvOpKind::BSHL', 'BV_SHL', 'BV_SHR'),
    kind('BvOpKind::BLSHR', 'BV_SHR', 'BV_ASHR'),
    kind('BvOpKind::BASHR', 'BV_ASHR', 'BV_SHR'),
    kind('BvOpKind::BULT', 'BV_ULT', 'BV_ULE'),
    kind('BvOpKind::BSLT', 'BV_SLT', 'BV_ULT'),
    kind('BvOpKind::BULE', 'BV_ULE', 'BV_ULT'),
    kind('BvOpKind::BSLE', 'BV_SLE', 'BV_SLT'),
    kind('BvOpKind::BUGE', 'BV_UGE', 'BV_UGT'),
    kind('BvOpKind::BSGE', 'BV_SGE', 'BV_UGE'),
    kind('BvOpKind::BUGT', 'BV_UGT', 'BV_SGT'),
    kind('BvOpKind::BSGT', 'BV_SGT', 'BV_SGE'),
    kind('BvOpKind::BSEXT', 'BV_SIGN_EXTEND', 'BV_ZERO_EXTEND'),
    kind('BvOpKind::BZEXT', 'BV_ZERO_EXTEND', 'BV_SIGN_EXTEND'),
    kind('BvOpKind::BROTATE_LEFT', 'BV_ROLI', 'BV_RORI'),
    kind('BvOpKind::BROTATE_RIGHT', 'BV_RORI', 'BV_ROLI'),
    kind('BvOpKind::UADD_NO_OVERFLOW', 'BV_UADD_OVERFLOW', 'BV_SADD_OVERFLOW'),
    kind('BvOpKind::USUB_NO_UNDERFLOW', 'BV_USUB_OVERFLOW', 'BV_SSUB_OVERFLOW'),
    kind('BvOpKind::UMUL_NO_OVERFLOW', 'BV_UMUL_OVERFLOW', 'BV_SMUL_OVERFLOW'),
    # -- indices, extensions, n-ary operators
    ('extract indices swapped', M, '{bv::high(e), bv::low(e)}',
     '{bv::low(e), bv::high(e)}'),
    ('extension by the target width', M, '{out_width - in_width}',
     '{out_width}'),
    ('no identity extension', M,
     '      if (out_width == in_width)\n        return args[0];\n', ''),
    ('repeat/rotate index off by one', M, '{getTerm<unsigned>(e->arg(0))}',
     '{getTerm<unsigned>(e->arg(0)) + 1}'),
    ('no one-argument shortcut', M,
     '      if (args.size() == 1)\n        return args[0];\n', ''),
    ('concat reversed', M,
     '        return args[0];\n      return m_tm.mk_term(k, args);',
     '        return args[0];\n      if (k == Kind::BV_CONCAT)\n'
     '        return m_tm.mk_term(\n'
     '            k, std::vector<Term>(args.rbegin(), args.rend()));\n'
     '      return m_tm.mk_term(k, args);'),
    # -- numerals
    ('numeral truncated, not floored', M, 'mpz_fdiv_r_2exp(', 'mpz_tdiv_r_2exp('),
    ('numeral not reduced', M,
     'std::string snum = expr::mpz_class(r).to_string();',
     'std::string snum = num.to_string();'),
    ('numeral read in base 16', M, 'snum, 10)', 'snum, 16)'),
    # -- overflow predicates
    ('sadd/ssub overflow: sign of b', M,
     '{out, tm.mk_term(Kind::NOT, {neg(args[0])})}',
     '{out, tm.mk_term(Kind::NOT, {neg(args[1])})}'),
    ('sadd/ssub underflow: sign of b', M, '{out, neg(args[0])}',
     '{out, neg(args[1])}'),
    ('smul overflow: signs differ', M, 'Kind::EQUAL, {neg(args[0]),',
     'Kind::DISTINCT, {neg(args[0]),'),
    ('smul underflow: signs agree', M,
     'Kind::DISTINCT, {neg(args[0]), neg(args[1])}',
     'Kind::EQUAL, {neg(args[0]), neg(args[1])}'),
    ('overflow test not negated', M, 'return tm.mk_term(Kind::NOT, {out});',
     'return out;'),
    ('negative means <= 0', M, 'Kind::BV_SLT, {t, tm.mk_bv_zero',
     'Kind::BV_SLE, {t, tm.mk_bv_zero'),
    # -- argument counts and error conversion (added with the 2026-11-08 fixes)
    ('=>, <=>, =, distinct chained', M,
     '      if (args.size() != 2)\n        throw UnsupportedExpr(e, "expected two arguments");\n',
     ''),
    ('sort errors not converted', M,
     'throw UnsupportedExpr(s, "Bitwuzla rejects the sort: " + ex.msg());',
     'throw;'),
    # -- traversal
    ('numerals are not leaves', M, '  return e->arity() == 0 || isOpX<BIND>(e) ||',
     '  return e->arity() == 0 ||'),
    ('operator not checked first', M, '      kindOf(e);\n', ''),
    # -- the adapter
    ('failed add forgotten', S, '      m_unsupported = ex.what();',
     '      (void)ex.what();'),
    ('check ignores a failed add', S, '  if (!m_unsupported.empty()) {\n    LOG(',
     '  if (false) {\n    LOG('),
    ('failed add returns true', S, '  }\n  return false;\n}', '  }\n  return true;\n}'),
    ('reset keeps the failure', S, '  m_unsupported.clear();\n', ''),
    ('reset keeps the assertions', S,
     '  m_bzla.reset();\n  m_bzla = mkBitwuzla(m_tm, m_options);\n', ''),
    # -- (retargeted for step 1.5, which records the sat generation here)
    ('sat reported as unsat', S,
     '      m_sat_generation = m_generation;\n      return SolverResult::SAT;',
     '      m_sat_generation = m_generation;\n      return SolverResult::UNSAT;'),
    ('unsat reported as sat', S,
     '    case bitwuzla::Result::UNSAT:\n      return SolverResult::UNSAT;',
     '    case bitwuzla::Result::UNSAT:\n      return SolverResult::SAT;'),
    # -- the formula check (translation validation, 2026-11-10). Written by a
    # -- separate agent that had not seen the unit tests.
    ('check: undef counts as same', E, '} else if (r == Z3_L_FALSE) {', '} else if (r != Z3_L_TRUE) {'),
    ('check: bv width only at least', E, 'Z3_get_bv_sort_size(c, zs) == term_bv_width;', 'Z3_get_bv_sort_size(c, zs) >= term_bv_width;'),
    ('check: sort mismatch unchecked', E, '    return {V::DIFFERENT,\n            "the sorts differ: "', '    return {V::UNCHECKED,\n            "the sorts differ: "'),
    ('check: rhs name clash ignored', E, '  while (taken.count(rhs))\n    rhs += "_";\n', ''),
    ('check: duplicate names allowed', E, '    if (!names.insert(k.name).second)\n      return {V::UNCHECKED, "two constants are named " + k.name};', '    names.insert(k.name);'),
    ('check: rhs is first decl', E, 'Z3_mk_app(c, decls.back(), 0, nullptr)', 'Z3_mk_app(c, decls.front(), 0, nullptr)'),
    ('check: compare ze with itself', E, 'Z3_ast eqRaw = Z3_mk_eq(c, rhsConst, ze);', 'Z3_ast eqRaw = Z3_mk_eq(c, ze, ze);'),
    ('check: timeout in seconds', E, 'Z3_mk_string_symbol(c, "timeout"), timeout_ms);', 'Z3_mk_string_symbol(c, "timeout"), timeout_ms / 1000);'),
    ('check: gave up is unchecked', E, '    res = {V::UNDECIDED,\n           std::string("Z3 gave up: ")', '    res = {V::UNCHECKED,\n           std::string("Z3 gave up: ")'),
    ('check: undecided named unchecked', E, '  case EncodingVerdict::UNDECIDED:\n    return "UNDECIDED";', '  case EncodingVerdict::UNDECIDED:\n    return "UNCHECKED";'),
    ('check: no visited set', B, '      if (!seen.insert(u).second)\n        continue;', '      seen.insert(u);'),
    ('check: literals as constants', B, '      if (u.is_const()) {', '      if (u.is_const() || u.is_value()) {'),
    ('check: log truncates', S, 'std::ofstream log(CheckEncodingLog, std::ios::app);', 'std::ofstream log(CheckEncodingLog);'),
    ('check: not-encoded not logged', S, '    if (!CheckEncodingLog.empty())\n      logEncodingCheck("NOT-ENCODED", 0, ex.what());\n', ''),
    # -- second round, for the code changed after the review (same agent)
    ('check2: rotate-right missed', E, '    if (isOpX<BROTATE_LEFT>(x) || isOpX<BROTATE_RIGHT>(x))', '    if (isOpX<BROTATE_LEFT>(x))'),
    ('check2: notForZ3 skips first arg', E, '    for (unsigned i = 0, sz = x->arity(); i < sz; ++i)', '    for (unsigned i = 1, sz = x->arity(); i < sz; ++i)'),
    ('check2: rhs avoids only term names', E, '  while (taken.count(rhs))', '  while (names.count(rhs))'),
    ('check2: constNames skips last arg', E, '    for (unsigned i = 0; i < n; ++i)\n      todo.push_back(Z3_get_app_arg(c, app, i));', '    for (unsigned i = 0; i + 1 < n; ++i)\n      todo.push_back(Z3_get_app_arg(c, app, i));'),
    ('check2: asserts eq not differ', E, '    Z3_solver_assert(c, s, differ);', '    Z3_solver_assert(c, s, eq);'),
    ('check2: let prefix off by one', B, '  if (name.compare(0, 4, "_let") == 0)', '  if (name.compare(0, 3, "_let") == 0)'),
    ('check2: pipe allowed', B, "  if (name.find('|') != std::string::npos ||\n      name.find('\\\\') != std::string::npos)", "  if (name.find('\\\\') != std::string::npos)"),
    # -- models (plan 1.5, 2026-11-10). Written by a separate agent that had
    # -- not seen the unit tests or the scripts.
    ('model: add does not bump generation', S, 'bool bitwuzla_solver_impl::add(Expr exp) {\n  ++m_generation;\n  try {', 'bool bitwuzla_solver_impl::add(Expr exp) {\n  try {'),
    ('model: add bumps generation only on success', S, 'bool bitwuzla_solver_impl::add(Expr exp) {\n  ++m_generation;\n  try {\n    bitwuzla::Term t = m_marshal.encode_term(exp);\n    if (!CheckEncodingLog.empty())\n      checkEncoding(exp, t);\n    m_bzla->assert_formula(t);\n', 'bool bitwuzla_solver_impl::add(Expr exp) {\n  try {\n    bitwuzla::Term t = m_marshal.encode_term(exp);\n    if (!CheckEncodingLog.empty())\n      checkEncoding(exp, t);\n    m_bzla->assert_formula(t);\n    ++m_generation;\n'),
    ('model: check does not bump generation', S, 'SolverResult bitwuzla_solver_impl::check() {\n  ++m_generation;\n  if (!m_unsupported.empty()) {', 'SolverResult bitwuzla_solver_impl::check() {\n  if (!m_unsupported.empty()) {'),
    ('model: reset does not bump generation', S, 'void bitwuzla_solver_impl::reset() {\n  ++m_generation;\n', 'void bitwuzla_solver_impl::reset() {\n'),
    ('model: every check counts as sat', S, 'SolverResult bitwuzla_solver_impl::check() {\n  ++m_generation;\n', 'SolverResult bitwuzla_solver_impl::check() {\n  m_sat_generation = ++m_generation;\n'),
    ('model: sat check never recorded', S, '    case bitwuzla::Result::SAT:\n      m_sat_generation = m_generation;\n      return SolverResult::SAT;', '    case bitwuzla::Result::SAT:\n      return SolverResult::SAT;'),
    ('model: get_model logs but keeps generation', S, '           "no change since; this model has no values";\n    generation = 0;\n', '           "no change since; this model has no values";\n'),
    ('model: get_model passes a temporary owner', S, '  return std::make_shared<bitwuzla_model_impl>(m_self, generation);', '  return std::make_shared<bitwuzla_model_impl>(\n      std::make_shared<bitwuzla_solver_impl *>(this), generation);'),
    ('model: eval rejects only generation 0', S, '  if (generation != m_generation) {\n    ERR << "Bitwuzla adapter: a model was used after', '  if (generation == 0) {\n    ERR << "Bitwuzla adapter: a model was used after'),
    ('model: eval fallback returns the term', S, '    LOG("bitwuzla", WARN << "Bitwuzla model cannot evaluate: " << ex.what(););\n  }\n  return mk<NONDET>(e->efac());', '    LOG("bitwuzla", WARN << "Bitwuzla model cannot evaluate: " << ex.what(););\n  }\n  return e;'),
    ('model: print stale branch falls through', S, '           "or after a check that was not sat; it has no values";\n    return;\n', '           "or after a check that was not sat; it has no values";\n'),
    ('model: print without dedup', S, '    if (!seen.insert(e).second)\n      continue;\n', '    seen.insert(e);\n'),
    ('model: print sorted descending', S, 'return a.first < b.first;', 'return a.first > b.first;'),
    ('model: print walks only top level', S, '      continue;\n    }\n    todo.insert(todo.end(), e->args_begin(), e->args_end());\n  }', '      continue;\n    }\n  }'),
    ('model: reset keeps old assertions', S, '  m_unsupported.clear();\n  m_assertions.clear();\n}', '  m_unsupported.clear();\n}'),
    ('model: add does not record assertion', S, '    m_bzla->assert_formula(t);\n    m_assertions.push_back(exp);\n    return true;', '    m_bzla->assert_formula(t);\n    return true;'),
    ('model: decode Bool inverted', M, 'v.value<bool>() ? mk<TRUE>(efac) : mk<FALSE>(efac)', 'v.value<bool>() ? mk<FALSE>(efac) : mk<TRUE>(efac)'),
    ('model: decode bv string in base 2', M, 'v.value<std::string>(10)', 'v.value<std::string>(2)'),
    ('model: decode bv as signed', M, '    return bv::bvnum(expr::mpz_class(v.value<std::string>(10)), s.bv_size(),\n                     efac);', '    return bv::bvnum(\n        [&] {\n          expr::mpz_class n(v.value<std::string>(10));\n          if (n >> (s.bv_size() - 1))\n            return n - (expr::mpz_class(1UL) << s.bv_size());\n          return n;\n        }(),\n        s.bv_size(), efac);'),
    ('model: decode bv always width 64', M, 's.bv_size(),\n                     efac);', '64,\n                     efac);'),
    ('model: decode skips is_value check', M, '  if (!v.is_value())\n    return Expr();\n  Sort s = v.sort();\n  if (s.is_bool())', '  Sort s = v.sort();\n  if (s.is_bool())'),
    ('model: dead solver eval returns the term', MI, '"it has no values";\n  return mk<NONDET>(e->efac());', '"it has no values";\n  return e;'),
    ('model: eval does not check lock()', MI, '  if (auto solver = m_solver.lock())\n    return (*solver)->eval_in_model(e, m_generation);', '  auto solver = m_solver.lock();\n  return (*solver)->eval_in_model(e, m_generation);'),
    ('model: print uses solver current generation', MI, '(*solver)->print_model(o, m_generation);', '(*solver)->print_model(o, (*solver)->m_generation);'),
    ('model: eval without complete returns the term', MI, 'Expr bitwuzla_model_impl::eval(Expr e, bool /*complete*/) {\n', 'Expr bitwuzla_model_impl::eval(Expr e, bool complete) {\n  if (!complete)\n    return e;\n'),
    # -- plan 1.6 (arrays): written by a separate agent that saw the code
    # -- and the spec, not the tests
    # ---- encode_sort: array sorts
    ('arrays: sort index and element swapped', M,
     '    return m_tm.mk_array_sort(encode_sort(sort::arrayIndexTy(s)),\n'
     '                              encode_sort(sort::arrayValTy(s)));\n',
     '    return m_tm.mk_array_sort(encode_sort(sort::arrayValTy(s)),\n'
     '                              encode_sort(sort::arrayIndexTy(s)));\n'),
    ('arrays: sort guard checks only the index', M,
     '    if (!isOpX<BVSORT>(sort::arrayIndexTy(s)) ||\n'
     '        !isOpX<BVSORT>(sort::arrayValTy(s)))\n',
     '    if (!isOpX<BVSORT>(sort::arrayIndexTy(s)))\n'),

    # ---- kindOf: ArrayOp cases
    ('arrays: select encoded as store', M,
     '      return Kind::ARRAY_SELECT;\n',
     '      return Kind::ARRAY_STORE;\n'),
    ('arrays: const-array falls into the rejected default', M,
     '    case ArrayOpKind::CONST_ARRAY:\n'
     '      return Kind::CONST_ARRAY;\n'
     '    default:\n',
     '    case ArrayOpKind::CONST_ARRAY:\n'
     '    default:\n'),

    # ---- termArgs: const-array
    ('arrays: const-array sort argument treated as a term', M,
     '  if (isOpX<BREPEAT>(e) || isOpX<BROTATE_LEFT>(e) || isOpX<BROTATE_RIGHT>(e) ||\n'
     '      isOpX<CONST_ARRAY>(e))\n',
     '  if (isOpX<BREPEAT>(e) || isOpX<BROTATE_LEFT>(e) || isOpX<BROTATE_RIGHT>(e))\n'),

    # ---- mkNode: CONST_ARRAY
    ('arrays: const-array sort read from the value argument', M,
     '      Sort index = encode_sort(e->arg(0));\n',
     '      Sort index = encode_sort(e->arg(1));\n'),
    ('arrays: const-array element sort taken from the index', M,
     '      return m_tm.mk_const_array(m_tm.mk_array_sort(index, args[0].sort()),\n',
     '      return m_tm.mk_const_array(m_tm.mk_array_sort(index, index),\n'),
    ('arrays: const-array accepts a non-bit-vector value', M,
     '      if (!index.is_bv() || !args.at(0).sort().is_bv())\n',
     '      if (!index.is_bv())\n'),
    ('arrays: const-array accepts a non-bit-vector index', M,
     '      if (!index.is_bv() || !args.at(0).sort().is_bv())\n',
     '      if (!args.at(0).sort().is_bv())\n'),

    # ---- decodeArray
    ('arrays: decoded stores in reverse order', M,
     '  for (auto it = stores.rbegin(); it != stores.rend(); ++it) {\n',
     '  for (auto it = stores.begin(); it != stores.end(); ++it) {\n'),
    ('arrays: decode drops the outermost store', M,
     '  for (auto it = stores.rbegin(); it != stores.rend(); ++it) {\n'
     '    Expr i = decode_bitwuzla_value((*it)[1], efac);\n'
     '    Expr x = decode_bitwuzla_value((*it)[2], efac);\n',
     '  for (size_t j = stores.size(); j > 1; --j) {\n'
     '    Expr i = decode_bitwuzla_value(stores[j - 1][1], efac);\n'
     '    Expr x = decode_bitwuzla_value(stores[j - 1][2], efac);\n'),
    ('arrays: decoded store index and element swapped', M,
     '    Expr i = decode_bitwuzla_value((*it)[1], efac);\n'
     '    Expr x = decode_bitwuzla_value((*it)[2], efac);\n',
     '    Expr i = decode_bitwuzla_value((*it)[2], efac);\n'
     '    Expr x = decode_bitwuzla_value((*it)[1], efac);\n'),
    ('arrays: default read from the outer array, not the base', M,
     '  Expr dflt = decode_bitwuzla_value(base[0], efac);\n',
     '  Expr dflt = decode_bitwuzla_value(v[0], efac);\n'),
    ('arrays: decoded index sort taken from the element sort', M,
     '  Sort index = v.sort().array_index();\n',
     '  Sort index = v.sort().array_element();\n'),
    ('arrays: decode checks the outer term for the constant base', M,
     '  if (base.kind() != Kind::CONST_ARRAY || !index.is_bv())\n',
     '  if (v.kind() != Kind::CONST_ARRAY || !index.is_bv())\n'),

    # ---- decode_bitwuzla_value: array branch
    ('arrays: array values must pass is_value first', M,
     '  if (v.sort().is_array())\n'
     '    return decodeArray(v, efac);\n'
     '  if (!v.is_value())\n'
     '    return Expr();\n',
     '  if (!v.is_value())\n'
     '    return Expr();\n'
     '  if (v.sort().is_array())\n'
     '    return decodeArray(v, efac);\n'),

    # ---- hasArrayEquality and its use in eval_in_model
    ('arrays: model guard inspects only the top term', S,
     '        u[0].sort().is_array())\n'
     '      return true;\n'
     '    for (const bitwuzla::Term &ch : u.children())\n'
     '      todo.push_back(ch);\n',
     '        u[0].sort().is_array())\n'
     '      return true;\n'),
    ('arrays: model guard misses disequalities', S,
     '    if ((u.kind() == bitwuzla::Kind::EQUAL ||\n'
     '         u.kind() == bitwuzla::Kind::DISTINCT) &&\n'
     '        u[0].sort().is_array())\n',
     '    if (u.kind() == bitwuzla::Kind::EQUAL && u[0].sort().is_array())\n'),
    ('arrays: model guard stops at the first equality', S,
     '    if ((u.kind() == bitwuzla::Kind::EQUAL ||\n'
     '         u.kind() == bitwuzla::Kind::DISTINCT) &&\n'
     '        u[0].sort().is_array())\n'
     '      return true;\n',
     '    if (u.kind() == bitwuzla::Kind::EQUAL ||\n'
     '        u.kind() == bitwuzla::Kind::DISTINCT)\n'
     '      return u[0].sort().is_array();\n'),
    ('arrays: model guard checks the sort of the equality itself', S,
     '        u[0].sort().is_array())\n',
     '        u.sort().is_array())\n'),
    ('arrays: model guard groups the condition wrongly', S,
     '    if ((u.kind() == bitwuzla::Kind::EQUAL ||\n'
     '         u.kind() == bitwuzla::Kind::DISTINCT) &&\n'
     '        u[0].sort().is_array())\n',
     '    if (u.kind() == bitwuzla::Kind::EQUAL ||\n'
     '        (u.kind() == bitwuzla::Kind::DISTINCT && u[0].sort().is_array()))\n'),
    ('arrays: model guard applied only to Bool terms', S,
     '    if (hasArrayEquality(t)) {\n',
     '    if (t.sort().is_bool() && hasArrayEquality(t)) {\n'),

    # ---- eval_in_model: MK_STRUCT
    ('arrays: struct repeats its first field', S,
     '      fields.push_back(eval_in_model(*it, generation));\n',
     '      fields.push_back(eval_in_model(e->arg(0), generation));\n'),
    ('arrays: struct fields left unevaluated', S,
     '      fields.push_back(eval_in_model(*it, generation));\n',
     '      fields.push_back(*it);\n'),
    ('arrays: struct evaluated before the stale-model check', S,
     '  if (generation != m_generation) {\n'
     '    ERR << "Bitwuzla adapter: a model was used after the solver changed, or "\n'
     '           "after a check that was not sat; it has no values";\n'
     '    return mk<NONDET>(e->efac());\n'
     '  }\n'
     '  // -- a struct, field by field, as Z3\'s model does (Z3.hh:399-405). Formulas\n'
     '  // -- have no structs, but with --horn-bv2-extra-widemem SeaHorn asks for\n'
     '  // -- registers that are structs of terms: pointers and memories.\n'
     '  if (isOpX<MK_STRUCT>(e)) {\n'
     '    ExprVector fields;\n'
     '    for (auto it = e->args_begin(), end = e->args_end(); it != end; ++it)\n'
     '      fields.push_back(eval_in_model(*it, generation));\n'
     '    return strct::mk(fields);\n'
     '  }\n',
     '  // -- a struct, field by field, as Z3\'s model does (Z3.hh:399-405). Formulas\n'
     '  // -- have no structs, but with --horn-bv2-extra-widemem SeaHorn asks for\n'
     '  // -- registers that are structs of terms: pointers and memories.\n'
     '  if (isOpX<MK_STRUCT>(e)) {\n'
     '    ExprVector fields;\n'
     '    for (auto it = e->args_begin(), end = e->args_end(); it != end; ++it)\n'
     '      fields.push_back(eval_in_model(*it, generation));\n'
     '    return strct::mk(fields);\n'
     '  }\n'
     '  if (generation != m_generation) {\n'
     '    ERR << "Bitwuzla adapter: a model was used after the solver changed, or "\n'
     '           "after a check that was not sat; it has no values";\n'
     '    return mk<NONDET>(e->efac());\n'
     '  }\n'),

    # ---- EncodingCheck.cc: index_width
    ('arrays: Z3 array sort index and element swapped', E,
     '      s = index ? Z3_mk_array_sort(c, index, s) : nullptr;\n',
     '      s = index ? Z3_mk_array_sort(c, s, index) : nullptr;\n'),
    ('arrays: Z3 index width taken from the element width', E,
     '      Z3_sort index = Z3_mk_bv_sort(c, k.index_width);\n',
     '      Z3_sort index = Z3_mk_bv_sort(c, k.bv_width);\n'),

    # ---- BitwuzlaEncodingCheck.cc: index_width
    ('arrays: check records element and index widths swapped', B,
     '        consts.push_back({name->get(), w, index});\n',
     '        consts.push_back({name->get(), index, w});\n'),
    ('arrays: check takes the width of the whole array sort', B,
     '          s = s.array_element();\n'
     '        }\n',
     '        }\n'),
    ('arrays: check uses the index sort as the element sort', B,
     '          s = s.array_element();\n',
     '          s = s.array_index();\n'),
    # -- plan 1.6, the code changed after the review: by the same separate
    # -- agent, which still had not seen the tests
    # ---- hasArrayEquality: the width test
    ('arrays2: width test includes the limit', S,
     '      if (!index.is_bv() || index.bv_size() < width)\n',
     '      if (!index.is_bv() || index.bv_size() <= width)\n'),
    ('arrays2: width test reversed', S,
     '      if (!index.is_bv() || index.bv_size() < width)\n',
     '      if (!index.is_bv() || index.bv_size() > width)\n'),
    ('arrays2: non-bit-vector index not flagged', S,
     '      if (!index.is_bv() || index.bv_size() < width)\n',
     '      if (index.is_bv() && index.bv_size() < width)\n'),
    ('arrays2: wide index limit in bytes, not bits', S,
     'static const uint64_t WIDE_INDEX = 32;\n',
     'static const uint64_t WIDE_INDEX = 4;\n'),
    ('arrays2: guards miss disequalities', S,
     '    if ((u.kind() == bitwuzla::Kind::EQUAL ||\n'
     '         u.kind() == bitwuzla::Kind::DISTINCT) &&\n'
     '        u[0].sort().is_array()) {\n',
     '    if (u.kind() == bitwuzla::Kind::EQUAL && u[0].sort().is_array()) {\n'),

    # ---- add(): the assertion scan
    ('arrays2: assertion scan runs only once the flag is set', S,
     '    if (!m_narrow_array_eq &&\n'
     '        hasArrayEquality(t, m_scanned_assertions, WIDE_INDEX)) {\n',
     '    if (m_narrow_array_eq &&\n'
     '        hasArrayEquality(t, m_scanned_assertions, WIDE_INDEX)) {\n'),

    # ---- reset()
    ('arrays2: reset keeps the flag', S,
     '  m_narrow_array_eq = false;\n'
     '  m_scanned_assertions.clear();\n',
     '  m_scanned_assertions.clear();\n'),
    ('arrays2: reset keeps the scanned set', S,
     '  m_narrow_array_eq = false;\n'
     '  m_scanned_assertions.clear();\n',
     '  m_narrow_array_eq = false;\n'),

    # ---- eval_in_model: the flag and the term guard
    ('arrays2: flag checked before the struct branch', S,
     '  if (isOpX<MK_STRUCT>(e)) {\n'
     '    ExprVector fields;\n'
     '    for (auto it = e->args_begin(), end = e->args_end(); it != end; ++it)\n'
     '      fields.push_back(eval_in_model(*it, generation));\n'
     '    return strct::mk(fields);\n'
     '  }\n'
     '  if (m_narrow_array_eq) {\n'
     '    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assertion has "\n'
     '                            "an equality between arrays with narrow indices";);\n'
     '    return mk<NONDET>(e->efac());\n'
     '  }\n',
     '  if (m_narrow_array_eq) {\n'
     '    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assertion has "\n'
     '                            "an equality between arrays with narrow indices";);\n'
     '    return mk<NONDET>(e->efac());\n'
     '  }\n'
     '  if (isOpX<MK_STRUCT>(e)) {\n'
     '    ExprVector fields;\n'
     '    for (auto it = e->args_begin(), end = e->args_end(); it != end; ++it)\n'
     '      fields.push_back(eval_in_model(*it, generation));\n'
     '    return strct::mk(fields);\n'
     '  }\n'),
    ('arrays2: term guard only refuses narrow indices', S,
     '    if (hasArrayEquality(t, seen, std::numeric_limits<uint64_t>::max())) {\n',
     '    if (hasArrayEquality(t, seen, WIDE_INDEX)) {\n'),
    ('arrays2: term guard shares the assertions\' scanned set', S,
     '    if (hasArrayEquality(t, seen, std::numeric_limits<uint64_t>::max())) {\n',
     '    if (hasArrayEquality(t, m_scanned_assertions,\n'
     '                         std::numeric_limits<uint64_t>::max())) {\n'),

    # ---- mkNode CONST_ARRAY: the domain check
    ('arrays2: const-array domain test reads the value argument', M,
     '      if (!isOpX<BVSORT>(e->arg(0)) || !args.at(0).sort().is_bv())\n',
     '      if (!isOpX<BVSORT>(e->arg(1)) || !args.at(0).sort().is_bv())\n'),
    ('arrays2: const-array value check dropped', M,
     '      if (!isOpX<BVSORT>(e->arg(0)) || !args.at(0).sort().is_bv())\n',
     '      if (!isOpX<BVSORT>(e->arg(0)))\n'),
    ('arrays2: const-array domain check dropped', M,
     '      if (!isOpX<BVSORT>(e->arg(0)) || !args.at(0).sort().is_bv())\n',
     '      if (!args.at(0).sort().is_bv())\n'),
    ('arrays2: const-array sort encoded before the domain check', M,
     '      if (!isOpX<BVSORT>(e->arg(0)) || !args.at(0).sort().is_bv())\n'
     '        throw UnsupportedExpr(e, "only arrays from bit-vectors to bit-vectors "\n'
     '                                 "are supported by Bitwuzla adapter");\n'
     '      Sort index = encode_sort(e->arg(0));\n',
     '      Sort index = encode_sort(e->arg(0));\n'
     '      if (!isOpX<BVSORT>(e->arg(0)) || !args.at(0).sort().is_bv())\n'
     '        throw UnsupportedExpr(e, "only arrays from bit-vectors to bit-vectors "\n'
     '                                 "are supported by Bitwuzla adapter");\n'),
    # -- plan 1.7 (lambdas and binders): by a separate agent that saw the
    # -- code and the spec, not the tests
    # ---------------------------------------------------------------- encoder
    # mkBoundVar: index counted from the first variable of the binder
    ('lambdas: de Bruijn index from the first variable', M,
     '      Term v = it->vars[k - 1 - rest];',
     '      Term v = it->vars[rest];'),
    # mkBoundVar: fv off by one, so bvar(0) counts as closed and is cached
    # globally (a variable leaks into the next binder)
    ('lambdas: bound variable fv off by one', M,
     '      return {v, bind::bvarId(e) + 1};',
     '      return {v, bind::bvarId(e)};'),
    # mkBoundVar: sort check only tells bit-vectors from Bool, not widths
    ('lambdas: bound variable sort check ignores width', M,
     '      if (v.sort() != declared)',
     '      if (v.sort().is_bv() != declared.is_bv())'),
    # lookup: open terms of enclosing binders are reused under an inner
    # binder, where the same de Bruijn index means another variable
    ('lambdas: lookup searches every scope', M,
     '  if (!m_scopes.empty()) {\n'
     '    auto jt = m_scopes.back().cache.find(e);\n'
     '    if (jt != m_scopes.back().cache.end()) {\n'
     '      out = jt->second;\n'
     '      return true;\n'
     '    }\n'
     '  }\n'
     '  return false;',
     '  for (auto s = m_scopes.rbegin(); s != m_scopes.rend(); ++s) {\n'
     '    auto jt = s->cache.find(e);\n'
     '    if (jt != s->cache.end()) {\n'
     '      out = jt->second;\n'
     '      return true;\n'
     '    }\n'
     '  }\n'
     '  return false;'),
    # encode_term: a node's fv is its last argument's, so (= bvar0 5) is
    # taken for closed and cached globally
    ('lambdas: node fv from the last argument only', M,
     '        fv = std::max(fv, enc.fv);',
     '        fv = enc.fv;'),
    # leaveBinder: off by one, a binder that uses only the enclosing binder's
    # last variable is taken for closed and cached globally
    ('lambdas: binder fv off by one', M,
     '  return {res, body.fv > bound ? body.fv - bound : 0};',
     '  return {res, body.fv > bound + 1 ? body.fv - bound : 0};'),
    # leaveBinder: the scope is never popped
    ('lambdas: binder scope not popped', M,
     '  unsigned bound = args.size();\n  m_scopes.pop_back();\n',
     '  unsigned bound = args.size();\n'),
    # encode_term: scopes stay after an exception inside a binder
    ('lambdas: scopes kept after an exception', M,
     '    m_scopes.clear();\n    throw;',
     '    throw;'),
    # leaveBinder: exists encoded as forall
    ('lambdas: exists encoded as forall', M,
     '                              : Kind::EXISTS;',
     '                              : Kind::FORALL;'),
    # enterBinder: array-sorted bound variables accepted
    ('lambdas: binder accepts array variables', M,
     '    if (!s.is_bv() && !s.is_bool())',
     '    if (!s.is_bv() && !s.is_bool() && !s.is_array())'),
    # mkApp: arguments of APPLY in reverse order
    ('lambdas: APPLY arguments reversed', M,
     '    v.insert(v.end(), args.begin(), args.end());',
     '    v.insert(v.end(), args.rbegin(), args.rend());'),
    # mkStore: the store condition uses distinct
    ('lambdas: store condition uses distinct', M,
     'm_tm.mk_term(Kind::EQUAL, {x, i})',
     'm_tm.mk_term(Kind::DISTINCT, {x, i})'),
    # mkStore: the else branch reads the old function at the stored index
    ('lambdas: store reads old value at the stored index', M,
     'v, mkApp(e, a, {x})});',
     'v, mkApp(e, a, {i})});'),
    # mkEq: != with a function loses its NOT
    ('lambdas: pointwise distinct without NOT', M,
     '  return k == Kind::DISTINCT ? m_tm.mk_term(Kind::NOT, {all}) : all;',
     '  return all;'),
    # mkIte: branches swapped inside the lambda
    ('lambdas: ite over functions swaps branches', M,
     '  Term body = m_tm.mk_term(Kind::ITE, {c, mkApp(e, t, vars), mkApp(e, f, vars)});',
     '  Term body = m_tm.mk_term(Kind::ITE, {c, mkApp(e, f, vars), mkApp(e, t, vars)});'),
    # freshVar: the counter is not increased, so names repeat
    ('lambdas: fresh variable names repeat', M,
     '  return m_tm.mk_var(s, name + "!" + std::to_string(++m_num_vars));',
     '  return m_tm.mk_var(s, name + "!" + std::to_string(m_num_vars));'),
    # ----------------------------------------------------------------- solver
    ('lambdas: quantified flag never set', S,
     '    if (!m_quantified && hasQuantifier(t, m_scanned_quantifiers)) {\n'
     '      m_quantified = true;\n',
     '    if (!m_quantified && hasQuantifier(t, m_scanned_quantifiers)) {\n'),
    ('lambdas: quantified flag not cleared on reset', S,
     '  m_quantified = false;\n  m_scanned_quantifiers.clear();',
     '  m_scanned_quantifiers.clear();'),
    # reset keeps the terms already scanned: the same quantified assertion
    # added again after reset is not scanned, so the flag stays false
    ('lambdas: scanned quantifier terms kept on reset', S,
     '  m_quantified = false;\n  m_scanned_quantifiers.clear();',
     '  m_quantified = false;'),
    # eval_in_model: the term guard looks only at the top node
    ('lambdas: term guard checks only the top node', S,
     '    std::unordered_set<bitwuzla::Term> qseen;\n'
     '    if (hasQuantifier(t, qseen)) {',
     '    if (t.kind() == bitwuzla::Kind::FORALL ||\n'
     '        t.kind() == bitwuzla::Kind::EXISTS) {'),
    # constructor: a time limit is never applied (only "0" is set)
    ('lambdas: time limit never applied', S,
     '  if (time_limit_ms != 0)',
     '  if (time_limit_ms == 0)'),
    ('lambdas: quantified flag starts true', SH,
     '  bool m_quantified = false;',
     '  bool m_quantified = true;'),
    # ---------------------------------------------------------- formula check
    # _bwc: compares 5 characters, so only the exact name _bwc is refused
    ('lambdas: _bwc prefix check only exact name', B,
     '  if (name.compare(0, 4, "_bwc") == 0)',
     '  if (name.compare(0, 5, "_bwc") == 0)'),
    # free-variable check looks in the wrong set (v is always in vars), so it
    # never fires
    ('lambdas: free-variable check never fires', B,
     '      if (!bound.count(v))',
     '      if (!vars.count(v))'),
    # the binders flag is never set: terms with binders are printed by
    # Bitwuzla's own printer (wrong let scopes, no pointwise (= a b)) and
    # checked without the quantified flag
    ('lambdas: binders flag never set', B,
     '      if (isBinder(u)) {\n        binders = true;\n',
     '      if (isBinder(u)) {\n'),
    # name clash: a set count is never above 1
    ('lambdas: name clash check never fires', B,
     '      if (varNames.count(k.name))',
     '      if (varNames.count(k.name) > 1)'),
    # quantified flag dropped: falls back to the default false
    ('lambdas: quantified flag not passed to Z3 check', B,
     '                                 timeout_ms, quantified);',
     '                                 timeout_ms);'),
    # pointwise: any variable accepted as argument, so forall x y.
    # a(x,y) = b(y,x) prints as (= a b)
    ('lambdas: pointwise accepts mismatched variables', B,
     '          if (side[i] != u[i - 1])',
     '          if (!side[i].is_variable())'),
    # pointwise: exists x. a(x) = b(x) printed as (= a b)
    ('lambdas: pointwise accepts exists', B,
     '    if (u.kind() != bitwuzla::Kind::FORALL)\n      return false;',
     '    if (u.kind() != bitwuzla::Kind::FORALL &&\n'
     '        u.kind() != bitwuzla::Kind::EXISTS)\n      return false;'),
    # lets nested parents first, so a let refers to names defined inside it
    ('lambdas: lets in reverse order', B,
     '    lets += "(let ((" + kname + " " + os.str() + ")) ";',
     '    lets = "(let ((" + kname + " " + os.str() + ")) " + lets;'),
    # shallow terms printed with Bitwuzla's lets (the let-scope bug again)
    ('lambdas: shallow term printed with lets', B,
     '      os << bitwuzla::set_letify(false) << shallow;',
     '      os << shallow;'),
    # free variables: only the first variable of a binder is removed
    ('lambdas: printWithLets binds only the first variable', B,
     '      size_t n = u.num_children(), bound = isBinder(u) ? n - 1 : 0;',
     '      size_t n = u.num_children(), bound = isBinder(u) ? 1 : 0;'),
    # -------------------------------------------------------------- Z3 check
    # confirmation compares the term's value with itself: never confirmed
    ('lambdas: DIFFERENT confirmation compares rhs with itself', E,
     'Z3_model_eval(c, m, ze, true, &vb)',
     'Z3_model_eval(c, m, rhsConst, true, &vb)'),
    # quantified: a confirmed difference is still reported DIFFERENT
    ('lambdas: quantified sat reported DIFFERENT when confirmed', E,
     '    if (quantified)\n      res = {V::UNDECIDED,',
     '    if (quantified && !confirmed)\n      res = {V::UNDECIDED,'),
    # parse error: looks for the wrong word, so the snippet is never shown
    ('lambdas: parse-error snippet never found', E,
     '    auto at = err.find("column ");',
     '    auto at = err.find("col ");'),
    # -- plan 1.7, the code changed after the review: by the same separate
    # -- agent, which still had not seen the tests
    # ---------------------------------------------- same-named variables
    # the check is dropped: the name is recorded but a repeat never refuses
    ('lambdas2: duplicate variable names accepted', B,
     '        if (!varNames.insert(name->get()).second)\n'
     '          return {V::UNCHECKED, "two variables are named " + name->get()};',
     '        varNames.insert(name->get());'),
    # the test is inverted: the first variable of each name refuses the term
    ('lambdas2: duplicate-name test inverted', B,
     '        if (!varNames.insert(name->get()).second)',
     '        if (varNames.insert(name->get()).second)'),
    # ------------------------------------------- confirming a DIFFERENT
    # picks the wrong side of (= rhs term): rhs again, as before the review
    ('lambdas2: confirmation evaluates rhs instead of the term', E,
     '        theirs = Z3_is_eq_ast(c, a0, rhsConst) ? a1 : a0;',
     '        theirs = Z3_is_eq_ast(c, a0, rhsConst) ? a0 : a1;'),
    # evaluates the whole assertion (= rhs term), which is true, instead of
    # the term: never confirmed for bit-vectors, and for Bool only when
    # Z3's encoding is false
    ('lambdas2: confirmation evaluates the assertion', E,
     'Z3_model_eval(c, m, theirs, true, &va)',
     'Z3_model_eval(c, m, assignment, true, &va)'),
    # the kind test is inverted: the term is never found, so nothing is
    # ever confirmed
    ('lambdas2: term never found (ast kind test inverted)', E,
     '    if (Z3_get_ast_kind(c, assignment) == Z3_APP_AST) {',
     '    if (Z3_get_ast_kind(c, assignment) != Z3_APP_AST) {'),
    # no model completion for the term: a constant that Z3's model leaves
    # out gives a value that is not a numeral, so no confirmation
    ('lambdas2: term evaluated without model completion', E,
     '      if (theirs && Z3_model_eval(c, m, theirs, true, &va) && va &&',
     '      if (theirs && Z3_model_eval(c, m, theirs, false, &va) && va &&'),
]

# -- The review of step 1.6 changed the lines these mutants planted bugs in.
# -- Each is retargeted here with the same bug in the current text...
RETARGETED = {
    'failed add returns true': (
        '           << m_unsupported;\n    }\n  }\n  return false;\n}',
        '           << m_unsupported;\n    }\n  }\n  return true;\n}'),
    'model: reset keeps old assertions': (
        '  m_unsupported.clear();\n  m_assertions.clear();\n  m_narrow_array_eq = false;',
        '  m_unsupported.clear();\n  m_narrow_array_eq = false;'),
    'model: add does not record assertion': (
        '    m_bzla->assert_formula(t);\n    m_assertions.push_back(exp);\n    if (!m_narrow_array_eq &&',
        '    m_bzla->assert_formula(t);\n    if (!m_narrow_array_eq &&'),
    'arrays: model guard inspects only the top term': (
        '      if (!index.is_bv() || index.bv_size() < width)\n        return true;\n    }\n'
        '    for (const bitwuzla::Term &ch : u.children())\n      todo.push_back(ch);',
        '      if (!index.is_bv() || index.bv_size() < width)\n        return true;\n    }\n'),
    # -- plan 1.7 passes the TermManager to the check
    'model: add bumps generation only on success': (
        'bool bitwuzla_solver_impl::add(Expr exp) {\n  ++m_generation;\n  try {\n'
        '    bitwuzla::Term t = m_marshal.encode_term(exp);\n    if (!CheckEncodingLog.empty())\n'
        '      checkEncoding(exp, t, &m_tm);\n    m_bzla->assert_formula(t);\n',
        'bool bitwuzla_solver_impl::add(Expr exp) {\n  try {\n'
        '    bitwuzla::Term t = m_marshal.encode_term(exp);\n    if (!CheckEncodingLog.empty())\n'
        '      checkEncoding(exp, t, &m_tm);\n    m_bzla->assert_formula(t);\n    ++m_generation;\n'),
    'arrays: model guard stops at the first equality': (
        '    if ((u.kind() == bitwuzla::Kind::EQUAL ||\n         u.kind() == bitwuzla::Kind::DISTINCT) &&\n'
        '        u[0].sort().is_array()) {\n      bitwuzla::Sort index = u[0].sort().array_index();\n'
        '      if (!index.is_bv() || index.bv_size() < width)\n        return true;\n    }',
        '    if (u.kind() == bitwuzla::Kind::EQUAL ||\n        u.kind() == bitwuzla::Kind::DISTINCT) {\n'
        '      if (!u[0].sort().is_array())\n        return false;\n'
        '      bitwuzla::Sort index = u[0].sort().array_index();\n'
        '      return !index.is_bv() || index.bv_size() < width;\n    }'),
    'arrays: model guard checks the sort of the equality itself': (
        '        u[0].sort().is_array()) {', '        u.sort().is_array()) {'),
    'arrays: model guard groups the condition wrongly': (
        '    if ((u.kind() == bitwuzla::Kind::EQUAL ||\n         u.kind() == bitwuzla::Kind::DISTINCT) &&\n'
        '        u[0].sort().is_array()) {',
        '    if (u.kind() == bitwuzla::Kind::EQUAL ||\n'
        '        (u.kind() == bitwuzla::Kind::DISTINCT && u[0].sort().is_array())) {'),
    'arrays: model guard applied only to Bool terms': (
        '    if (hasArrayEquality(t, seen, std::numeric_limits<uint64_t>::max())) {',
        '    if (t.sort().is_bool() &&\n        hasArrayEquality(t, seen, std::numeric_limits<uint64_t>::max())) {'),
}
# -- ...and these, retargeted, would be the same as a mutant of the second
# -- round, so they are dropped
DROPPED = {
    'arrays: const-array accepts a non-bit-vector value': 'arrays2: const-array value check dropped',
    'arrays: const-array accepts a non-bit-vector index': 'arrays2: const-array domain check dropped',
    'arrays: model guard misses disequalities': 'arrays2: guards miss disequalities',
}
assert set(RETARGETED) | set(DROPPED) <= {m[0] for m in MUTANTS}
MUTANTS = [(n, f) + RETARGETED.get(n, (o, w)) for n, f, o, w in MUTANTS
           if n not in DROPPED]

# -- Plan 1.8 changed the lines these planted bugs in: the generation goes
# -- up through changed(), the solver's result through solve(), the model
# -- guards through guard() with sets of terms known to be clean, and
# -- clang-format (4cdfa9da) rewrapped one line of the encoder. Each is
# -- retargeted here with the same bug in the current text.
RETARGETED_18 = {
    'unsat reported as sat': (
        '    case bitwuzla::Result::UNSAT:\n      m_unsat_generation = m_generation;\n'
        '      return SolverResult::UNSAT;',
        '    case bitwuzla::Result::UNSAT:\n      m_unsat_generation = m_generation;\n'
        '      return SolverResult::SAT;'),
    'check: not-encoded not logged': (
        '  } catch (std::exception &ex) {\n    if (!CheckEncodingLog.empty())\n'
        '      logEncodingCheck("NOT-ENCODED", 0, ex.what());\n'
        '    // -- UnsupportedExpr, or a bitwuzla::Exception such as for an assertion\n',
        '  } catch (std::exception &ex) {\n'
        '    // -- UnsupportedExpr, or a bitwuzla::Exception such as for an assertion\n'),
    'model: add does not bump generation': (
        'bool bitwuzla_solver_impl::add(Expr exp) {\n  changed();\n  try {',
        'bool bitwuzla_solver_impl::add(Expr exp) {\n  try {'),
    'model: add bumps generation only on success': (
        'bool bitwuzla_solver_impl::add(Expr exp) {\n  changed();\n  try {\n'
        '    bitwuzla::Term t = m_marshal.encode_term(exp);\n    if (!CheckEncodingLog.empty())\n'
        '      checkEncoding(exp, t, &m_tm);\n    m_bzla->assert_formula(t);\n',
        'bool bitwuzla_solver_impl::add(Expr exp) {\n  try {\n'
        '    bitwuzla::Term t = m_marshal.encode_term(exp);\n    if (!CheckEncodingLog.empty())\n'
        '      checkEncoding(exp, t, &m_tm);\n    m_bzla->assert_formula(t);\n    changed();\n'),
    'model: check does not bump generation': (
        'SolverResult bitwuzla_solver_impl::check() {\n  changed();\n',
        'SolverResult bitwuzla_solver_impl::check() {\n'),
    'model: reset does not bump generation': (
        'void bitwuzla_solver_impl::reset() {\n  changed();\n',
        'void bitwuzla_solver_impl::reset() {\n'),
    'model: every check counts as sat': (
        'SolverResult bitwuzla_solver_impl::check() {\n  changed();\n',
        'SolverResult bitwuzla_solver_impl::check() {\n  changed();\n'
        '  m_sat_generation = m_generation;\n'),
    'model: reset keeps old assertions': (
        '  m_lost.clear();\n  m_assertions.clear();\n', '  m_lost.clear();\n'),
    'model: add does not record assertion': (
        '    m_bzla->assert_formula(t);\n    m_assertions.push_back(exp);\n',
        '    m_bzla->assert_formula(t);\n'),
    'arrays: model guard applied only to Bool terms': (
        '    if (hasArrayEquality(t, none, std::numeric_limits<uint64_t>::max())) {',
        '    if (t.sort().is_bool() &&\n'
        '        hasArrayEquality(t, none, std::numeric_limits<uint64_t>::max())) {'),
    'arrays2: assertion scan runs only once the flag is set': (
        '  if (!narrow && hasArrayEquality(t, m_no_array_eq, WIDE_INDEX)) {',
        '  if (narrow && hasArrayEquality(t, m_no_array_eq, WIDE_INDEX)) {'),
    'arrays2: reset keeps the flag': (
        '  m_narrow_array_eq = false;\n  m_quantified = false;\n',
        '  m_quantified = false;\n'),
    'arrays2: reset keeps the scanned set': (
        '  m_no_array_eq.clear();\n', ''),
    'arrays2: term guard only refuses narrow indices': (
        '    if (hasArrayEquality(t, none, std::numeric_limits<uint64_t>::max())) {',
        '    if (hasArrayEquality(t, none, WIDE_INDEX)) {'),
    "arrays2: term guard shares the assertions' scanned set": (
        '    if (hasArrayEquality(t, none, std::numeric_limits<uint64_t>::max())) {',
        '    if (hasArrayEquality(t, m_no_array_eq,\n'
        '                         std::numeric_limits<uint64_t>::max())) {'),
    'lambdas: ite over functions swaps branches': (
        '      m_tm.mk_term(Kind::ITE, {c, mkApp(e, t, vars), mkApp(e, f, vars)});',
        '      m_tm.mk_term(Kind::ITE, {c, mkApp(e, f, vars), mkApp(e, t, vars)});'),
    'lambdas: quantified flag never set': (
        '  if (!quantified && hasQuantifier(t, m_no_quantifier)) {\n    quantified = true;\n',
        '  if (!quantified && hasQuantifier(t, m_no_quantifier)) {\n'),
    'lambdas: quantified flag not cleared on reset': (
        '  m_quantified = false;\n  // -- (still true', '  // -- (still true'),
    'lambdas: scanned quantifier terms kept on reset': (
        '  m_no_quantifier.clear();\n', ''),
    'lambdas: term guard checks only the top node': (
        '    if (hasQuantifier(t, m_no_quantifier)) {\n'
        '      LOG("bitwuzla", WARN << "Bitwuzla model does not evaluate quantifiers";);',
        '    if (t.kind() == bitwuzla::Kind::FORALL ||\n'
        '        t.kind() == bitwuzla::Kind::EXISTS) {\n'
        '      LOG("bitwuzla", WARN << "Bitwuzla model does not evaluate quantifiers";);'),
}
assert set(RETARGETED_18) <= {m[0] for m in MUTANTS}
MUTANTS = [(n, f) + RETARGETED_18.get(n, (o, w)) for n, f, o, w in MUTANTS]

# -- plan 1.8 (the rest of the interface): by a separate agent that saw the
# -- code and the spec, not the tests
MUTANTS += [
    # ------------------------------------------------------------------
    # BitwuzlaSolverImpl.cc
    # ------------------------------------------------------------------

    # -- the array scan merges what it visited into the clean set even when
    # -- it found an equality, so after a pop() and re-add the guard is missed
    ('interface: array scan merges clean set on found', S,
     '      if (!index.is_bv() || index.bv_size() < width)\n'
     '        return true;',
     '      if (!index.is_bv() || index.bv_size() < width) {\n'
     '        clean.insert(seen.begin(), seen.end());\n'
     '        return true;\n'
     '      }'),

    # -- the quantifier scan records visited terms straight into the clean
    # -- set (the 1.7 style), so the forall it found is marked clean
    ('interface: quantifier scan inserts into clean directly', S,
     '    if (clean.count(u) || !seen.insert(u).second)\n'
     '      continue;\n'
     '    if (u.kind() == bitwuzla::Kind::FORALL ||',
     '    if (!clean.insert(u).second)\n'
     '      continue;\n'
     '    if (u.kind() == bitwuzla::Kind::FORALL ||'),

    # -- guard(): the quantifier flag of assertions and assumptions swapped
    ('interface: guard quantified flags swapped', S,
     '  bool &quantified = assumed ? m_assumed_quantified : m_quantified;',
     '  bool &quantified = assumed ? m_quantified : m_assumed_quantified;'),

    # -- add() guards an assertion as if it were an assumption, so the next
    # -- check clears its model guard
    ('interface: add guards as assumption', S,
     '    m_terms.push_back(t);\n'
     '    guard(t, false);',
     '    m_terms.push_back(t);\n'
     '    guard(t, true);'),

    # -- solve() forgets to look at m_lost, so lost scopes still give answers
    ('interface: solve ignores lost scopes', S,
     '  if (!m_lost.empty()) {\n'
     '    LOG("bitwuzla", WARN << "answering unknown: " << m_lost;);\n'
     '    return SolverResult::UNKNOWN;\n'
     '  }\n'
     '  if (!m_unsupported.empty()) {',
     '  if (!m_unsupported.empty()) {'),

    # -- an unsat answer does not record its generation, so no core is given
    ('interface: unsat generation not recorded', S,
     '    case bitwuzla::Result::UNSAT:\n'
     '      m_unsat_generation = m_generation;\n'
     '      return SolverResult::UNSAT;',
     '    case bitwuzla::Result::UNSAT:\n'
     '      return SolverResult::UNSAT;'),

    # -- the assumptions are not passed to Bitwuzla (leftover of check())
    ('interface: check_sat drops assumptions', S,
     '    switch (m_bzla->check_sat(assumptions)) {',
     '    switch (m_bzla->check_sat()) {'),

    # -- levels(): an assertion added right after a push() gets the outer
    # -- level (off by one)
    ('interface: levels off by one', S,
     '    while (level < m_scopes.size() && m_scopes[level].num_assertions <= i)',
     '    while (level < m_scopes.size() && m_scopes[level].num_assertions < i)'),

    # -- enableCores(): pushes one scope too many before the assertions, so
    # -- the outermost assertions end up inside a scope that pop() removes
    ('interface: enableCores extra push', S,
     '      for (; level < lv[i]; ++level)',
     '      for (; level <= lv[i]; ++level)'),

    # -- enableCores(): scopes opened after the last assertion are not
    # -- replayed (push() then check_with_assumptions(), as in the MUC)
    ('interface: enableCores misses trailing scopes', S,
     '    for (; level < m_scopes.size(); ++level)\n'
     '      fresh->push(1);\n'
     '    m_bzla = std::move(fresh);',
     '    m_bzla = std::move(fresh);'),

    # -- enableCores(): the option is set after the new instance is made, so
    # -- that instance has no unsat assumptions (only a later reset() does)
    ('interface: enableCores sets option too late', S,
     '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);\n'
     '  try {\n'
     '    std::unique_ptr<bitwuzla::Bitwuzla> fresh = mkBitwuzla(m_tm, m_options);',
     '  try {\n'
     '    std::unique_ptr<bitwuzla::Bitwuzla> fresh = mkBitwuzla(m_tm, m_options);\n'
     '    m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);'),

    # -- check_with_assumptions(): duplicates are not removed, so the core
    # -- can hold an Expr twice
    ('interface: duplicate assumptions kept', S,
     '      if (!given.insert(a).second)\n'
     '        continue;\n'
     '      bitwuzla::Term t = m_marshal.encode_term(a);',
     '      given.insert(a);\n'
     '      bitwuzla::Term t = m_marshal.encode_term(a);'),

    # -- a bit-vector assumption is accepted (thinking a 1-bit vector is a
    # -- Boolean), and Bitwuzla answers instead of unknown
    ('interface: bit-vector assumption accepted', S,
     '      if (!t.sort().is_bool()) {',
     '      if (!t.sort().is_bool() && !t.sort().is_bv()) {'),

    # -- an assumption that cannot be encoded answers ERROR, not UNKNOWN
    ('interface: unencodable assumption answers error', S,
     '    m_assumptions.clear();\n'
     '    return SolverResult::UNKNOWN;\n'
     '  }\n'
     '  return solve(terms);',
     '    m_assumptions.clear();\n'
     '    return SolverResult::ERROR;\n'
     '  }\n'
     '  return solve(terms);'),

    # -- check_with_assumptions() does not clear the narrow-array guard of
    # -- the previous check's assumptions
    ('interface: assumed narrow guard not cleared', S,
     '  m_assumptions.clear();\n'
     '  m_assumed_narrow_array_eq = false;\n'
     '  m_assumed_quantified = false;\n'
     '  std::vector<bitwuzla::Term> terms;',
     '  m_assumptions.clear();\n'
     '  m_assumed_quantified = false;\n'
     '  std::vector<bitwuzla::Term> terms;'),

    # -- the previous check's assumptions stay in m_assumptions, so the core
    # -- mixes in Exprs of an earlier check (and repeats them)
    ('interface: old assumptions not cleared', S,
     '  enableCores();\n'
     '  m_assumptions.clear();',
     '  enableCores();'),

    # -- check_with_assumptions() does not bump the generation, so a model
    # -- or core of the previous check stays alive
    ('interface: assumption check keeps generation', S,
     '  changed();\n'
     '  enableCores();',
     '  enableCores();'),

    # -- the core comes in Bitwuzla's order, not the order given
    ('interface: core in Bitwuzla order', S,
     '    if (known) {\n'
     '      for (auto &ta : m_assumptions)\n'
     '        if (core.count(ta.first))\n'
     '          out.push_back(ta.second);\n'
     '      return;\n'
     '    }',
     '    if (known) {\n'
     '      for (const bitwuzla::Term &t : unsat)\n'
     '        for (auto &ta : m_assumptions)\n'
     '          if (ta.first == t)\n'
     '            out.push_back(ta.second);\n'
     '      return;\n'
     '    }'),

    # -- unsat_core() only checks that some check was ever unsat, so it gives
    # -- a core after a later sat check, a push or a pop
    ('interface: stale core accepted', S,
     '  if (m_unsat_generation != m_generation) {',
     '  if (m_unsat_generation == 0) {'),

    # -- push() saves the narrow-array flag in place of the quantifier flag
    ('interface: push saves wrong quantifier flag', S,
     '      {m_assertions.size(), m_unsupported, m_narrow_array_eq, m_quantified});',
     '      {m_assertions.size(), m_unsupported, m_narrow_array_eq, m_narrow_array_eq});'),

    # -- pop() at depth 0 only logs: later checks still answer
    ('interface: pop at depth 0 not lost', S,
     '    if (m_lost.empty())\n'
     '      m_lost = "pop without a push";\n'
     '    return;',
     '    return;'),

    # -- a pop that Bitwuzla refuses does not mark the scopes lost
    ('interface: failed pop not lost', S,
     '    if (m_lost.empty())\n'
     '      m_lost = std::string("a pop failed: ") + ex.what();\n'
     '    return;',
     '    return;'),

    # -- pop() takes the outermost scope instead of the innermost
    ('interface: pop restores outermost scope', S,
     '  Scope s = m_scopes.back();',
     '  Scope s = m_scopes.front();'),

    # -- pop() forgets the terms, so to_smt_lib and the cores replay print or
    # -- assert popped assertions
    ('interface: pop keeps terms', S,
     '  m_assertions.resize(s.num_assertions);\n'
     '  m_terms.resize(s.num_assertions);',
     '  m_assertions.resize(s.num_assertions);'),

    # -- pop() does not restore m_unsupported: a failed add inside the scope
    # -- keeps checks unknown after the pop
    ('interface: pop keeps unsupported', S,
     '  m_unsupported = s.unsupported;\n'
     '  m_narrow_array_eq = s.narrow_array_eq;',
     '  m_narrow_array_eq = s.narrow_array_eq;'),

    # -- reset() does not clear m_lost, so checks stay unknown forever
    ('interface: reset keeps lost', S,
     '  m_unsupported.clear();\n'
     '  m_lost.clear();',
     '  m_unsupported.clear();'),

    # -- a model ignores an assumption with a quantifier
    ('interface: model ignores assumed quantifier', S,
     '  if (m_assumed_narrow_array_eq || m_assumed_quantified) {',
     '  if (m_assumed_narrow_array_eq) {'),

    # -- to_smt_lib() prints a formula even when the scopes are lost
    ('interface: to_smt_lib ignores lost scopes', S,
     '  const std::string &why = !m_lost.empty() ? m_lost : m_unsupported;',
     '  const std::string &why = m_unsupported;'),

    # -- to_smt_lib() prints every assertion at level 0 (no scopes)
    ('interface: to_smt_lib flat levels', S,
     '    std::string text = printSmtLib(m_tm, m_terms, levels(), &lambda_left);',
     '    std::string text = printSmtLib(m_tm, m_terms, std::vector<size_t>(m_terms.size(), 0), &lambda_left);'),

    # ------------------------------------------------------------------
    # BitwuzlaSolverImpl.hh
    # ------------------------------------------------------------------

    # -- the Scope fields reordered: push()'s brace init then swaps the two
    # -- guard flags that pop() restores
    ('interface: Scope fields reordered', SH,
     '    bool narrow_array_eq;\n'
     '    bool quantified;\n'
     '  };',
     '    bool quantified;\n'
     '    bool narrow_array_eq;\n'
     '  };'),

    # -- m_cores starts true, so enableCores() never turns the option on
    ('interface: cores flag starts on', SH,
     '  bool m_cores = false;',
     '  bool m_cores = true;'),

    # ------------------------------------------------------------------
    # BitwuzlaSmtLib.cc
    # ------------------------------------------------------------------

    # -- rebuild() does not compare the last child, so a term whose only
    # -- changed child is the last one (or its only one) is kept unchanged
    ('smtlib: rebuild ignores last child', SL,
     '  for (size_t i = 0, n = ch.size(); i < n && same; ++i)',
     '  for (size_t i = 0, n = ch.size(); i + 1 < n && same; ++i)'),

    # -- rebuild() has no special case for a constant array
    ('smtlib: rebuild const array via mk_term', SL,
     '  if (u.kind() == Kind::CONST_ARRAY)\n'
     '    return tm.mk_const_array(u.sort(), ch[0]);\n'
     '  return tm.mk_term(u.kind(), ch, u.indices());',
     '  return tm.mk_term(u.kind(), ch, u.indices());'),

    # -- freeVars() never counts a variable as free in itself, so
    # -- substitute() thinks nothing is relevant and replaces nothing
    ('smtlib: variable not free in itself', SL,
     '      if (u.is_variable())\n'
     '        vs.push_back(u);\n'
     '      size_t n = u.num_children(), bound',
     '      size_t n = u.num_children(), bound'),

    # -- every variable of the lambda gets the first argument
    ('smtlib: all variables get first argument', SL,
     '      map.emplace(f[0], u[i]);',
     '      map.emplace(f[0], u[1]);'),

    # -- a lambda of two or more variables is applied in the reverse order
    ('smtlib: arguments applied in reverse order', SL,
     '      map.emplace(f[0], u[i]);',
     '      map.emplace(f[0], u[n - i]);'),

    # -- only applications with one argument are recognised as redexes
    ('smtlib: only unary lambdas reduced', SL,
     '    if (u.kind() != Kind::APPLY)\n'
     '      return false;\n'
     '    Term f = u[0];',
     '    if (u.kind() != Kind::APPLY || u.num_children() != 2)\n'
     '      return false;\n'
     '    Term f = u[0];'),

    # -- the instantiated body is taken as the result without being reduced,
    # -- so redexes inside it (or in the arguments) stay
    ('smtlib: instantiated body not reduced', SL,
     '          Term body = instantiate(u);\n'
     '          m_redirect.emplace(u, body);\n'
     '          todo.push_back(body);\n'
     '          continue;',
     '          Term body = instantiate(u);\n'
     '          m_done.emplace(u, body);\n'
     '          todo.pop_back();\n'
     '          continue;'),

    # -- a name with a leading digit is considered printable
    ('smtlib: leading digit name kept', SL,
     '  if (std::isdigit(static_cast<unsigned char>(name[0])))\n'
     '    return false;\n'
     '  // -- the printer\'s own names',
     '  // -- the printer\'s own names'),

    # -- the reserved list misses true and false, so a constant named true
    # -- prints as the literal
    ('smtlib: true and false not reserved', SL,
     '      "true", "false", "not", "=>", "and", "or", "xor", "=", "distinct", "ite",',
     '      "not", "=>", "and", "or", "xor", "=", "distinct", "ite",'),

    # -- a printable name is never renamed, even when an earlier constant
    # -- already has it
    ('smtlib: duplicate name not renamed', SL,
     '    if (printableName(name) && used.insert(name).second)\n'
     '      continue;',
     '    if (printableName(name)) {\n'
     '      used.insert(name);\n'
     '      continue;\n'
     '    }'),

    # -- a fresh name may be one that a later constant already has
    ('smtlib: fresh name clashes with original', SL,
     '      if (printableName(fresh) && !original.count(fresh) && !used.count(fresh))',
     '      if (printableName(fresh) && !used.count(fresh))'),

    # -- a variable is renamed to a constant
    ('smtlib: variable renamed to constant', SL,
     '    rename.emplace(u, u.is_variable() ? tm.mk_var(u.sort(), fresh)\n'
     '                                      : tm.mk_const(u.sort(), fresh));',
     '    rename.emplace(u, tm.mk_const(u.sort(), fresh));'),

    # -- only a lambda counts as a binder, so lets stay on with a forall or
    # -- an exists
    ('smtlib: letify on with quantifiers', SL,
     '      binder = binder || isBinder(u);',
     '      binder = binder || u.kind() == Kind::LAMBDA;'),

    # -- the (set-logic ...) line is not replaced by ALL
    ('smtlib: logic line not replaced', SL,
     '  if (text.compare(0, logic.size(), logic) == 0 && eol != std::string::npos)\n'
     '    text.replace(0, eol, logic + "ALL)");\n'
     '  return text;',
     '  return text;'),
]


# -- plan 1.8, after the review changed the printer and reset(): the same
# -- agent, which still had not seen the tests, retargeted six of its
# -- mutants and wrote a second round
RETARGETED_18B = {
    # -- printableName(): a name with a leading digit is considered printable
    'smtlib: leading digit name kept': (
        '  if (std::isdigit(static_cast<unsigned char>(name[0])))\n'
        '    return false;\n'
        '  // -- Bitwuzla\'s own names: unnamed terms and lets',
        '  // -- Bitwuzla\'s own names: unnamed terms and lets'),

    # -- the reserved list misses true and false, so a constant named true
    # -- prints as the literal
    'smtlib: true and false not reserved': (
        '      "and", "Bool", "distinct", "=", "false", "=>", "ite", "not", "or", "true",\n'
        '      "xor",',
        '      "and", "Bool", "distinct", "=", "=>", "ite", "not", "or",\n'
        '      "xor",'),

    # -- fresh(): a fresh name may be one that a later constant already has
    'smtlib: fresh name clashes with original': (
        '      if (printableName(name) && !original.count(name) && !used.count(name))',
        '      if (printableName(name) && !used.count(name))'),

    # -- a variable is renamed to a constant
    'smtlib: variable renamed to constant': (
        '    rename.emplace(u, u.is_variable() ? tm.mk_var(u.sort(), n)\n'
        '                                      : tm.mk_const(u.sort(), n));',
        '    rename.emplace(u, tm.mk_const(u.sort(), n));'),

    # -- NestedBinders::hasBinder() counts only a lambda as a binder, so a
    # -- forall or exists in a binder's body leaves lets on
    'smtlib: letify on with quantifiers': (
        '      bool b = isBinder(u);',
        '      bool b = u.kind() == Kind::LAMBDA;'),

    # -- the logic is not ALL (the usual SeaHorn logic instead), so a
    # -- quantifier or a floating-point term is outside it
    'smtlib: logic line not replaced': (
        '  os << "(set-logic ALL)\\n";',
        '  os << "(set-logic QF_AUFBV)\\n";'),
}
assert set(RETARGETED_18B) <= {m[0] for m in MUTANTS}
MUTANTS = [(n, f) + RETARGETED_18B.get(n, (o, w)) for n, f, o, w in MUTANTS]
MUTANTS_18B = [
    # -- the closedness test is dropped: a term with a free bound variable
    # -- gets a define-const at the top, outside its binder
    ('smtlib2: open term defined', SL,
     '    if (uses.at(u) >= 2 && fvs.freeVars(u).empty()) {',
     '    if (uses.at(u) >= 2) {'),

    # -- off by one: a term used exactly twice gets no definition
    ('smtlib2: term used twice not defined', SL,
     '    if (uses.at(u) >= 2 && fvs.freeVars(u).empty()) {',
     '    if (uses.at(u) > 2 && fvs.freeVars(u).empty()) {'),

    # -- the post-order marker is pushed after the children, so a parent is
    # -- finished before its children (pre-order)
    ('smtlib2: parents before children', SL,
     '      todo.push_back({u, true});\n'
     '      for (size_t i = u.num_children(); i-- > 0;) {\n'
     '        ++uses[u[i]];\n'
     '        todo.push_back({u[i], false});\n'
     '      }',
     '      for (size_t i = u.num_children(); i-- > 0;) {\n'
     '        ++uses[u[i]];\n'
     '        todo.push_back({u[i], false});\n'
     '      }\n'
     '      todo.push_back({u, true});'),

    # -- repr() never uses a definition's name, so every shared term is
    # -- printed in full again (and the definitions are unused)
    ('smtlib2: repr ignores names', SL,
     '    return it != name.end() ? it->second : shallow.at(c);',
     '    return shallow.at(c);'),

    # -- definition names are numbered by hand instead of fresh(), so they
    # -- can clash with a constant of the formula named def!N
    ('smtlib2: definition name not fresh', SL,
     '      std::string n = fresh("def");',
     '      std::string n = "def!" + std::to_string(name.size() + 1);'),

    # -- the definitions are printed after the assertions that use them
    ('smtlib2: definitions after assertions', SL,
     '  os << defs.str();\n'
     '  size_t level = 0;\n'
     '  for (size_t i = 0, n = ts.size(); i < n; ++i) {\n'
     '    for (; level < levels[i]; ++level)\n'
     '      os << "(push 1)\\n";\n'
     '    os << "(assert " << print(repr(ts[i])) << ")\\n";\n'
     '  }\n'
     '  os << "(check-sat)\\n(exit)\\n";',
     '  size_t level = 0;\n'
     '  for (size_t i = 0, n = ts.size(); i < n; ++i) {\n'
     '    for (; level < levels[i]; ++level)\n'
     '      os << "(push 1)\\n";\n'
     '    os << "(assert " << print(repr(ts[i])) << ")\\n";\n'
     '  }\n'
     '  os << defs.str();\n'
     '  os << "(check-sat)\\n(exit)\\n";'),

    # -- NestedBinders looks for a binder in the bound variable, not in the
    # -- body, so nested binders are never found and lets stay on
    ('smtlib2: nested binder check looks at variable', SL,
     '      if (isBinder(u) && hasBinder(u[u.num_children() - 1]))',
     '      if (isBinder(u) && hasBinder(u[0]))'),

    # -- the declarations use the original leaf, not its renamed copy
    ('smtlib2: declares original names', SL,
     '    Term c = rename.count(u) ? rename.at(u) : u;',
     '    Term c = u;'),

    # -- declare-fun prints the whole function sort as its codomain
    ('smtlib2: declare-fun codomain wrong', SL,
     '      os << ") " << s.fun_codomain() << ")\\n";',
     '      os << ") " << s << ")\\n";'),

    # -- one (push 1) per change of level, even when the level rises by two
    ('smtlib2: one push per level jump', SL,
     '    for (; level < levels[i]; ++level)\n'
     '      os << "(push 1)\\n";',
     '    if (level < levels[i]) {\n'
     '      os << "(push 1)\\n";\n'
     '      level = levels[i];\n'
     '    }'),

    # -- the substitute guard also checks the binder's body, so a lambda
    # -- whose body is just a replaced variable is refused
    ('smtlib2: substitute guard checks body', SL,
     '        for (size_t i = 0, n = y.num_children(); i + 1 < n; ++i)',
     '        for (size_t i = 0, n = y.num_children(); i < n; ++i)'),

    # -- reset() turns the option off but keeps m_cores, so enableCores()
    # -- never turns it on again and cores after a reset are every assumption
    ('interface2: reset keeps cores flag', S,
     '  m_cores = false;\n'
     '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);',
     '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);'),

    # -- reset() clears m_cores but leaves the option on, so plain checks
    # -- after a reset run with unsat assumptions (and unsat cores)
    ('interface2: reset leaves option on', S,
     '  m_cores = false;\n'
     '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);',
     '  m_cores = false;'),
]
MUTANTS += MUTANTS_18B

# -- plan 2.2 rewrote solve() (the switch after the try), the constructor
# -- (set_timeout instead of TIME_LIMIT_PER), reset() and enableCores()
# -- (newInstance()): these earlier mutants keep their bug on the new code
RETARGETED_22 = {
    'reset keeps the assertions':
        ('  m_bzla.reset();\n  m_bzla = newInstance();\n', ''),
    'sat reported as unsat':
        ('    m_sat_generation = m_generation;\n    return SolverResult::SAT;',
         '    m_sat_generation = m_generation;\n    return SolverResult::UNSAT;'),
    'unsat reported as sat':
        ('  case bitwuzla::Result::UNSAT:\n    m_unsat_generation = m_generation;\n    return SolverResult::UNSAT;',
         '  case bitwuzla::Result::UNSAT:\n    m_unsat_generation = m_generation;\n    return SolverResult::SAT;'),
    'model: sat check never recorded':
        ('  case bitwuzla::Result::SAT:\n    m_sat_generation = m_generation;\n    return SolverResult::SAT;',
         '  case bitwuzla::Result::SAT:\n    return SolverResult::SAT;'),
    # -- (was: the TIME_LIMIT_PER option set only for a limit of 0)
    'lambdas: time limit never applied':
        ('      std::min<uint64_t>(time_limit_ms, std::numeric_limits<unsigned>::max())));',
         '      std::min<uint64_t>(0, std::numeric_limits<unsigned>::max())));'),
    'interface: unsat generation not recorded':
        ('  case bitwuzla::Result::UNSAT:\n    m_unsat_generation = m_generation;\n    return SolverResult::UNSAT;',
         '  case bitwuzla::Result::UNSAT:\n    return SolverResult::UNSAT;'),
    'interface: check_sat drops assumptions':
        ('    r = m_bzla->check_sat(assumptions);', '    r = m_bzla->check_sat();'),
    # -- (2026-12-01, plan 3.1: enableCores() now logs the options between
    # -- the two; the log stays where it is)
    'interface: enableCores sets option too late':
        ('  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);\n'
         '  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "\n'
         '                              << optionsInUse(m_options, m_set) << "\\n");\n'
         '  try {\n    std::unique_ptr<bitwuzla::Bitwuzla> fresh = newInstance();',
         '  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "\n'
         '                              << optionsInUse(m_options, m_set) << "\\n");\n'
         '  try {\n    std::unique_ptr<bitwuzla::Bitwuzla> fresh = newInstance();\n'
         '    m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);'),
}
MUTANTS = [(n, f) + RETARGETED_22.get(n, (o, w)) for n, f, o, w in MUTANTS]

# -- plan 2.2 (the time limit): written by a separate agent that had not
# -- seen the tests (scratch/mutants_2_2_draft.py, pasted here unchanged)
MUTANTS_2_2 = [
    # ---------------- Bitwuzla adapter (S) ----------------
    # -- newInstance() forgets the terminator: no instance stops at the deadline, so a hard bit-vector check runs past the limit
    ('timeout: no terminator on instances', S,
     '  b->configure_terminator(&m_deadline);\n  return b;',
     '  return b;'),
    # -- the constructor builds its first instance without newInstance(): no terminator until a reset or enableCores
    ('timeout: constructor instance has no terminator', S,
     '  m_bzla = newInstance();\n  set_timeout(',
     '  m_bzla = mkBitwuzla(m_tm, m_options);\n  set_timeout('),
    # -- enableCores() rebuilds without the terminator: checks with assumptions are no longer limited
    ('timeout: enableCores instance has no terminator', S,
     '    std::unique_ptr<bitwuzla::Bitwuzla> fresh = newInstance();',
     '    std::unique_ptr<bitwuzla::Bitwuzla> fresh = mkBitwuzla(m_tm, m_options);'),
    # -- reset() rebuilds without the terminator: the limit is lost after a reset
    ('timeout: reset instance has no terminator', S,
     '  m_bzla = newInstance();\n  m_unsupported.clear();',
     '  m_bzla = mkBitwuzla(m_tm, m_options);\n  m_unsupported.clear();'),
    # -- the constructor ignores its time_limit_ms argument: bitwuzla_solver_impl(ms) has no limit
    ('timeout: constructor ignores time_limit_ms', S,
    # -- (old text re-wrapped by clang-format after it was written; same code)
     '  set_timeout(static_cast<unsigned>(\n      std::min<uint64_t>(time_limit_ms, std::numeric_limits<unsigned>::max())));\n',
     '  (void)time_limit_ms;\n'),
    # -- terminate() compares the wrong way: stops every limited check at once (before the deadline), so easy checks answer unknown
    ('timeout: terminate comparison reversed', S,
     '  return armed && std::chrono::steady_clock::now() >= at;',
     '  return armed && std::chrono::steady_clock::now() < at;'),
    # -- start(0) arms a deadline of "now": 0 no longer means no limit, so every unlimited check answers unknown
    ('timeout: start arms with 0', S,
     '  armed = ms != 0;',
     '  armed = true;'),
    # -- the deadline is set in seconds instead of milliseconds: a non-quantified check runs 1000x past the limit
    ('timeout: deadline in seconds', S,
     '    at = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms);',
     '    at = std::chrono::steady_clock::now() + std::chrono::seconds(ms);'),
    # -- set_timeout() reports failure though it limits: callers (BMC) warn that the limit is ignored
    ('timeout: bitwuzla set_timeout returns false', S,
     '  m_timeout_ms = ms;\n  return true;',
     '  m_timeout_ms = ms;\n  return false;'),
    # -- set_timeout(0) is ignored: a limit, once set, can never be removed
    ('timeout: bitwuzla set_timeout ignores 0', S,
     '  m_timeout_ms = ms;\n  return true;',
     '  if (ms != 0)\n    m_timeout_ms = ms;\n  return true;'),
    # -- reset() clears the limit along with the assertions: checks after a reset are unlimited
    ('timeout: reset clears the limit', S,
     '  m_no_quantifier.clear();\n',
     '  m_no_quantifier.clear();\n  m_timeout_ms = 0;\n'),
    # -- only asserted quantifiers go to the child: a quantifier that is only assumed runs past the limit
    ('timeout: child only for asserted quantifiers', S,
     '  if (m_timeout_ms != 0 && (m_quantified || m_assumed_quantified) &&',
     '  if (m_timeout_ms != 0 && m_quantified &&'),
    # -- only assumed quantifiers go to the child: a check() with an asserted quantifier runs past the limit
    ('timeout: child only for assumed quantifiers', S,
     '  if (m_timeout_ms != 0 && (m_quantified || m_assumed_quantified) &&',
     '  if (m_timeout_ms != 0 && m_assumed_quantified &&'),
    # -- the child runs even with no limit: its wait budget is 0, so every quantified check without a limit answers unknown
    ('timeout: child without a limit', S,
     '  if (m_timeout_ms != 0 && (m_quantified || m_assumed_quantified) &&',
     '  if ((m_quantified || m_assumed_quantified) &&'),
    # -- the child's verdict is inverted: quantified checks that decide answer unknown, ones that do not run unlimited in the parent
    ('timeout: finishesInTime result inverted', S,
     '      !finishesInTime(assumptions))',
     '      finishesInTime(assumptions))'),
    # -- the child checks without the assumptions: a hard assumed quantifier is not tried in the child, so the parent runs past the limit
    ('timeout: child checks without assumptions', S,
     '      !finishesInTime(assumptions))',
     '      !finishesInTime({}))'),
    # -- the parent's own check never starts the deadline: non-quantified checks are not limited
    ('timeout: main check without deadline', S,
     '    m_deadline.start(m_timeout_ms);\n    r = m_bzla->check_sat(assumptions);',
     '    r = m_bzla->check_sat(assumptions);'),
    # -- the child writes to the read end it closed (EBADF): it never reports, so every limited quantified check answers unknown
    # -- (old text now indented inside `if (decided)`; same bug)
    ('timeout: child writes to wrong pipe end', S,
     '      ssize_t w = ::write(fds[1], &c, 1);',
     '      ssize_t w = ::write(fds[0], &c, 1);'),
    # -- a read of 0 bytes (EOF: the child answered unknown or died without writing) counts as decided: the parent re-runs an unknown check (about twice the limit) or a crashed one (unlimited)
    ('timeout: dead child counts as finished', S,
     '    done = n > 0 && ::read(fds[0], &c, 1) == 1;',
     '    done = n > 0 && ::read(fds[0], &c, 1) >= 0;'),
    # -- the poll result is ignored: on a poll timeout the read blocks until the child decides or its alarm ends it (limit/1000 + 2 s), so the deadline is overrun, and a late decision is re-run and answered sat/unsat
    ('timeout: poll result ignored', S,
     '    done = n > 0 && ::read(fds[0], &c, 1) == 1;',
     '    done = ::read(fds[0], &c, 1) == 1;'),
    # -- the parent waits for the child in seconds instead of milliseconds: the check overruns until the child decides or its alarm ends it
    ('timeout: child wait budget in seconds', S,
     '             std::chrono::milliseconds(m_timeout_ms);',
     '             std::chrono::seconds(m_timeout_ms);'),
    # -- a child out of time is not killed: waitpid() waits until it decides or its alarm ends it, so the check is not stopped at the limit
    ('timeout: child not killed', S,
     '  if (!done)\n    ::kill(pid, SIGKILL);\n',
     ''),
    # -- (new) F_SETFL instead of F_SETFD: the write end is not close-on-exec, so a program exec'd while the child lives would hold the pipe open (likely equivalent: nothing execs here)
    ('timeout: write end not close-on-exec', S,
     '  ::fcntl(fds[1], F_SETFD, FD_CLOEXEC);',
     '  ::fcntl(fds[1], F_SETFL, FD_CLOEXEC);'),
    # -- (new) the child ignores the signals instead of resetting them: its alarm no longer ends it, nor does SIGTERM/SIGINT, so a child whose parent was killed runs on (on macOS, with no parent-death signal)
    ('timeout: child ignores signals', S,
     '      ::signal(sig, SIG_DFL);',
     '      ::signal(sig, SIG_IGN);'),
    # -- (new) no parent-death signal: on Linux a child whose parent was killed lives until its alarm (Linux only: not compiled on macOS, so it survives there)
    ('timeout: no parent-death signal', S,
     '    ::prctl(PR_SET_PDEATHSIG, SIGKILL);\n',
     ''),
    # -- (new) getppid() instead of getpid() for the parent: the child always sees a different parent and exits without checking, so every limited quantified check answers unknown
    ('timeout: parent pid taken with getppid', S,
     '  pid_t parent = ::getpid();',
     '  pid_t parent = ::getppid();'),
    # -- (new) the alarm treats ms as seconds: a child whose parent was killed lives about 1000x too long
    ('timeout: child alarm in ms as seconds', S,
     '    ::alarm(m_timeout_ms / 1000 + 2);',
     '    ::alarm(m_timeout_ms + 2);'),
    # -- (new) the alarm has no margin: alarm(0) (no alarm) for limits under 1 s, and for longer limits the child dies at floor(limit) s, before the parent's deadline
    ('timeout: child alarm without margin', S,
     '    ::alarm(m_timeout_ms / 1000 + 2);',
     '    ::alarm(m_timeout_ms / 1000);'),
    # -- (new) the child's decision is inverted: it reports only unknown, so decided quantified checks answer unknown and unknown ones are re-run in the parent
    ('timeout: child decision inverted', S,
     '      decided = m_bzla->check_sat(assumptions) != bitwuzla::Result::UNKNOWN;',
     '      decided = m_bzla->check_sat(assumptions) == bitwuzla::Result::UNKNOWN;'),
    # -- (new) the child's answer is not looked at: it always reports, so a check it answered unknown (e.g. at its own deadline) is re-run in the parent, about twice the limit
    ('timeout: child answer not looked at', S,
     '      decided = m_bzla->check_sat(assumptions) != bitwuzla::Result::UNKNOWN;',
     '      m_bzla->check_sat(assumptions);'),

    # ---------------- Bitwuzla adapter header (SH) ----------------
    # -- stop() does not disarm: the deadline stays armed after a check (only observable if Bitwuzla asks the terminator outside check_sat; may be equivalent)
    ('timeout: stop does not disarm', SH,
     '    void stop() { armed = false; }',
     '    void stop() {}'),

    # ---------------- Z3 adapter (Z3H) ----------------
    # -- the 0-means-no-limit mapping is inverted: a limit becomes "no limit" and 0 is passed to Z3 as is
    # -- (retargeted to the clamped text; same bug)
    ('timeout: z3 no-limit mapping inverted', Z3H,
     'params.set(":timeout", m_timeout_ms != 0\n',
     'params.set(":timeout", m_timeout_ms == 0\n'),
    # -- Z3 is given seconds, but its timeout is in ms: limits under 1 s become 0, others 1000x too short
    # -- (retargeted to the clamped text; same bug)
    ('timeout: z3 timeout in seconds', Z3H,
     '? std::min(m_timeout_ms, 4294967294u)',
     '? std::min(m_timeout_ms / 1000, 4294967294u)'),
    # -- (new) the clamp is dropped: set_timeout(4294967295) reaches Z3 as its "no limit" value
    ('timeout: z3 clamp removed', Z3H,
     '? std::min(m_timeout_ms, 4294967294u)',
     '? m_timeout_ms'),
    # -- (new) min/max confused: every limit becomes 4294967294 ms (49 days), so Z3 checks are effectively unlimited
    ('timeout: z3 clamp uses max', Z3H,
     '? std::min(m_timeout_ms, 4294967294u)',
     '? std::max(m_timeout_ms, 4294967294u)'),
    # -- set_timeout() only stores the limit: it reaches Z3 only after a reset
    ('timeout: z3 set_timeout does not apply', Z3H,
     '    m_timeout_ms = ms;\n    apply_timeout();\n    return true;',
     '    m_timeout_ms = ms;\n    return true;'),
    # -- set_timeout() reports failure though it limits: BMC warns that the limit is ignored
    ('timeout: z3 set_timeout returns false', Z3H,
     '    apply_timeout();\n    return true;',
     '    apply_timeout();\n    return false;'),
    # -- reset() drops the limit (sets no limit): checks after a reset are unlimited
    ('timeout: z3 reset clears the limit', Z3H,
     '    if (m_timeout_ms != 0)\n      apply_timeout();',
     '    m_timeout_ms = 0;\n    apply_timeout();'),

    # ---------------- Solver interface (SOLH) ----------------
    # -- the default claims success: a solver that cannot limit (Yices2) says it can, so BMC gives no warning
    ('timeout: default set_timeout returns true', SOLH,
     '  virtual bool set_timeout(unsigned ms) { return false; }',
     '  virtual bool set_timeout(unsigned ms) { return true; }'),

    # ---------------- Solver BMC engine (SBH) ----------------
    # -- setTimeout() drops the solver's answer: a solver that cannot limit is reported as limited, so no warning
    ('timeout-bmc: setTimeout ignores the result', SBH,
     '  bool setTimeout(unsigned ms) { return m_new_smt_solver->set_timeout(ms); }',
     '  bool setTimeout(unsigned ms) {\n    m_new_smt_solver->set_timeout(ms);\n    return true;\n  }'),

    # ---------------- BmcPass option (BP) ----------------
    # -- seconds are passed as milliseconds: --horn-bmc-solver-timeout=N limits each check to N ms
    ('timeout-bmc: no seconds to ms conversion', BP,
     '          uint64_t ms = static_cast<uint64_t>(BmcSolverTimeout) * 1000;',
     '          uint64_t ms = static_cast<uint64_t>(BmcSolverTimeout);'),
    # -- off by one: a limit of 1 second is ignored
    ('timeout-bmc: limit of 1 s ignored', BP,
     '        if (BmcSolverTimeout > 0) {',
     '        if (BmcSolverTimeout > 1) {'),
    # -- the warning test is inverted: warns when the limit works, silent when it is ignored
    ('timeout-bmc: cannot-limit warning inverted', BP,
     '          if (!bmc.setTimeout(',
     '          if (bmc.setTimeout('),
    # -- the direct z3 engine silently ignores the option (no warning)
    ('timeout-bmc: no warning for direct z3 engine', BP,
     '        if (BmcSolverTimeout > 0)\n          WARN << "--horn-bmc-solver-timeout is ignored by the direct z3 "\n                  "engine; it applies to --horn-bmc-solver=smt-*";\n',
     ''),
    # -- the option is applied only with Bitwuzla: --horn-bmc-solver=smt-z3 silently runs without a limit
    ('timeout-bmc: limit only for Bitwuzla', BP,
     '        if (BmcSolverTimeout > 0) {',
     '        if (BmcSolverTimeout > 0 && solver_kind == SolverKind::BITWUZLA) {'),
    # -- (new) path BMC silently ignores the option (no warning)
    ('timeout-bmc: no warning for path BMC', BP,
     '      if (BmcSolverTimeout > 0)\n        WARN << "--horn-bmc-solver-timeout applies to mono BMC; path BMC "\n                "uses --horn-bmc-path-timeout";\n',
     ''),
    # -- (new) the path-BMC warning test is inverted: every path BMC run without the option warns, and one with it does not
    ('timeout-bmc: path BMC warning inverted', BP,
     '      if (BmcSolverTimeout > 0)\n        WARN << "--horn-bmc-solver-timeout applies to mono BMC',
     '      if (BmcSolverTimeout == 0)\n        WARN << "--horn-bmc-solver-timeout applies to mono BMC'),
]
MUTANTS += [m for m in MUTANTS_2_2 if not m[0].startswith('timeout-bmc:')]
# -- the option's plumbing is not in units_bitwuzla: MUTATE_MODE=timeout
MUTANTS_BMC = [m for m in MUTANTS_2_2 if m[0].startswith('timeout-bmc:')]

# -- plan 2.3: the opsem vacuity solver (MUTATE_MODE=vacuity), written by an
# -- agent that had not seen the tests
MUTANTS_VAC = [
    # ---------------------------------------------------------------- result mapping (solve)
    # -- smt-bw/smt-z3: an undecided check (UNKNOWN, e.g. a term Bitwuzla refuses) is read as
    # -- unsat: the assertion is reported "passed (unsat)" and vacuity "failed (unsat)" instead
    # -- of "failed (unknown)". Breaks safe failure.
    ('vacuity: unknown maps to unsat', BO,
     '''  case solver::SolverResult::UNSAT:
    return false;
  case solver::SolverResult::UNKNOWN:
  case solver::SolverResult::ERROR:
    break;''',
     '''  case solver::SolverResult::UNKNOWN:
  case solver::SolverResult::UNSAT:
    return false;
  case solver::SolverResult::ERROR:
    break;'''),

    # -- smt-bw/smt-z3: an undecided check is read as sat: vacuity is reported "passed (sat)"
    # -- for an undecided antecedent, and the assertion "failed (sat)" instead of "(unknown)".
    ('vacuity: unknown maps to sat', BO,
     '''  case solver::SolverResult::SAT:
    return true;
  case solver::SolverResult::UNSAT:
    return false;
  case solver::SolverResult::UNKNOWN:
''',
     '''  case solver::SolverResult::SAT:
  case solver::SolverResult::UNKNOWN:
    return true;
  case solver::SolverResult::UNSAT:
    return false;
'''),

    # -- smt-bw: when Bitwuzla's check throws (adapter answers ERROR), the assertion is reported
    # -- "passed (unsat)" instead of "failed (unknown)". z3_solver_impl never answers ERROR, so
    # -- only a Bitwuzla exception during check_sat shows it (hard to trigger without fault
    # -- injection).
    ('vacuity: error maps to unsat', BO,
     '''  case solver::SolverResult::UNKNOWN:
  case solver::SolverResult::ERROR:
    break;
  }''',
     '''  case solver::SolverResult::UNKNOWN:
    break;
  case solver::SolverResult::ERROR:
    return false;
  }'''),

    # -- smt-bw/smt-z3: sat and unsat swapped: reachable assertions fail the vacuity check,
    # -- holding assertions are reported "failed (sat)", failing ones "passed (unsat)".
    ('vacuity: sat and unsat swapped', BO,
     '''  case solver::SolverResult::SAT:
    return true;
  case solver::SolverResult::UNSAT:
    return false;''',
     '''  case solver::SolverResult::SAT:
    return false;
  case solver::SolverResult::UNSAT:
    return true;'''),

    # -- smt-bw/smt-z3: missing return, SAT falls through to UNSAT: every sat answer becomes
    # -- unsat, so every reachable assertion is "vacuity failed (unsat)" and a failing
    # -- assertion is "passed (unsat)"; holding assertions still look right.
    ('vacuity: sat falls through to unsat', BO,
     '''  case solver::SolverResult::SAT:
    return true;
  case solver::SolverResult::UNSAT:''',
     '''  case solver::SolverResult::SAT:
  case solver::SolverResult::UNSAT:'''),

    # -- default z3: solve() dereferences the null generic solver -> crash at the first
    # -- vacuity check; smt-bw/smt-z3: checks go to the (empty) direct Z3 solver, so every
    # -- check is sat: every vacuity "passed", every assertion "failed (sat)".
    ('vacuity: solve dispatch inverted', BO,
     '''boost::tribool Bv2OpSemContext::solve() {
  if (!m_solver)''',
     '''boost::tribool Bv2OpSemContext::solve() {
  if (m_solver)'''),

    # ---------------------------------------------------------------- reset / dedup / add
    # -- smt-bw/smt-z3: the generic solver is never reset, so constraints of earlier checks
    # -- (earlier antecedents, negated consequents) accumulate: after the first passing
    # -- assertion everything is unsat, later vacuity checks "failed (unsat)" and later
    # -- (even failing) assertions "passed (unsat)".
    ('vacuity: reset skips generic solver', BO,
     '''void Bv2OpSemContext::resetSolver() {
  if (m_solver)
    m_solver->reset();
  else
    m_z3_solver->reset();
''',
     '''void Bv2OpSemContext::resetSolver() {
  m_z3_solver->reset();
'''),

    # -- smt-bw/smt-z3: the dedup set is cleared only on the z3 path, so after the first check
    # -- the side conditions and path condition are never re-added after a reset: later checks
    # -- miss them, so an unreachable assertion's vacuity is "passed (sat)" and a holding
    # -- assertion (that needs the path condition) is "failed (sat)".
    ('vacuity: dedup set not cleared on generic reset', BO,
     '''  else
    m_z3_solver->reset();
  m_addedToSolver.clear();
}''',
     '''  else {
    m_z3_solver->reset();
    m_addedToSolver.clear();
  }
}'''),

    # -- EQUIVALENT in answers: smt-bw/smt-z3 skip deduplication, so with
    # -- --horn-bv2-vacuity-check-inc the path condition and side conditions are asserted twice.
    # -- Asserting a formula twice does not change sat/unsat; only time and the SMT-LIB dump
    # -- (duplicated assertions) differ.
    ('vacuity: no dedup for generic solver', BO,
     '''    if (m_solver)
      m_solver->add(e);
    else
      m_z3_solver->assertExpr(e);
    m_addedToSolver.insert(e);''',
     '''    if (m_solver) {
      m_solver->add(e);
    } else {
      m_z3_solver->assertExpr(e);
      m_addedToSolver.insert(e);
    }'''),

    # -- smt-bw: a term Bitwuzla refuses is "recovered from" by resetting, which drops it and
    # -- everything asserted before it; the check is then decided on a weaker formula: an
    # -- undecidable vacuity check is reported "passed (sat)" (or an assertion "failed (sat)")
    # -- instead of "failed (unknown)".
    ('vacuity: refused term dropped by reset', BO,
     '''    if (m_solver)
      m_solver->add(e);
    else''',
     '''    if (m_solver) {
      if (!m_solver->add(e))
        m_solver->reset(); // -- drop what the solver cannot encode
    } else'''),

    # -- smt-bw/smt-z3 with --horn-bv2-vacuity-check-inc: the solver is emptied after every
    # -- check, while the dedup set still lists the path condition, side conditions and
    # -- antecedent, so the incremental assertion check sees only the negated consequent:
    # -- assertions that hold only under the path condition are "failed (sat)". Without -inc
    # -- nothing changes.
    ('vacuity: generic solver reset after each check', BO,
     '''  switch (m_solver->check()) {''',
     '''  solver::SolverResult res = m_solver->check();
  // -- leave the solver empty for the next check
  m_solver->reset();
  switch (res) {'''),

    # -- smt-bw/smt-z3: the dump for an undecided check (-log opsem.dump.incassert,
    # -- incassert.N.smt2) is the unused direct Z3 solver, an empty formula, not the formula
    # -- that was checked. Answers unchanged; only visible in a build with LOG enabled.
    ('vacuity: smtlib dump uses direct z3', BO,
     '''void Bv2OpSemContext::toSmtLib(llvm::raw_ostream &o) {
  if (m_solver)
    m_solver->to_smt_lib(o);
  else
    m_z3_solver->toSmtLib(o);
}''',
     '''void Bv2OpSemContext::toSmtLib(llvm::raw_ostream &o) {
  m_z3_solver->toSmtLib(o);
}'''),

    # ---------------------------------------------------------------- copy constructor
    # -- LIKELY EQUIVALENT: forked contexts drop the generic solver and would check with the
    # -- direct Z3 solver. But the only fork (VCGen computePhiNodeValues) evaluates PHI nodes
    # -- and never reaches doAssert, so no check runs in a fork.
    ('vacuity: copy does not share solver', BO,
     '''      m_z3_simplifier(o.m_z3_simplifier), m_z3_solver(o.m_z3_solver),
      m_solver(o.m_solver) {''',
     '''      m_z3_simplifier(o.m_z3_simplifier), m_z3_solver(o.m_z3_solver) {'''),

    # ---------------------------------------------------------------- dispatch (constructor)
    # -- default (z3) changes: missing break, so the default goes through the generic
    # -- z3_solver_impl (own EZ3, no "QF_ABV" logic) instead of the direct ZSolver. POSSIBLY
    # -- EQUIVALENT in answers (Z3 is complete for these formulas with or without the logic);
    # -- timing and the SMT-LIB dump differ.
    ('vacuity: default falls through to smt-z3', BO,
     '''  case VacSolverKind::Z3:
    break;
  case VacSolverKind::SMT_Z3:''',
     '''  case VacSolverKind::Z3:
  case VacSolverKind::SMT_Z3:'''),

    # -- smt-z3: missing break, so smt-z3 actually runs Bitwuzla (refused terms -> unknown);
    # -- in a build without Bitwuzla, smt-z3 prints "No Bitwuzla found" and exits 1.
    ('vacuity: smt-z3 falls through to smt-bw', BO,
     '''    m_solver = std::make_shared<solver::z3_solver_impl>(efac());
    break;
  case VacSolverKind::SMT_BITWUZLA:''',
     '''    m_solver = std::make_shared<solver::z3_solver_impl>(efac());
  case VacSolverKind::SMT_BITWUZLA:'''),

    # -- smt-bw silently runs Z3 (copy-paste): terms Bitwuzla refuses are decided instead of
    # -- "failed (unknown)", no Bitwuzla warnings/encoding checks; otherwise same answers.
    ('vacuity: smt-bw builds z3 adapter', BO,
     '''    m_solver = std::make_shared<solver::bitwuzla_solver_impl>();''',
     '''    m_solver = std::make_shared<solver::z3_solver_impl>(efac());'''),

    # -- smt-bw: a time limit passed in the wrong unit (meant 60 s, is 60 ms): checks that take
    # -- longer than 60 ms are reported "failed (unknown)" instead of decided. Safe but less
    # -- precise; small fast formulas are unaffected.
    ('vacuity: bitwuzla time limit in wrong unit', BO,
     '''    m_solver = std::make_shared<solver::bitwuzla_solver_impl>();''',
     '''    m_solver = std::make_shared<solver::bitwuzla_solver_impl>(60);'''),

    # ---------------------------------------------------------------- no-Bitwuzla error path
    # -- wrong macro name: even in a build WITH Bitwuzla, smt-bw prints "No Bitwuzla found ..."
    # -- and exits 1.
    ('vacuity: wrong bitwuzla macro', BO,
     '''#ifdef WITH_BITWUZLA
    m_solver = std::make_shared<solver::bitwuzla_solver_impl>();''',
     '''#ifdef HAVE_BITWUZLA
    m_solver = std::make_shared<solver::bitwuzla_solver_impl>();'''),

    # -- build without Bitwuzla: smt-bw prints the error but keeps running with the default
    # -- direct Z3 and exits normally (status 0 / normal results). Only visible in a
    # -- no-Bitwuzla build.
    ('vacuity: no exit without bitwuzla', BO,
     '''           "SeaHorn with BITWUZLA_HOME option!";
    std::exit(1);
''',
     '''           "SeaHorn with BITWUZLA_HOME option!";
'''),

    # -- build without Bitwuzla: smt-bw prints the error but exits with status 0, so scripts
    # -- see success. Only visible in a no-Bitwuzla build.
    ('vacuity: exit status 0 without bitwuzla', BO,
     '''    std::exit(1);
#endif''',
     '''    std::exit(0);
#endif'''),

    # ---------------------------------------------------------------- option
    # -- option name typo: any run with --horn-bv2-vacuity-solver=... fails with "Unknown
    # -- command line argument"; runs without the option are unchanged.
    ('vacuity: option name typo', BO,
     '''    "horn-bv2-vacuity-solver",''',
     '''    "horn-bv2-vacuity-solvers",'''),

    # -- default changes to smt-bw: runs without the option use Bitwuzla (refused terms give
    # -- "failed (unknown)"); in a build without Bitwuzla every opsem run exits 1.
    ('vacuity: default option is smt-bw', BO,
     '''    llvm::cl::init(VacSolverKind::Z3));''',
     '''    llvm::cl::init(VacSolverKind::SMT_BITWUZLA));'''),
]


# -- plan 3.1: Bitwuzla's engine options (MUTATE_MODE=options), written by an
# -- agent that had not seen the tests (mutants_opt.py, 2026-12-01). Not
# -- planted, as equivalent: cl::ZeroOrMore -> cl::Optional (LLVM 18 accepts
# -- a second occurrence anyway); PRODUCE_MODELS set after the settings (every
# -- setting that could change it is refused); write-aiger/write-cnf dropped
# -- from the refusal list (the string branch refuses them too)
MUTANTS_OPT = [
    # -- The option is declared with LLVM's plain string parser, not
    # -- BwOptParser: a bad setting is no longer stopped when the command line
    # -- is parsed. seahorn runs on when no Bitwuzla solver is built, and
    # -- otherwise dies with "LLVM ERROR: --horn-bw-opt ..." (abort) when the
    # -- solver is built, instead of "for the --horn-bw-opt option: ..." exit 1.
    ("options: parse-time check not installed", S,
     r'''static llvm::cl::list<std::string, bool, BwOptParser> BwOpts(''',
     r'''static llvm::cl::list<std::string> BwOpts('''),

    # -- The parser checks the setting but never stores it: every
    # -- --horn-bw-opt reaches the solver as "", so building a Bitwuzla solver
    # -- dies with "--horn-bw-opt '': expected NAME=VALUE".
    ("options: parser drops the value", S,
     r'''    value = arg.str();
    return false;''',
     r'''    return false;'''),

    # -- NAME= with an empty VALUE is accepted: a numeric option is set to 0
    # -- ("seed=" sets the seed to 0, "memory-limit=" is accepted) instead of
    # -- being refused with "expected NAME=VALUE".
    ("options: empty value accepted", S,
     r'''if (eq == std::string::npos || eq == 0 || eq + 1 == setting.size())''',
     r'''if (eq == std::string::npos || eq == 0)'''),

    # -- Short names are accepted ("j=2", "S=cadical", "s=5"), so the same
    # -- option has two spellings, and a later setting under the other name
    # -- is not recognised as a repeat by a reader of the command line.
    ("options: short name accepted", S,
     r'''  if (name != options.lng(o))
    return refuse(std::string("use the long name, ") + options.lng(o));
''',
     r''''''),

    # -- No is_valid() check: an unknown name makes options.option() throw a
    # -- bitwuzla::Exception outside the try block. seahorn aborts with an
    # -- uncaught exception at parse time; the list constructor throws
    # -- bitwuzla::Exception instead of std::invalid_argument.
    ("options: unknown name throws", S,
     r'''  if (!options.is_valid(name))
    return refuse("Bitwuzla has no option '" + name + "'");
''',
     r''''''),

    # -- produce-models is no longer refused: "produce-models=0" is accepted
    # -- and switches models off, so counterexamples have no values.
    ("options: produce-models not refused", S,
     r'''  case Option::PRODUCE_MODELS:
''',
     r''''''),

    # -- time-limit-per is no longer refused: it is set as Bitwuzla's own
    # -- limit, beside --horn-bmc-solver-timeout (and not in the child process
    # -- for quantifiers).
    ("options: time-limit-per not refused", S,
     r'''  case Option::TIME_LIMIT_PER:
    return "the time limit is --horn-bmc-solver-timeout";
''',
     r''''''),

    # -- Wrong case label (DBG_CHECK_UNSAT_CORE for DBG_CHECK_INTERPOLANT):
    # -- "check-interpolant=1" is accepted, and "check-unsat-core=1", which is
    # -- harmless, is refused as an interpolant option.
    ("options: wrong label check-unsat-core for check-interpolant", S,
     r'''case Option::DBG_CHECK_INTERPOLANT:''',
     r'''case Option::DBG_CHECK_UNSAT_CORE:'''),

    # -- Boolean values are case-sensitive: "preprocess=TRUE" or "=False" is
    # -- refused, although the header promises any case.
    ("options: Boolean case-sensitive", S,
     r'''      std::transform(v.begin(), v.end(), v.begin(),
                     [](unsigned char c) { return std::tolower(c); });
''',
     r''''''),

    # -- Anything that is not 1/true sets a Boolean to false: a typo such as
    # -- "preprocess=yes" or "abstraction=on" silently turns the option off
    # -- instead of being refused.
    ("options: Boolean typo taken as false", S,
     r'''      else if (v == "0" || v == "false")
        options.set(o, uint64_t{0});
      else
        return refuse("expected 0, 1, true or false");''',
     r'''      else
        options.set(o, uint64_t{0});'''),

    # -- Numbers parsed with std::stoull instead of the digit loop: "12abc"
    # -- is accepted as 12, " 5" and "+5" as 5, "0x10" as 0, and
    # -- "memory-limit=-1" as 2^64-1 (stoull wraps negatives); only a value
    # -- with no leading number is refused.
    ("options: number parsed with stoull", S,
     r'''      uint64_t n = 0;
      for (char c : value) {
        if (c < '0' || c > '9')
          return refuse("expected a decimal number");
        uint64_t d = static_cast<uint64_t>(c - '0');
        if (n > (std::numeric_limits<uint64_t>::max() - d) / 10)
          return refuse("the number is too large");
        n = 10 * n + d;
      }''',
     r'''      uint64_t n = std::stoull(value);'''),

    # -- Overflow check off by the last digit: 18446744073709551616..9
    # -- (2^64 to 2^64+3) wrap to 0..3 and are accepted
    # -- ("memory-limit=18446744073709551616" sets 0); longer numbers are
    # -- still refused.
    ("options: overflow check off by one digit", S,
     r'''if (n > (std::numeric_limits<uint64_t>::max() - d) / 10)''',
     r'''if (n > std::numeric_limits<uint64_t>::max() / 10)'''),

    # -- Numbers set with Bitwuzla's string setter, which does not check the
    # -- range: "rewrite-level=7", "nthreads=0", "abstraction-bv-size=1" are
    # -- accepted.
    ("options: number set without range check", S,
     r'''      options.set(o, n);''',
     r'''      options.set(name, value);'''),

    # -- Mode branch tests is_str instead of is_mode: every mode option
    # -- ("bv-solver=prop", "sat-solver=cadical") is refused as "string
    # -- options are not supported".
    ("options: modes refused as strings", S,
     r'''} else if (options.is_mode(o)) {''',
     r'''} else if (options.is_str(o)) {'''),

    # -- Only bitwuzla::option::Exception is caught. Range errors
    # -- ("rewrite-level=7") and unknown modes ("bv-solver=foo") throw
    # -- bitwuzla::Exception, which escapes: seahorn aborts at parse time, and
    # -- the list constructor throws bitwuzla::Exception, not
    # -- std::invalid_argument. ("sat-solver=kissat" is still refused.)
    ("options: only option::Exception caught", S,
     r'''  } catch (std::exception &ex) {
    return refuse(ex.what());''',
     r'''  } catch (bitwuzla::option::Exception &ex) {
    return refuse(ex.what());'''),

    # -- Bitwuzla's refusal is swallowed and the setting reported as set:
    # -- "rewrite-level=7", "nthreads=0", "bv-solver=foo" are accepted and
    # -- silently leave the option unchanged.
    ("options: Bitwuzla refusal swallowed", S,
     r'''  } catch (std::exception &ex) {
    return refuse(ex.what());''',
     r'''  } catch (std::exception &) {
    // -- Bitwuzla keeps the option's old value'''),

    # -- The list constructor ignores applySettings()'s answer: a refused
    # -- setting is dropped silently (with the settings after it), and no
    # -- std::invalid_argument is thrown.
    ("options: list constructor ignores refusal", S,
     r'''  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);
  start(time_limit_ms);''',
     r'''  applySettings(settings);
  start(time_limit_ms);'''),

    # -- The list constructor builds the first instance before applying the
    # -- settings (and PRODUCE_MODELS): the first instance has neither the
    # -- user's options nor models; only instances after reset() or the first
    # -- assumption check get them. (With --log=bw.opts the log also runs
    # -- before m_set is filled, and reads past its end.)
    ("options: first instance built before settings", S,
     r'''  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);
  start(time_limit_ms);''',
     r'''  start(time_limit_ms);
  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);'''),

    # -- PRODUCE_MODELS stays in the original constructor only (applySettings
    # -- sets just the user's settings): a solver built from a settings list
    # -- has no models, before or after reset(), so its models have no values.
    ("options: list constructor without models", S,
     r'''  std::string why = applySettings({BwOpts.begin(), BwOpts.end()});
  if (!why.empty())
    llvm::report_fatal_error(llvm::StringRef("--horn-bw-opt " + why));
  start(time_limit_ms);
}

bitwuzla_solver_impl::bitwuzla_solver_impl(
    const std::vector<std::string> &settings, uint64_t time_limit_ms)
    : Solver(), m_marshal(m_tm),
      m_self(std::make_shared<bitwuzla_solver_impl *>(this)) {
  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);
  start(time_limit_ms);
}

std::string
bitwuzla_solver_impl::applySettings(const std::vector<std::string> &settings) {
  // -- options must be set before the Bitwuzla instance is created. Not
  // -- PRODUCE_UNSAT_ASSUMPTIONS: see enableCores()
  m_options.set(Option::PRODUCE_MODELS, true);
''',
     r'''  m_options.set(Option::PRODUCE_MODELS, true);
  std::string why = applySettings({BwOpts.begin(), BwOpts.end()});
  if (!why.empty())
    llvm::report_fatal_error(llvm::StringRef("--horn-bw-opt " + why));
  start(time_limit_ms);
}

bitwuzla_solver_impl::bitwuzla_solver_impl(
    const std::vector<std::string> &settings, uint64_t time_limit_ms)
    : Solver(), m_marshal(m_tm),
      m_self(std::make_shared<bitwuzla_solver_impl *>(this)) {
  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);
  start(time_limit_ms);
}

std::string
bitwuzla_solver_impl::applySettings(const std::vector<std::string> &settings) {
  // -- options must be set before the Bitwuzla instance is created. Not
  // -- PRODUCE_UNSAT_ASSUMPTIONS: see enableCores()
'''),

    # -- The command-line constructor never passes --horn-bw-opt on: seahorn
    # -- accepts and checks the settings, but every Bitwuzla solver runs with
    # -- defaults (--log=bw.opts shows only produce-models=1).
    ("options: command line not applied", S,
     r'''applySettings({BwOpts.begin(), BwOpts.end()})''',
     r'''applySettings({})'''),

    # -- reset() starts again from fresh Options (with models): the user's
    # -- settings are lost on every instance after reset().
    ("options: settings lost after reset", S,
     r'''  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);''',
     r'''  m_options = bitwuzla::Options();
  m_options.set(Option::PRODUCE_MODELS, true);'''),

    # -- enableCores() builds fresh Options (models + unsat assumptions): the
    # -- user's settings are lost from the first check with assumptions on,
    # -- and after any later reset() too.
    ("options: settings lost after enableCores", S,
     r'''  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);''',
     r'''  bitwuzla::Options cores;
  cores.set(Option::PRODUCE_MODELS, true);
  cores.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);
  m_options = cores;'''),

    # -- Each option is applied once, the first time its name appears: a
    # -- later setting of the same name is skipped (not applied, and not
    # -- even checked), so "seed=1 seed=2" leaves seed 1.
    ("options: first setting of a name wins", S,
     r'''  for (const std::string &s : settings) {
    std::string why = setBitwuzlaOption(m_options, s);''',
     r'''  std::unordered_set<std::string> seen;
  for (const std::string &s : settings) {
    // -- each option once
    if (!seen.insert(s.substr(0, s.find('='))).second)
      continue;
    std::string why = setBitwuzlaOption(m_options, s);'''),

    # -- The log prints every Boolean option that is on, not those that
    # -- were set or differ from the default: --log=bw.opts lists
    # -- abstraction=1, preprocess=1, pp-...=1 etc. that nobody set, and
    # -- still omits a default-on option switched off.
    ("options: log prints Booleans that are on", S,
     r'''if (given || b->cur != b->dflt)''',
     r'''if (given || b->cur)'''),

    # -- The log is printed by newInstance() instead of at construction and
    # -- in enableCores(): --log=bw.opts prints the options again after every
    # -- reset(), and twice at the first check with assumptions.
    ("options: log once per instance", S,
     r'''  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "
                              << optionsInUse(m_options, m_set) << "\n");
  m_bzla = newInstance();
  set_timeout(static_cast<unsigned>(
      std::min<uint64_t>(time_limit_ms, std::numeric_limits<unsigned>::max())));
}

bitwuzla_solver_impl::~bitwuzla_solver_impl() = default;

std::unique_ptr<bitwuzla::Bitwuzla> bitwuzla_solver_impl::newInstance() {
''',
     r'''  m_bzla = newInstance();
  set_timeout(static_cast<unsigned>(
      std::min<uint64_t>(time_limit_ms, std::numeric_limits<unsigned>::max())));
}

bitwuzla_solver_impl::~bitwuzla_solver_impl() = default;

std::unique_ptr<bitwuzla::Bitwuzla> bitwuzla_solver_impl::newInstance() {
  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "
                              << optionsInUse(m_options, m_set) << "\n");
'''),

    # ---- review fixes ----------------------------------------------------

    # -- (1) A check that throws no longer loses the instance: the next check
    # -- runs on it although a failed check under assumptions left them
    # -- asserted, so it can answer unsat (or a wrong core) for a formula that
    # -- is sat without them, instead of unknown until reset().
    ("options: failed check keeps the instance", S,
     r'''    if (m_lost.empty())
      m_lost = std::string("a check failed: ") + ex.what();''',
     r''''''),

    # -- (1) Only a failed check under assumptions loses the instance (the
    # -- case the comment names): after a plain check() throws (e.g. a failed
    # -- check-model), later checks still run on that instance instead of
    # -- answering unknown until reset().
    ("options: only failed assumption checks lose the instance", S,
     r'''    if (m_lost.empty())
      m_lost = std::string("a check failed: ") + ex.what();''',
     r'''    if (m_lost.empty() && !assumptions.empty())
      m_lost = std::string("a check failed: ") + ex.what();'''),

    # -- (2) The "only cadical" check tests BV_SOLVER instead of SAT_SOLVER
    # -- (neighbouring mode options): every bv-solver setting, even
    # -- "bv-solver=prop", is refused as "only cadical can be stopped at a time
    # -- limit", and sat-solver is left to Bitwuzla.
    ("options: cadical check on the wrong option", S,
     r'''if (o == Option::SAT_SOLVER && value != "cadical")''',
     r'''if (o == Option::BV_SOLVER && value != "cadical")'''),

    # -- (3) memory-limit cap off by one: the largest value that does not wrap,
    # -- 17592186044415 (MB), is refused although the message says "at most"
    # -- that number.
    ("options: memory-limit cap off by one", S,
     r'''          n > (std::numeric_limits<uint64_t>::max() >> 20))''',
     r'''          n >= (std::numeric_limits<uint64_t>::max() >> 20))'''),

    # -- (3) memory-limit cap computed with MB = 10^6 instead of 2^20: values
    # -- from 17592186044416 to 18446744073709 are accepted, and Bitwuzla's
    # -- n * 2^20 wraps to a tiny limit (checks answer unknown at once).
    ("options: memory-limit cap in decimal MB", S,
     r'''          n > (std::numeric_limits<uint64_t>::max() >> 20))''',
     r'''          n > std::numeric_limits<uint64_t>::max() / 1000000)'''),

    # -- (4) The long-name check runs before the refusal list again: a short
    # -- name of a refused option ("m=0", "T=100") is refused with "use the
    # -- long name, produce-models" instead of the real reason (only the
    # -- reason changes).
    ("options: long name checked before refusal", S,
     r'''  if (const char *why = refusedReason(o))
    return refuse(why);
  if (name != options.lng(o))
    return refuse(std::string("use the long name, ") + options.lng(o));''',
     r'''  if (name != options.lng(o))
    return refuse(std::string("use the long name, ") + options.lng(o));
  if (const char *why = refusedReason(o))
    return refuse(why);'''),

    # -- (5)(6) applySettings() never records which options were set: m_set
    # -- stays all false. The log omits a setting equal to the default
    # -- ("seed=27644437", "preprocess=1"), and "bv-solver=preprop
    # -- prop-nprops=0 prop-nupdates=0" (no limits) is taken as preprop's own
    # -- limits, so no warning.
    ("options: settings not recorded in m_set", S,
     r'''    m_set[static_cast<size_t>(
        m_options.option(s.substr(0, s.find('=')).c_str()))] = true;
''',
     r''''''),

    # -- (5) One of the four branches of optionsInUse() was not updated: a
    # -- numeric setting equal to its default ("seed=27644437",
    # -- "abstraction-bv-size=33") is missing from --log=bw.opts.
    ("options: log ignores m_set for numbers", S,
     r'''if (given || n->cur != n->dflt)''',
     r'''if (n->cur != n->dflt)'''),

    # -- (5) enableCores() logs before switching unsat assumptions on: its
    # -- --log=bw.opts line shows the old options, without
    # -- produce-unsat-assumptions=1, not those the new instance gets.
    ("options: enableCores log before the change", S,
     r'''  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);
  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "
                              << optionsInUse(m_options, m_set) << "\n");''',
     r'''  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "
                              << optionsInUse(m_options, m_set) << "\n");
  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);'''),

    # -- (6) preprop always counts as having its own limits, even when the
    # -- user set them: "bv-solver=preprop prop-nprops=0 prop-nupdates=0"
    # -- with no time limit gets no warning, though an unsat check never ends.
    ("options: preprop limits ignore user settings", S,
     r'''    return bv == "preprop" && !m_set[static_cast<size_t>(o)]''',
     r'''    return bv == "preprop"'''),

    # -- (6) "No step limit" taken as "one of the two limits missing": with
    # -- "bv-solver=prop prop-nprops=1000" (bounded) the warning is still given.
    ("options: one missing limit counts as unbounded", S,
     r'''                       limit(Option::PROP_NPROPS) == 0 &&
                       limit(Option::PROP_NUPDATES) == 0;''',
     r'''                       (limit(Option::PROP_NPROPS) == 0 ||
                        limit(Option::PROP_NUPDATES) == 0);'''),

    # -- (6) The warning is never marked as given: an unbounded local search
    # -- without a time limit warns at every check, not once.
    ("options: unbounded warning at every check", S,
     r'''    m_warned_unbounded = true;
''',
     r''''''),
]

# -- plan 3.2: local search's budget (MUTATE_MODE=localsearch), written by an
# -- agent that had not seen the tests
# -- (~/builds/seahorn/results/step-3.2-2026-12-01/mutants_ls.py); filled in
# -- (20, revised after the early review; the header of that file lists the
# -- equivalent ones left out)
MUTANTS_LS = [
    # -- Wrong mode compared (preprop for prop): bv-solver=prop gets no budget,
    # -- so with no time limit an unsat check never ends (and the "no step
    # -- limit and no time limit" warning is given); with a time limit it is
    # -- unknown only at the limit. bv-solver=preprop instead shows
    # -- prop-nprops=10000 prop-nupdates=2000000 in --log=bw.opts (its answers
    # -- do not change: Bitwuzla gives preprop that budget itself).
    ("localsearch: budget for preprop instead of prop", S,
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {''',
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "preprop") {'''),

    # -- Budget for preprop too: bv-solver=preprop logs prop-nprops=10000
    # -- prop-nupdates=2000000 for each limit not set (the clean code logs
    # -- neither). Only the log shows it: preprop's answers and the warning do
    # -- not change, since Bitwuzla sets the same budget for preprop.
    ("localsearch: budget for preprop too", S,
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {''',
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "prop" ||
      m_options.get_mode(Option::BV_SOLVER) == "preprop") {'''),

    # -- The mode test is forgotten: every solver gets the budget for each
    # -- limit not set, so --log=bw.opts for the default (bitblast) shows
    # -- "produce-models=1 prop-nprops=10000 prop-nupdates=2000000", and the
    # -- same for preprop. Answers do not change (bitblast never runs local
    # -- search).
    ("localsearch: budget for every bv-solver", S,
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }''',
     r'''  if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
    m_options.set(Option::PROP_NPROPS, uint64_t{10000});
  if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
    m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});'''),

    # -- Braces dropped, so the mode test guards only prop-nprops: every
    # -- solver with prop-nupdates not set gets prop-nupdates=2000000. The
    # -- default (bitblast) logs "produce-models=1 prop-nupdates=2000000", and
    # -- preprop logs it too. bv-solver=prop and all answers are unchanged.
    ("localsearch: mode test on prop-nprops only", S,
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }''',
     r'''  if (m_options.get_mode(Option::BV_SOLVER) == "prop")
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
  if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
    m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});'''),

    # -- The prop-nprops test is dropped: a prop-nprops the user set is
    # -- overwritten. "bv-solver=prop prop-nprops=2000" (the fuzzers'
    # -- configuration E) logs prop-nprops=10000; "prop-nprops=0
    # -- prop-nupdates=0" with no time limit gets no warning, and an unsat
    # -- check ends unknown instead of running unbounded.
    ("localsearch: prop-nprops test dropped", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});''',
     r'''    m_options.set(Option::PROP_NPROPS, uint64_t{10000});'''),

    # -- The prop-nupdates test is dropped: a prop-nupdates the user set is
    # -- overwritten. "bv-solver=prop prop-nupdates=500" logs
    # -- prop-nupdates=2000000; "prop-nprops=0 prop-nupdates=0" with no time
    # -- limit gets no warning, and an unsat check ends unknown instead of
    # -- running unbounded.
    ("localsearch: prop-nupdates test dropped", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});''',
     r'''    m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});'''),

    # -- The two m_set tests swapped: each limit is set when the other was not
    # -- set. Neither or both set: unchanged. "bv-solver=prop prop-nprops=500"
    # -- logs prop-nprops=10000 (500 overwritten) and no prop-nupdates;
    # -- "prop-nupdates=0" alone logs prop-nupdates=2000000 (0 overwritten)
    # -- and no prop-nprops.
    ("localsearch: set-tests swapped", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});''',
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});'''),

    # -- Copy-paste: the prop-nupdates test looks at prop-nprops's flag.
    # -- "bv-solver=prop prop-nprops=0" alone leaves prop-nupdates at 0, so
    # -- with no time limit the warning is given and an unsat check never ends
    # -- (it should stop at 2000000 updates); "prop-nprops=500" alone logs no
    # -- prop-nupdates; "prop-nupdates=500" alone logs prop-nupdates=2000000
    # -- (500 overwritten).
    ("localsearch: prop-nupdates test reads prop-nprops's flag", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])''',
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])'''),

    # -- Copy-paste the other way: the prop-nprops test looks at
    # -- prop-nupdates's flag. "bv-solver=prop prop-nupdates=0" alone leaves
    # -- prop-nprops at 0, so with no time limit the warning is given and an
    # -- unsat check never ends (it should stop at 10000 propagations);
    # -- "prop-nupdates=500" alone logs no prop-nprops; "prop-nprops=500"
    # -- alone logs prop-nprops=10000 (500 overwritten).
    ("localsearch: prop-nprops test reads prop-nupdates's flag", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])''',
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])'''),

    # -- "Not set" tested by value instead of m_set: a limit set to 0 (no
    # -- limit, on purpose) counts as not set, so unlimited local search is
    # -- impossible. "bv-solver=prop prop-nprops=0 prop-nupdates=0" logs
    # -- prop-nprops=10000 prop-nupdates=2000000, gets no warning, and an
    # -- unsat check ends unknown instead of running to the time limit;
    # -- "prop-nupdates=0" alone logs prop-nupdates=2000000. Nonzero limits:
    # -- unchanged.
    ("localsearch: limit set to 0 counts as not set", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});''',
     r'''    if (m_options.get(Option::PROP_NPROPS) == 0)
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (m_options.get(Option::PROP_NUPDATES) == 0)
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});'''),

    # -- Only the propagation limit is set: --log=bw.opts for bv-solver=prop
    # -- shows prop-nprops=10000 but no prop-nupdates, and local search stops
    # -- only at 10000 propagations. "prop-nprops=0" alone leaves both limits
    # -- 0: with no time limit the warning is given and an unsat check never
    # -- ends.
    ("localsearch: prop-nupdates budget missing", S,
     r'''      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});''',
     r'''      m_options.set(Option::PROP_NPROPS, uint64_t{10000});'''),

    # -- Only the update limit is set: --log=bw.opts for bv-solver=prop shows
    # -- prop-nupdates=2000000 but no prop-nprops, and local search stops only
    # -- at 2000000 updates. "prop-nupdates=0" alone leaves both limits 0:
    # -- with no time limit the warning is given and an unsat check never
    # -- ends.
    ("localsearch: prop-nprops budget missing", S,
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])''',
     r'''    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])'''),

    # -- The two numbers swapped: --log=bw.opts shows prop-nprops=2000000
    # -- prop-nupdates=10000. Local search stops after 10000 cone updates, far
    # -- sooner than preprop's first phase, so a bug that the real budget finds
    # -- (sat) can be unknown.
    ("localsearch: budget numbers swapped", S,
     r'''      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});''',
     r'''      m_options.set(Option::PROP_NPROPS, uint64_t{2000000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{10000});'''),

    # -- The budget is set after m_unbounded_search is computed: bv-solver=prop
    # -- with neither limit set (or only one, set to 0) and no time limit gives
    # -- the warning "Bitwuzla's local search has no step limit and no time
    # -- limit, so a check that is unsat never ends" at the first check,
    # -- though every check ends (unknown at the budget). The log and the
    # -- answers are right.
    ("localsearch: budget after the warning's limit check", S,
     r'''  // -- local search alone (bv-solver=prop) has no step limit by default, so
  // -- with no time limit (SeaHorn's default) a check it cannot decide would
  // -- never end. Each limit not set gets the value preprop gives its local
  // -- search (option.cpp:852-864), so a check that uses the budget up is
  // -- unknown. A time limit does not lift it: every instance gets the same
  // -- options, and the first is built before SeaHorn sets the limit
  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }
  // -- local search proves unsat only when an assertion's known bits make
  // -- it false (ls.cpp:715-721); otherwise it stops at a step limit or at
  // -- the terminator (bv_prop_solver.cpp:100-107). preprop gets limits of
  // -- its own unless they are set (option.cpp:852-864)
  const std::string &bv = m_options.get_mode(Option::BV_SOLVER);
  auto limit = [&](Option o) -> uint64_t {
    return bv == "preprop" && !m_set[static_cast<size_t>(o)] ? 1
                                                             : m_options.get(o);
  };
  m_unbounded_search = (bv == "prop" || bv == "preprop") &&
                       limit(Option::PROP_NPROPS) == 0 &&
                       limit(Option::PROP_NUPDATES) == 0;''',
     r'''  // -- local search proves unsat only when an assertion's known bits make
  // -- it false (ls.cpp:715-721); otherwise it stops at a step limit or at
  // -- the terminator (bv_prop_solver.cpp:100-107). preprop gets limits of
  // -- its own unless they are set (option.cpp:852-864)
  const std::string &bv = m_options.get_mode(Option::BV_SOLVER);
  auto limit = [&](Option o) -> uint64_t {
    return bv == "preprop" && !m_set[static_cast<size_t>(o)] ? 1
                                                             : m_options.get(o);
  };
  m_unbounded_search = (bv == "prop" || bv == "preprop") &&
                       limit(Option::PROP_NPROPS) == 0 &&
                       limit(Option::PROP_NUPDATES) == 0;
  // -- local search alone (bv-solver=prop) has no step limit by default, so
  // -- with no time limit (SeaHorn's default) a check it cannot decide would
  // -- never end. Each limit not set gets the value preprop gives its local
  // -- search (option.cpp:852-864), so a check that uses the budget up is
  // -- unknown. A time limit does not lift it: every instance gets the same
  // -- options, and the first is built before SeaHorn sets the limit
  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }'''),

    # -- The budget is set in start() after the first instance is built: that
    # -- instance has no budget, so with bv-solver=prop, neither limit set and
    # -- no time limit, its unsat checks never end (with a limit, unknown only
    # -- at it), and the warning is given. The construction log line has no
    # -- prop-nprops or prop-nupdates; instances after reset() or the first
    # -- check with assumptions get the budget (enableCores()'s log line shows
    # -- it).
    ("localsearch: budget after the first instance", S,
     r'''  // -- local search alone (bv-solver=prop) has no step limit by default, so
  // -- with no time limit (SeaHorn's default) a check it cannot decide would
  // -- never end. Each limit not set gets the value preprop gives its local
  // -- search (option.cpp:852-864), so a check that uses the budget up is
  // -- unknown. A time limit does not lift it: every instance gets the same
  // -- options, and the first is built before SeaHorn sets the limit
  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }
  // -- local search proves unsat only when an assertion's known bits make
  // -- it false (ls.cpp:715-721); otherwise it stops at a step limit or at
  // -- the terminator (bv_prop_solver.cpp:100-107). preprop gets limits of
  // -- its own unless they are set (option.cpp:852-864)
  const std::string &bv = m_options.get_mode(Option::BV_SOLVER);
  auto limit = [&](Option o) -> uint64_t {
    return bv == "preprop" && !m_set[static_cast<size_t>(o)] ? 1
                                                             : m_options.get(o);
  };
  m_unbounded_search = (bv == "prop" || bv == "preprop") &&
                       limit(Option::PROP_NPROPS) == 0 &&
                       limit(Option::PROP_NUPDATES) == 0;
  return "";
}

void bitwuzla_solver_impl::start(uint64_t time_limit_ms) {
  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "
                              << optionsInUse(m_options, m_set) << "\n");
  m_bzla = newInstance();''',
     r'''  // -- local search proves unsat only when an assertion's known bits make
  // -- it false (ls.cpp:715-721); otherwise it stops at a step limit or at
  // -- the terminator (bv_prop_solver.cpp:100-107). preprop gets limits of
  // -- its own unless they are set (option.cpp:852-864)
  const std::string &bv = m_options.get_mode(Option::BV_SOLVER);
  auto limit = [&](Option o) -> uint64_t {
    return bv == "preprop" && !m_set[static_cast<size_t>(o)] ? 1
                                                             : m_options.get(o);
  };
  m_unbounded_search = (bv == "prop" || bv == "preprop") &&
                       limit(Option::PROP_NPROPS) == 0 &&
                       limit(Option::PROP_NUPDATES) == 0;
  return "";
}

void bitwuzla_solver_impl::start(uint64_t time_limit_ms) {
  LOG("bw.opts", llvm::errs() << "Bitwuzla options: "
                              << optionsInUse(m_options, m_set) << "\n");
  m_bzla = newInstance();
  // -- local search alone (bv-solver=prop) has no step limit by default, so
  // -- with no time limit (SeaHorn's default) a check it cannot decide would
  // -- never end. Each limit not set gets the value preprop gives its local
  // -- search (option.cpp:852-864), so a check that uses the budget up is
  // -- unknown. A time limit does not lift it: every instance gets the same
  // -- options, and the first is built before SeaHorn sets the limit
  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }'''),

    # -- The budget is set only by the --horn-bw-opt constructor (the one
    # -- seahorn uses), after applySettings(): a solver built from a settings
    # -- list (bitwuzla_solver_impl(settings, ms)) with bv-solver=prop has no
    # -- budget, so its unsat checks never end without a time limit, the
    # -- warning is given, and the log has no prop-nprops/prop-nupdates. In
    # -- seahorn the budget is there, but the warning is still given when
    # -- neither limit is set (m_unbounded_search was computed before it).
    ("localsearch: budget only for --horn-bw-opt", S,
     r'''    llvm::report_fatal_error(llvm::StringRef("--horn-bw-opt " + why));
  start(time_limit_ms);
}

bitwuzla_solver_impl::bitwuzla_solver_impl(
    const std::vector<std::string> &settings, uint64_t time_limit_ms)
    : Solver(), m_marshal(m_tm),
      m_self(std::make_shared<bitwuzla_solver_impl *>(this)) {
  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);
  start(time_limit_ms);
}

std::string
bitwuzla_solver_impl::applySettings(const std::vector<std::string> &settings) {
  // -- options must be set before the Bitwuzla instance is created. Not
  // -- PRODUCE_UNSAT_ASSUMPTIONS: see enableCores()
  m_options.set(Option::PRODUCE_MODELS, true);
  m_set.assign(static_cast<size_t>(Option::NUM_OPTS), false);
  for (const std::string &s : settings) {
    std::string why = setBitwuzlaOption(m_options, s);
    if (!why.empty())
      return why;
    m_set[static_cast<size_t>(
        m_options.option(s.substr(0, s.find('=')).c_str()))] = true;
  }
  // -- local search alone (bv-solver=prop) has no step limit by default, so
  // -- with no time limit (SeaHorn's default) a check it cannot decide would
  // -- never end. Each limit not set gets the value preprop gives its local
  // -- search (option.cpp:852-864), so a check that uses the budget up is
  // -- unknown. A time limit does not lift it: every instance gets the same
  // -- options, and the first is built before SeaHorn sets the limit
  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }''',
     r'''    llvm::report_fatal_error(llvm::StringRef("--horn-bw-opt " + why));
  // -- local search alone (bv-solver=prop) has no step limit by default, so
  // -- with no time limit (SeaHorn's default) a check it cannot decide would
  // -- never end. Each limit not set gets the value preprop gives its local
  // -- search (option.cpp:852-864), so a check that uses the budget up is
  // -- unknown. A time limit does not lift it: every instance gets the same
  // -- options, and the first is built before SeaHorn sets the limit
  if (m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{10000});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{2000000});
  }
  start(time_limit_ms);
}

bitwuzla_solver_impl::bitwuzla_solver_impl(
    const std::vector<std::string> &settings, uint64_t time_limit_ms)
    : Solver(), m_marshal(m_tm),
      m_self(std::make_shared<bitwuzla_solver_impl *>(this)) {
  std::string why = applySettings(settings);
  if (!why.empty())
    throw std::invalid_argument("--horn-bw-opt " + why);
  start(time_limit_ms);
}

std::string
bitwuzla_solver_impl::applySettings(const std::vector<std::string> &settings) {
  // -- options must be set before the Bitwuzla instance is created. Not
  // -- PRODUCE_UNSAT_ASSUMPTIONS: see enableCores()
  m_options.set(Option::PRODUCE_MODELS, true);
  m_set.assign(static_cast<size_t>(Option::NUM_OPTS), false);
  for (const std::string &s : settings) {
    std::string why = setBitwuzlaOption(m_options, s);
    if (!why.empty())
      return why;
    m_set[static_cast<size_t>(
        m_options.option(s.substr(0, s.find('=')).c_str()))] = true;
  }'''),

    # -- The warning's test drops prop (as if the budget made prop always
    # -- bounded): "bv-solver=prop prop-nprops=0 prop-nupdates=0" with no time
    # -- limit gets no warning, though an unsat check never ends. preprop with
    # -- both limits 0 still warns.
    ("localsearch: unbounded warning dropped for prop", S,
     r'''  m_unbounded_search = (bv == "prop" || bv == "preprop") &&''',
     r'''  m_unbounded_search = bv == "preprop" &&'''),

    # -- A time limit lifts the budget (set_timeout() resets the limits that
    # -- were not set to 0, "the time limit stops it anyway"). Options are
    # -- fixed when an instance is built, so the first instance keeps the
    # -- budget, but with bv-solver=prop and a time limit every instance after
    # -- reset() and the first check with assumptions has none: its checks
    # -- run to the time limit instead of ending unknown at the budget, and
    # -- enableCores()'s --log=bw.opts line has no prop-nprops/prop-nupdates.
    # -- If the limit is later set back to 0, those instances search
    # -- unbounded, with no warning.
    ("localsearch: time limit lifts the budget", S,
     r'''  m_timeout_ms = ms;
  return true;''',
     r'''  m_timeout_ms = ms;
  // -- with a time limit, local search alone may search until it
  if (ms != 0 && m_options.get_mode(Option::BV_SOLVER) == "prop") {
    if (!m_set[static_cast<size_t>(Option::PROP_NPROPS)])
      m_options.set(Option::PROP_NPROPS, uint64_t{0});
    if (!m_set[static_cast<size_t>(Option::PROP_NUPDATES)])
      m_options.set(Option::PROP_NUPDATES, uint64_t{0});
  }
  return true;'''),

    # -- The help text is not updated: "seahorn --help" describes
    # -- --horn-bw-opt without the local-search sentence, so it does not say
    # -- that bv-solver=prop stops at a budget, nor how to lift it.
    ("localsearch: help text not updated", S,
     r'''                   "bv-solver=preprop (repeatable). Local search alone "
                   "(bv-solver=prop) gets preprop's budget for each of "
                   "prop-nprops and prop-nupdates not set, even with a time "
                   "limit; set both to 0 for no step limit"),''',
     r'''                   "bv-solver=preprop (repeatable)"),'''),

    # -- The help text keeps the first design's rule: "seahorn --help" says
    # -- prop gets preprop's budget "unless prop-nprops or prop-nupdates is
    # -- set", though with only one set the other still gets preprop's value
    # -- (behaviour unchanged; only the text is wrong).
    ("localsearch: help text says either limit lifts the budget", S,
     r'''                   "(bv-solver=prop) gets preprop's budget for each of "
                   "prop-nprops and prop-nupdates not set, even with a time "''',
     r'''                   "(bv-solver=prop) gets preprop's budget unless "
                   "prop-nprops or prop-nupdates is set, even with a time "'''),
]

# -- plan 3.3: cores of assertions (MUTATE_MODE=cores), written by an agent
# -- that had not seen the tests
# -- (~/builds/seahorn/results/step-3.3-2026-12-16/mutants_cores_v2.py: 41,
# -- the first 25 revised for the code after the fresh review, copied
# -- unchanged; its comments say which ones only a unit test can see)
MUTANTS_CORES = [
    # ---------------------------------------------------------------- Solver.hh
    # -- The base class claims every solver gives cores of assertions. With
    # -- smt-z3 and --log=bmc_core, the engine checks again and Z3's
    # -- unsat_core() after a plain check is empty, so the reason becomes
    # -- "the solver gave an empty core" instead of "this solver gives no
    # -- cores of assertions"; a unit test of z3_solver_impl sees true.
    ("cores: default enable answers true", "include/seahorn/Expr/Smt/Solver.hh",
     r'''virtual bool enable_assertion_cores() { return false; }''',
     r'''virtual bool enable_assertion_cores() { return true; }'''),

    # ------------------------------------------------- BitwuzlaSolverImpl.cc
    # -- enable_assertion_cores() forgets changed(): the old UNSAT answer stays
    # -- "current". unsat_core() straight after enable (no check) asks the
    # -- fresh, never-checked instance, which throws, so it gives every
    # -- assertion (with an error) instead of the "needs the last check to be
    # -- unsat" error and nothing; a model taken before stays usable on the
    # -- new instance. Equivalent in the sea flow (a check always follows).
    ("cores: enable keeps old answer alive", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''bool bitwuzla_solver_impl::enable_assertion_cores() {
  changed();
  enableCores();''',
     r'''bool bitwuzla_solver_impl::enable_assertion_cores() {
  enableCores();'''),

    # -- enable_assertion_cores() forgets to turn on unsat cores in Bitwuzla.
    # -- get_unsat_core() then throws (option off), so the core is every
    # -- assertion and "no unsat core from Bitwuzla" is logged: CORE lists all
    # -- n constraints (k == n) on every unsat run. Equivalent only if an
    # -- earlier check_with_assumptions already turned cores on.
    ("cores: enable without unsat cores option", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  changed();
  enableCores();
  m_assertion_cores = true;''',
     r'''  changed();
  m_assertion_cores = true;'''),

    # -- enable_assertion_cores() does not remember the request, so
    # -- unsat_core() after the plain re-check gives nothing: the engine says
    # -- "the solver gave an empty core", no CORE lines, NO-CORE in the file.
    ("cores: enable forgets the request", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  enableCores();
  m_assertion_cores = true;
  return true;''',
     r'''  enableCores();
  return true;'''),

    # -- The membership test is inverted: every term of a real core counts
    # -- as "not asserted", so each good core is rejected, an error is logged
    # -- and the core is every assertion (k == n distinct constraints).
    ("cores: membership test inverted", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''          return asserted.count(t) != 0;''',
     r'''          return asserted.count(t) == 0;'''),

    # -- No dedupe: count() instead of erase(), so an assertion added twice
    # -- (same term) is listed twice in the core. Observable only when the
    # -- same formula is asserted more than once (k can then exceed the
    # -- number of distinct constraints; duplicate CORE lines).
    ("cores: core term listed per assertion", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''        if (in.erase(m_terms[i]))''',
     r'''        if (in.count(m_terms[i]))'''),

    # -- Off-by-one: the mapping loop starts at 1, so the first assertion is
    # -- never in the core even when Bitwuzla names it. If it is needed, the
    # -- printed core is sat on its own (CORE-SAT from the Z3 check), else k
    # -- is one smaller. Survives if the first assertion is never needed.
    ("cores: first assertion skipped", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''      for (size_t i = 0, n = m_terms.size(); i < n; ++i)
        if (in.erase(m_terms[i]))''',
     r'''      for (size_t i = 1, n = m_terms.size(); i < n; ++i)
        if (in.erase(m_terms[i]))'''),

    # -- Wrong scope handling: only the assertions of the innermost push()
    # -- scope are mapped, so needed assertions from outer scopes are
    # -- dropped (the core can be sat alone). Equivalent in Mono BMC, which
    # -- never pushes; a unit test with push() sees it.
    ("cores: core from innermost scope only", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''      for (size_t i = 0, n = m_terms.size(); i < n; ++i)
        if (in.erase(m_terms[i]))''',
     r'''      for (size_t i = m_scopes.empty() ? 0 : m_scopes.back().num_assertions,
                  n = m_terms.size();
           i < n; ++i)
        if (in.erase(m_terms[i]))'''),

    # -- Missing return after the good core: it falls through to the error
    # -- and the fallback, so the core is Bitwuzla's core followed by every
    # -- assertion (duplicates, k > n possible) and a false error is logged.
    ("cores: good core falls into fallback", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''        if (in.erase(m_terms[i]))
          out.push_back(m_assertions[i]);
      return;
    }''',
     r'''        if (in.erase(m_terms[i]))
          out.push_back(m_assertions[i]);
    }'''),

    # -- Wrong fallback: when Bitwuzla's core is empty, foreign or throws,
    # -- nothing is given instead of every assertion, so the engine reports
    # -- "the solver gave an empty core". Observable only when the fallback
    # -- runs, which a correct Bitwuzla 0.9.1 rarely triggers (an empty core,
    # -- or a term that preprocessing did not trace back): may survive.
    ("cores: fallback gives nothing", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  std::unordered_set<bitwuzla::Term> seen;
  for (size_t i = 0, n = m_terms.size(); i < n; ++i)
    if (seen.insert(m_terms[i]).second)
      out.push_back(m_assertions[i]);
}''',
     r'''}'''),

    # -- The request guard is dropped: after any UNSAT plain check,
    # -- unsat_core() gives a core of assertions even without
    # -- enable_assertion_cores() (with cores off, get_unsat_core throws, so
    # -- every assertion plus an error) instead of nothing. Equivalent in the
    # -- sea flow; a unit test of the plain-check contract sees it.
    ("cores: assertion core without request", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_assumptions.empty()) {
    if (m_assertion_cores)
      assertionCore(out);
    return;
  }''',
     r'''  if (m_assumptions.empty()) {
    assertionCore(out);
    return;
  }'''),

    # -- The core of assertions is also given after check_with_assumptions:
    # -- with cores of assertions on, an UNSAT assumption check's core mixes
    # -- assertions in (Bitwuzla's core holds the assumption terms, so the
    # -- assertion part falls back to every assertion with an error) before
    # -- the assumption core. Breaks "after check_with_assumptions, the
    # -- assumption core, as before". Equivalent in Mono BMC.
    ("cores: assertion core after assumptions too", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_assumptions.empty()) {
    if (m_assertion_cores)
      assertionCore(out);
    return;
  }''',
     r'''  if (m_assertion_cores)
    assertionCore(out);
  if (m_assumptions.empty())
    return;'''),

    # -- reset() keeps the request: after reset(), a plain UNSAT check's
    # -- unsat_core() gives every assertion (cores are off, so
    # -- get_unsat_core throws and an error is logged) instead of nothing.
    # -- Equivalent in the sea flow; a unit test of reset() sees it.
    ("cores: reset keeps the request", "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_cores = false;
  m_assertion_cores = false;
''',
     r'''  m_cores = false;
'''),

    # ------------------------------------------------------------ SolverBmc.cc
    # -- The guard tests "not sat" instead of "unsat": after an UNKNOWN (or
    # -- before solve()), unsatCore() turns cores on and checks again, and
    # -- may give a core or a "with cores on, the check answered ..." reason
    # -- instead of "the last answer was not unsat". Equivalent through sea
    # -- (BmcPass calls it only after UNSAT); a unit test sees it.
    ("cores: engine core after unknown", "lib/seahorn/SolverBmc.cc",
     r'''  if (m_result != solver::SolverResult::UNSAT)
    return "the last answer was not unsat";''',
     r'''  if (m_result == solver::SolverResult::SAT)
    return "the last answer was not unsat";'''),

    # -- Missing step: no second check, the first answer is reused. Turning
    # -- cores on ended the life of the first answer's core, so unsat_core()
    # -- logs an error and gives nothing: "the solver gave an empty core", no
    # -- CORE lines, NO-CORE in the check file on every unsat smt-bw run.
    ("cores: engine skips second check", "lib/seahorn/SolverBmc.cc",
     r'''  solver::SolverResult r = m_new_smt_solver->check();''',
     r'''  solver::SolverResult r = m_result;'''),

    # -- Wrong order: checks again first (limited, limit restored), then
    # -- turns cores on. The enable ends the life of the check's answer, so
    # -- (as above) the core is empty for smt-bw: "the solver gave an empty
    # -- core", no CORE lines, NO-CORE in the check file. smt-z3 is unchanged
    # -- apart from an extra check (time only).
    ("cores: engine enables after check", "lib/seahorn/SolverBmc.cc",
     r'''  if (!m_new_smt_solver->enable_assertion_cores())
    return "this solver gives no cores of assertions";
  unsigned limit = timeout_ms;
  if (m_timeout_ms > 0 && (limit == 0 || m_timeout_ms < limit))
    limit = m_timeout_ms;
  m_new_smt_solver->set_timeout(limit);
  solver::SolverResult r = m_new_smt_solver->check();
  m_new_smt_solver->set_timeout(m_timeout_ms);''',
     r'''  unsigned limit = timeout_ms;
  if (m_timeout_ms > 0 && (limit == 0 || m_timeout_ms < limit))
    limit = m_timeout_ms;
  m_new_smt_solver->set_timeout(limit);
  solver::SolverResult r = m_new_smt_solver->check();
  m_new_smt_solver->set_timeout(m_timeout_ms);
  if (!m_new_smt_solver->enable_assertion_cores())
    return "this solver gives no cores of assertions";'''),

    # -- Replaces instead of appending: what the caller had in out is lost.
    # -- Equivalent through sea (BmcPass passes an empty vector); a unit test
    # -- that passes a non-empty vector sees it.
    ("cores: engine overwrites out", "lib/seahorn/SolverBmc.cc",
     r'''  out.insert(out.end(), core.begin(), core.end());''',
     r'''  out = core;'''),

    # -------------------------------------------------------------- BmcPass.cc
    # -- Swapped branch: with a core, a "no unsat core: " warning with an
    # -- empty reason and no CORE lines; with no core (e.g. smt-z3), an empty
    # -- CORE BEGIN/CORE END block, which reads as "nothing is needed".
    ("cores: print branch swapped", "lib/seahorn/BmcPass.cc",
     r'''    if (why.empty()) {
      printCore(core);''',
     r'''    if (!why.empty()) {
      printCore(core);'''),

    # -- Output format slip (now in the shared printCore, so both engines):
    # -- constraints separated by spaces, not newlines, so they share one
    # -- line and "CORE END" follows the last one on that line; not one
    # -- constraint per line. Seen with --log=bmc_core on z3 and smt-bw.
    ("cores: constraints on one line", "lib/seahorn/BmcPass.cc",
     r'''      if (printsWithin(c, MaxCorePrintNodes, size))
        errs() << *c << "\n";''',
     r'''      if (printsWithin(c, MaxCorePrintNodes, size))
        errs() << *c << " ";'''),

    # -- The check file is truncated, not appended to: each run (each
    # -- function) overwrites FILE, so only the last line survives when
    # -- several runs share one file.
    ("cores: check file truncated", "lib/seahorn/BmcPass.cc",
     r'''                             llvm::sys::fs::OF_Append | llvm::sys::fs::OF_Text);''',
     r'''                             llvm::sys::fs::OF_Text);'''),

    # -- Missing return after NO-CORE: Z3 then checks the empty core, which
    # -- is sat, so FILE gets a second line "CORE-SAT 0 of N T ms" after the
    # -- NO-CORE line (e.g. on every smt-z3 run).
    ("cores: NO-CORE falls through", "lib/seahorn/BmcPass.cc",
     r'''      log << "NO-CORE " << ms << " ms " << why << "\n";
      return;
    }''',
     r'''      log << "NO-CORE " << ms << " ms " << why << "\n";
    }'''),

    # -- k and n swapped: "CORE-UNSAT 8 of 2" instead of "CORE-UNSAT 2 of 8".
    ("cores: k and n swapped", "lib/seahorn/BmcPass.cc",
     r'''        << " " << core.size() << " of "
        << ExprSet(bmc.getFormula().begin(), bmc.getFormula().end()).size()
        << " " << ms << " ms\n";''',
     r'''        << " "
        << ExprSet(bmc.getFormula().begin(), bmc.getFormula().end()).size()
        << " of " << core.size() << " " << ms << " ms\n";'''),

    # -- Wrong result mapping of Z3's verdict: a good core is logged as
    # -- CORE-SAT, a bad one as CORE-UNSAT.
    ("cores: Z3 verdict labels swapped", "lib/seahorn/BmcPass.cc",
     r'''    log << (r == SolverResult::UNSAT ? "CORE-UNSAT"
            : r == SolverResult::SAT ? "CORE-SAT"''',
     r'''    log << (r == SolverResult::SAT ? "CORE-UNSAT"
            : r == SolverResult::UNSAT ? "CORE-SAT"'''),

    # -- Option name typo: --horn-bmc-check-core is no longer known, so sea
    # -- fails on the command line (unknown option) wherever it is passed.
    ("cores: option name typo", "lib/seahorn/BmcPass.cc",
     r'''    "horn-bmc-check-core",''',
     r'''    "horn-bmc-check-cores",'''),

    # -- Wrong condition at the call: the core is asked for after any answer
    # -- that is not sat, so an UNKNOWN run with --log=bmc_core warns "no
    # -- unsat core: the last answer was not unsat" and writes a NO-CORE
    # -- line, where nothing should be printed or written.
    ("cores: core asked after unknown", "lib/seahorn/BmcPass.cc",
     r'''    LOG("bmc_core", if (res == SolverResult::UNSAT) printSolverCore(bmc));''',
     r'''    LOG("bmc_core", if (res != SolverResult::SAT) printSolverCore(bmc));'''),

    # ======================================================================
    # v2: bugs in the code added after the review (change-src-2.diff).
    # "Slow re-check" below means a formula whose check with cores on takes
    # longer than the limit in force (e.g. a*c == c*b from a == b).
    # ======================================================================

    # ------------------------------------------- the limit (SolverBmc.hh/.cc)
    # -- setTimeout() no longer records its limit, so m_timeout_ms stays 0:
    # -- the core's checks ignore --horn-bmc-solver-timeout (only the core
    # -- limit applies), and the "restore" afterwards sets the solver's limit
    # -- to none. A SeaHorn run sees it only with --horn-bmc-solver-timeout
    # -- smaller than --horn-bmc-core-timeout and a slow re-check (NO-CORE's
    # -- time is the core limit, not the solver's); else only a unit test.
    ("cores: setTimeout does not record its limit", "include/seahorn/SolverBmc.hh",
     r'''    m_timeout_ms = ms;
    return m_new_smt_solver->set_timeout(ms);''',
     r'''    return m_new_smt_solver->set_timeout(ms);'''),

    # -- Wrong condition in the min: without "m_timeout_ms > 0", no solver
    # -- limit (the default) counts as the smaller one, so the core's checks
    # -- get no limit at all despite the default 60 s core limit. A slow
    # -- re-check then never ends instead of giving NO-CORE "... answered
    # -- unknown" after 60 s. Seen only on a slow re-check (or a unit test
    # -- with one); quick formulas are unaffected.
    ("cores: no solver limit taken as smaller", "lib/seahorn/SolverBmc.cc",
     r'''  if (m_timeout_ms > 0 && (limit == 0 || m_timeout_ms < limit))''',
     r'''  if (limit == 0 || m_timeout_ms < limit)'''),

    # -- Missing step: the limit is computed but never given to the solver,
    # -- so the re-check runs under setTimeout()'s limit (none by default).
    # -- As above, a slow re-check never ends by default; with
    # -- --horn-bmc-solver-timeout smaller than the core limit it is
    # -- unchanged. Seen only on a slow re-check.
    ("cores: core limit not applied", "lib/seahorn/SolverBmc.cc",
     r'''  m_new_smt_solver->set_timeout(limit);
  solver::SolverResult r = m_new_smt_solver->check();''',
     r'''  solver::SolverResult r = m_new_smt_solver->check();'''),

    # -- Missing restore: after unsatCore() the engine's solver keeps the
    # -- core limit instead of setTimeout()'s. No SeaHorn run sees it (the
    # -- engine checks nothing after the core); only a unit test that checks
    # -- again after unsatCore() with a slow formula. Likely survives.
    ("cores: solver limit not restored", "lib/seahorn/SolverBmc.cc",
     r'''  solver::SolverResult r = m_new_smt_solver->check();
  m_new_smt_solver->set_timeout(m_timeout_ms);''',
     r'''  solver::SolverResult r = m_new_smt_solver->check();'''),

    # ------------------------------------------------ the sat error (SolverBmc.cc)
    # -- The error "one of the two answers is wrong" is logged for any
    # -- answer but unsat: a re-check that merely ran out of time (unknown)
    # -- now claims a wrong answer. Seen on a run whose re-check runs out
    # -- (a slow re-check, or a small --horn-bmc-core-timeout), or a unit
    # -- test of unsatCore with one.
    ("cores: sat error on unknown too", "lib/seahorn/SolverBmc.cc",
     r'''  if (r == solver::SolverResult::SAT)
    ERR << "with cores on, the check answered sat after unsat without them: "''',
     r'''  if (r != solver::SolverResult::UNSAT)
    ERR << "with cores on, the check answered sat after unsat without them: "'''),

    # ---------------------------------- the fresh-solver confirm (SolverBmc.cc)
    # -- Inverted kind test: for smt-bw no fresh solver is made, so every
    # -- unsat smt-bw run with --log=bmc_core warns "no unsat core: this
    # -- solver cannot check a core alone" (no CORE lines; NO-CORE in the
    # -- check file). smt-z3 returns earlier, so it is unaffected.
    ("cores: fresh solver for wrong kind", "lib/seahorn/SolverBmc.cc",
     r'''  if (m_solver_kind == solver::SolverKind::BITWUZLA)
    fresh = std::make_unique<solver::bitwuzla_solver_impl>();''',
     r'''  if (m_solver_kind != solver::SolverKind::BITWUZLA)
    fresh = std::make_unique<solver::bitwuzla_solver_impl>();'''),

    # -- Missing step: the core is never added to the fresh solver, which
    # -- then answers sat on nothing. Every unsat smt-bw run logs "the
    # -- solver's unsat core is sat on its own" and gives NO-CORE "the core
    # -- alone answered sat"; no CORE lines.
    ("cores: core not added to fresh solver", "lib/seahorn/SolverBmc.cc",
     r'''  fresh->set_timeout(limit);
  for (Expr e : core)
    fresh->add(e);''',
     r'''  fresh->set_timeout(limit);'''),

    # -- Wrong condition: only a sat confirm is rejected, so a core whose
    # -- own check ran out of time (unknown) or failed (error) is printed as
    # -- a core, unconfirmed. Seen only when the core alone runs out of time
    # -- but the re-check did not; hard to arrange in a run or a unit test,
    # -- so it may survive.
    ("cores: unconfirmed core accepted", "lib/seahorn/SolverBmc.cc",
     r'''  if (r != solver::SolverResult::UNSAT)
    return std::string("the core alone answered ") + answerName(r);''',
     r'''  if (r == solver::SolverResult::SAT)
    return std::string("the core alone answered ") + answerName(r);'''),

    # ------------------------------------------------------ the flush (BmcPass.cc)
    # -- The answer is not flushed before the smt-* core's checks. With
    # -- stdout piped, "unsat" is written only at exit: in a merged 2>&1
    # -- capture it comes after CORE END instead of before CORE BEGIN, and it
    # -- is lost if the run is killed during a slow re-check. Seen only by a
    # -- test that checks that order with stdout piped, or kills the run.
    ("cores: answer not flushed before smt core", "lib/seahorn/BmcPass.cc",
     r'''  void printSolverCore(SolverBmcEngine &bmc) {
    outs().flush();
    errs().flush();''',
     r'''  void printSolverCore(SolverBmcEngine &bmc) {
    errs().flush();'''),

    # -- The same for the direct Z3 engine (--horn-bmc-solver=z3,
    # -- --log=bmc_core): "unsat" comes after the CORE block in a merged,
    # -- piped capture. Seen only by an order check as above.
    ("cores: answer not flushed before z3 core", "lib/seahorn/BmcPass.cc",
     r'''          outs().flush();
          ExprVector core;
          bmc.unsatCore(core);''',
     r'''          ExprVector core;
          bmc.unsatCore(core);'''),

    # ------------------------------------- printsWithin and the placeholder
    # -- The DAG size decides, the very thing the printer's cost is not: a
    # -- constraint small as a DAG but huge as a tree (opsem's
    # -- memset.symbolic.unaligned.unsat.ll) is printed in full, over 3 GB
    # -- and a long run, instead of a "(not printed: ...)" line. Seen only on
    # -- a run with such a constraint and --log=bmc_core (both engines).
    # -- WARNING: killing it can take over 3 GB; run it under a memory and
    # -- time limit. (The size map is left unused: a warning, no error.)
    ("cores: DAG size decides printing", "lib/seahorn/BmcPass.cc",
     r'''      if (printsWithin(c, MaxCorePrintNodes, size))
        errs() << *c << "\n";''',
     r'''      if (dagSize(c) <= MaxCorePrintNodes)
        errs() << *c << "\n";'''),

    # -- Inverted condition: every normal constraint becomes a "(not
    # -- printed: ...)" line and only huge ones are printed. Seen on every
    # -- core print (both engines). WARNING: on the memset case above it also
    # -- prints the huge constraint (over 3 GB); use a memory limit.
    ("cores: placeholder condition inverted", "lib/seahorn/BmcPass.cc",
     r'''      if (printsWithin(c, MaxCorePrintNodes, size))
        errs() << *c << "\n";
      else''',
     r'''      if (!printsWithin(c, MaxCorePrintNodes, size))
        errs() << *c << "\n";
      else'''),

    # -- Wrong order in the traversal: a node is marked ready before its
    # -- arguments are pushed, so it is sized first and size.at() throws
    # -- std::out_of_range: sea aborts (uncaught exception) right after
    # -- CORE BEGIN on any core with a constraint that has arguments, in
    # -- both engines.
    ("cores: node sized before its arguments", "lib/seahorn/BmcPass.cc",
     r'''        todo.push_back({n, true});
        for (auto it = n->args_begin(), end = n->args_end(); it != end; ++it)
          if (!size.count(*it))
            todo.push_back({*it, false});''',
     r'''        for (auto it = n->args_begin(), end = n->args_end(); it != end; ++it)
          if (!size.count(*it))
            todo.push_back({*it, false});
        todo.push_back({n, true});'''),

    # -- Output format slip in the placeholder: no newline, so it shares a
    # -- line with what follows ("... as a tree)CORE END"). Seen only on a run
    # -- with a constraint over 100000 tree nodes (the memset case above).
    ("cores: placeholder line not ended", "lib/seahorn/BmcPass.cc",
     r'''               << MaxCorePrintNodes << " as a tree)\n";''',
     r'''               << MaxCorePrintNodes << " as a tree)";'''),

    # ---------------------------------------------- the distinct N (BmcPass.cc)
    # -- N counts every constraint, repeats included, not the distinct
    # -- ones. Seen in the check file only on a formula with a repeated
    # -- constraint: N is larger (e.g. a core of every constraint reads
    # -- "k of N" with k < N instead of k == N).
    ("cores: N counts repeated constraints", "lib/seahorn/BmcPass.cc",
     r'''        << ExprSet(bmc.getFormula().begin(), bmc.getFormula().end()).size()''',
     r'''        << bmc.getFormula().size()'''),

    # ----------------------------------- --horn-bmc-core-timeout (BmcPass.cc)
    # -- The option is read as milliseconds, not seconds: the default limit
    # -- is 60 ms, so any re-check over 60 ms gives NO-CORE "with cores on,
    # -- the check answered unknown" and no CORE lines. Seen on runs whose
    # -- re-check takes over 60 ms (most non-trivial opsem files).
    ("cores: core timeout read as ms", "lib/seahorn/BmcPass.cc",
     r'''    uint64_t limit = static_cast<uint64_t>(BmcCoreTimeout) * 1000;''',
     r'''    uint64_t limit = static_cast<uint64_t>(BmcCoreTimeout);'''),
]

# -- plan 4.1: the benchmark tools (MUTATE_MODE=bench, below), written by an
# -- agent that had not seen the tests
# -- (~/builds/seahorn/results/step-4.1-2026-12-02/mutants_bench.py; its
# -- header lists the equivalent ones left out)
MUTANTS_BENCH = [
    # ---------------------------------------------------------------- manifest
    # -- the verdict is taken from the task's first property, not from the
    # -- unreach-call.prp entry: a task listing no-overflow or memsafety first
    # -- gets that property's verdict. A test with a .yml whose unreach-call
    # -- entry is second, with a different verdict, should see a wrong verdict.
    ("bench: manifest verdict of the first property", "bench_manifest.py",
     r'''(reach[0][1] if reach else None)''',
     r'''(props[0][1] if reach else None)'''),
    # -- ILP32 and LP64 swapped: every task gets the other data model (-m32 vs
    # -- -m64, i386 vs x86_64). The model column should be wrong for both kinds.
    ("bench: manifest data model swapped", "bench_manifest.py",
     r'''"32" if model == "ILP32" else "64"''',
     r'''"32" if model == "LP64" else "64"'''),
    # -- a task file that does not fit the strict reader is dropped instead of
    # -- listed as "#unreadable" (docstring: "never dropped"). A malformed .yml
    # -- should still appear as an #unreadable line and in the count.
    ("bench: manifest drops unreadable tasks silently", "bench_manifest.py",
     r'''unreadable.append(f"#unreadable\t{tid}\t{e}")''',
     r'''pass'''),

    # --------------------------------------------------------------- bench_run
    # -- the body's closing brace is matched in the raw text, not the text with
    # -- comments/literals blanked: a "}" in a comment or string inside
    # -- reach_error's body ends the body early, so too little is replaced and
    # -- the rest of the old body is left behind. A rewrite test with a brace in
    # -- a comment inside the body should notice.
    ("bench: rewrite counts a closing brace in a comment", "bench_run.py",
     r'''elif code[k] == "}":''',
     r'''elif text[k] == "}":'''),
    # -- one character too many is cut after the body (usually the newline, so
    # -- the C still compiles): the rewrite removes more than reach_error's
    # -- definition. An exact-output rewrite test, or B2's independent check,
    # -- should notice.
    ("bench: rewrite also removes the character after the body", "bench_run.py",
     r'''REPL + text[k + 1:]''',
     r'''REPL + text[k + 2:]'''),
    # -- clang compiles the original input instead of the rewritten copy, so
    # -- reach_error keeps its own body and never calls __VERIFIER_error; the
    # -- prepared .c file still looks right. Tasks with verdict false should
    # -- come out unsat or discharged; task.ll should lack the call.
    ("bench: clang compiles the original input, not the rewritten one", "bench_run.py",
     r'''inp], d, FE_LIMIT''',
     r'''src], d, FE_LIMIT'''),
    # -- every SV-COMP input is compiled for x86_64, while fe.tsv's target column
    # -- still says i386 for 32-bit tasks. B2's check of task.ll's target triple
    # -- should report the 32-bit tasks.
    ("bench: clang target always x86_64", "bench_run.py",
     r'''["-target", row["target"],''',
     r'''["-target", TARGETS["64"],'''),
    # -- a run gets one extra second past the limit: a run ending between limit
    # -- and limit + 1 s is recorded as finished (solved) instead of killed.
    # -- bench_check tolerates wall <= limit + 5, so only a timing test (a fake
    # -- seahorn answering at limit + 0.5 s) should notice.
    ("bench: time limit has a 1 s grace", "bench_run.py",
     r'''if time.monotonic() - t0 > limit:''',
     r'''if time.monotonic() - t0 > limit + 1:'''),
    # -- ps reports rss in KiB; read as bytes, the memory guard is effectively
    # -- 1024 times too high and never fires. A test with a process that grows
    # -- past a small --mem-gb should see it not killed (no memout).
    ("bench: memory guard reads ps rss as bytes", "bench_run.py",
     r'''total += int(parts[1]) * 1024''',
     r'''total += int(parts[1])'''),
    # -- the exit status is decoded as status >> 8: right for normal exits, but
    # -- a process ended by a signal (abort, segfault) gets rc 0, so a seahorn
    # -- that printed "sat" and then crashed is classified sat. A fake that
    # -- prints an answer then aborts should be an error, not solved.
    ("bench: exit by a signal recorded as rc 0", "bench_run.py",
     r'''p.returncode = os.waitstatus_to_exitcode(status)''',
     r'''p.returncode = status >> 8'''),
    # -- the solver given to seahorn is taken from the unrotated list by the
    # -- run's position, while the row records the rotated solver: for 2 of 3
    # -- tasks the answers and times land under the wrong solver. A fake seahorn
    # -- that logs which solver it got should disagree with the row's solver.
    ("bench: run uses another solver than its row names", "bench_run.py",
     r'''f"--horn-bmc-solver={s}"''',
     r'''f"--horn-bmc-solver={solvers[order]}"'''),
    # -- on resume, the first data row is skipped as if it were a header, so
    # -- that run is done again and TAG.tsv gets two rows for it. A resume test
    # -- should see a duplicate (id, solver) row ("two rows for ...").
    ("bench: resume runs the first finished run again", "bench_run.py",
     r'''list(open(tsv))[1:]''',
     r'''list(open(tsv))[2:]'''),
    # -- B1 in prepare compares the input twice and the task (.yml) file never:
    # -- a changed task file is not refused. A test that alters a .yml should
    # -- see prepare refuse to start.
    ("bench: prepare does not compare the task file's hash", "bench_run.py",
     r'''sha(os.path.join(bench, t["task"])) != t["sha_task"]''',
     r'''sha(os.path.join(bench, t["input"])) != t["sha_input"]'''),

    # ------------------------------------------------------------- bench_check
    # -- the killed column holds "time", never "timeout": runs killed at the
    # -- time limit fall through to rc != 0 and are counted as errors, not
    # -- timeouts. The tables' timeout/error counts should be wrong.
    ("bench: classify never sees a time kill", "bench_check.py",
     r'''row["killed"] == "time"''',
     r'''row["killed"] == "timeout"'''),
    # -- the rewrite check reports a difference outside reach_error only when
    # -- BOTH ends differ: a file changed only before (or only after) the
    # -- definition passes B2. A doctored rewritten input should be reported.
    ("bench: rewrite check misses a change at one end", "bench_check.py",
     r'''startswith(before) or not''',
     r'''startswith(before) and not'''),
    # -- the "more than one definition" test never fires: a rewrite that took
    # -- out reach_error and the following function passes B2. A doctored
    # -- rewrite that removes two definitions should be reported.
    ("bench: rewrite check accepts two definitions taken out", "bench_check.py",
     r'''if depth == 0 and "{" in cut''',
     r'''if depth < 0 and "{" in cut'''),
    # -- the prepared input's hash is compared with itself, always equal: a
    # -- task prepared from another input is not reported (B1). A doctored
    # -- fe.tsv sha_input should be reported.
    ("bench: prepared input hash compared with itself", "bench_check.py",
     r'''if r["sha_input"] != t["sha_input"]:''',
     r'''if r["sha_input"] != r["sha_input"]:'''),
    # -- smt-bw's own sat counts as "a Z3 engine answered sat", so a sat from
    # -- smt-bw alone on a verdict-true task is explained by U or M evidence
    # -- instead of needing --explained (plan's fresh review). A bw-only sat
    # -- with an "unhandled instruction" warning should still be a problem.
    ("bench: smt-bw sat counts as Z3's for U and M", "bench_check.py",
     r'''cls.items() if s != "smt-bw")''',
     r'''cls.items() if s != "z3")'''),
    # -- the confirm runs' answers are left out of the check across runs: a
    # -- longer smt-z3 run that contradicts smt-bw's answer is not reported.
    ("bench: confirm answers not checked across runs", "bench_check.py",
     r'''note(args.confirm, c_rows)''',
     r'''# note(args.confirm, c_rows)'''),
    # -- rows are never compared with their logs (answers, discharged, BMC,
    # -- BMC.solve, dag): a row that misreads its log passes B3. A doctored row
    # -- whose answer differs from its log should be reported.
    ("bench: rows never compared with their logs", "bench_check.py",
     r'''check_logs=True):''',
     r'''check_logs=False):'''),
    # -- off by one in B8's selection: one task fewer than asked for when there
    # -- are no more candidates than n (and none when there is one). A
    # -- pick-repeat test with few candidates should see one missing.
    ("bench: pick-repeat picks one too few", "bench_check.py",
     r'''n = min(n, len(cand))''',
     r'''n = min(n, len(cand) - 1)'''),
    # -- a DIFFERENT verdict in the formula check counts only if the run
    # -- answered sat/unsat: a DIFFERENT in a run that timed out is ignored
    # -- (B6 needs 0 DIFFERENT). A timeout run whose .enc has DIFFERENT should
    # -- be reported.
    ("bench: DIFFERENT ignored in runs that did not answer", "bench_check.py",
     r'''if v == "DIFFERENT":''',
     r'''if v == "DIFFERENT" and r["class"] in SOLVED:'''),

    # ------------------------------------------------------------ run_bench.sh
    # -- the models part selects by a regex, so tasks smt-bw answered unsat are
    # -- re-run with check-model too; bench_check --models then sees rows for
    # -- tasks not in its set. The ids file should hold only sat tasks.
    ("bench: models part picks unsat tasks too", "run_bench.sh",
     r'''$3 == "sat"''',
     r'''$3 ~ /sat/'''),
    # -- the confirm part runs smt-z3 at the timed limit (120 s) instead of
    # -- CONFIRM_LIMIT (600 s), so "longer" confirmation is not longer. The
    # -- confirm settings file, or B3's "killed under the limit" check against
    # -- --confirm-limit, should show it.
    ("bench: confirm runs at the timed limit", "run_bench.sh",
     r'''--limit "$CONFIRM_LIMIT"''',
     r'''--limit "$LIMIT"'''),
]

# -- plan 3.4 (interpolants): written by a separate agent that had not seen
# -- the tests (results/step-3.4-2026-12-16/mutants_itp.py, its second
# -- version, for the reviewed code; pasted here unchanged from MUTANTS_ITP on)
MUTANTS_ITP = [
    # ======================================================================
    # include/seahorn/Expr/Smt/Solver.hh
    # ======================================================================

    # -- The interface default claims that every solver gives interpolants.
    # -- Z3 and Yices solvers then answer yes to enable_interpolants(), so the
    # -- engine with smt-z3/smt-y2 runs a whole second check before the default
    # -- interpolants() refuses with the same reason. Seen by a test that asks a
    # -- non-Bitwuzla solver; end to end only as extra time (near-equivalent).
    ("itp: default enable_interpolants says yes",
     "include/seahorn/Expr/Smt/Solver.hh",
     r'''  virtual bool enable_interpolants() { return false; }''',
     r'''  virtual bool enable_interpolants() { return true; }'''),

    # ======================================================================
    # include/seahorn/Expr/Smt/BitwuzlaSolverImpl.hh
    # ======================================================================

    # -- The flag starts as on, so the first enable_interpolants() thinks the
    # -- option is set already: no PRODUCE_INTERPOLANTS, no rebuild. Bitwuzla
    # -- then throws on get_interpolants and every run says "no interpolants:
    # -- Bitwuzla gives no interpolants: ..."; interpolants() without enable no
    # -- longer refuses with "interpolants are not turned on".
    ("itp: interpolants flag starts on",
     "include/seahorn/Expr/Smt/BitwuzlaSolverImpl.hh",
     r'''  bool m_interpolants = false;''',
     r'''  bool m_interpolants = true;'''),

    # ======================================================================
    # lib/seahorn/Smt/MarshalBitwuzla.cc: m_consts in encode_term, decoder
    # ======================================================================

    # -- The reverse map is filled with bound variables instead of constants
    # -- (Bitwuzla's "variable" read as "free symbol"). The decoder then finds
    # -- no constant SeaHorn made, and refuses every interpolant that mentions
    # -- a program variable: "a constant SeaHorn did not make". Only constant-
    # -- free interpolants (true/false) survive.
    ("itp: m_consts filled with variables",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''          if (leaf.term.is_const())
            m_consts.emplace(leaf.term, e);''',
     r'''          if (leaf.term.is_variable())
            m_consts.emplace(leaf.term, e);'''),

    # -- Implication is read with its operands swapped: (=> p q) becomes
    # -- (=> q p). A wrong formula silently; the engine's confirmation should
    # -- reject a sequence that contains one, and a decode round-trip test
    # -- sees a different formula.
    ("itp: decode IMPLIES operands swapped",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''  case Kind::IMPLIES:
    return arity(2) ? mk<IMPL>(a[0], a[1]) : Expr();''',
     r'''  case Kind::IMPLIES:
    return arity(2) ? mk<IMPL>(a[1], a[0]) : Expr();'''),

    # -- (v2, replaces "decode EQUAL chain drops the last link": the chain is
    # -- gone.) An equality with more than two arguments is read as its first
    # -- two ("Bitwuzla keeps EQUAL binary anyway"), dropping the rest: weaker
    # -- than Bitwuzla's term, a wrong formula silently instead of a refusal.
    # -- Likely equivalent end to end if Bitwuzla never builds an n-ary EQUAL;
    # -- seen by a decode test that gives one three arguments.
    ("itp: decode EQUAL reads only two of n arguments",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''  case Kind::EQUAL:
    return arity(2) ? mk<EQ>(a[0], a[1]) : Expr();''',
     r'''  case Kind::EQUAL:
    return arity(2) || n > 2 ? mk<EQ>(a[0], a[1]) : Expr();'''),

    # -- (v2, replaces "decode DISTINCT as a chain": the chain is gone.) A
    # -- copy-paste slip from the EQUAL case above: distinct is read as
    # -- equality, the negation of what Bitwuzla meant. Any interpolant with
    # -- a DISTINCT node is then wrong silently: the confirmation rejects it
    # -- (if Bitwuzla writes x != c as DISTINCT), or a decode test sees EQ.
    ("itp: decode DISTINCT as EQ",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''  case Kind::DISTINCT:
    return arity(2) ? mk<NEQ>(a[0], a[1]) : Expr();''',
     r'''  case Kind::DISTINCT:
    return arity(2) ? mk<EQ>(a[0], a[1]) : Expr();'''),

    # -- The indices of extract are read as (low, high) instead of (high,
    # -- low). A one-bit extract (high == low), the most common kind in
    # -- bit-level interpolants, is unaffected; a wider one gives a malformed
    # -- extract (a negative width), so the interpolant is wrong or cannot be
    # -- encoded again.
    ("itp: decode extract indices swapped",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    return bv::extract(static_cast<unsigned>(ix.at(0)),
                       static_cast<unsigned>(ix.at(1)), a[0]);''',
     r'''    return bv::extract(static_cast<unsigned>(ix.at(1)),
                       static_cast<unsigned>(ix.at(0)), a[0]);'''),

    # -- (v2: retargeted, more context.) Bitwuzla's index (the extension
    # -- amount) is passed where SeaHorn wants the target width:
    # -- ((_ zero_extend 24) x8) becomes zext(x8, 24), not 32 bits. The width
    # -- is wrong (narrower than the operand when the amount is small), so the
    # -- interpolant is mis-sorted: the confirmation cannot encode it, or a
    # -- decode test sees the wrong width.
    ("itp: decode extension amount used as width",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    unsigned w = static_cast<unsigned>(t.sort().bv_size());
    return t.kind() == Kind::BV_SIGN_EXTEND''',
     r'''    unsigned w = static_cast<unsigned>(t.indices().at(0));
    return t.kind() == Kind::BV_SIGN_EXTEND'''),

    # -- (v2, new) The shortcut for an extension by 0 is dropped, so it
    # -- becomes sext/zext to the operand's own width, which SeaHorn's and
    # -- Z3's encoders do not take (only a wider sort). Bitwuzla's encoder
    # -- accepts it, so the engine still confirms; the Z3 check, or a decode
    # -- test expecting the argument itself, sees a malformed extension.
    ("itp: decode extension by 0 kept as an extension",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    if (t.indices().at(0) == 0)
      return a[0];''',
     r''''''),

    # -- (v2, new; replaces "decode repeat/rotate index from width") Repeat k
    # -- times is built from k - 1 copies ("k - 1 more copies"): the result
    # -- is narrower than Bitwuzla's term (repeat 2 gives one copy), so the
    # -- interpolant is mis-sorted: the confirmation cannot encode it, or a
    # -- decode test sees the wrong width.
    ("itp: decode repeat one copy short",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    std::vector<Expr> copies(k, a[0]);''',
     r'''    std::vector<Expr> copies(k - 1, a[0]);'''),

    # -- (v2, new) The index of a rotation is not reduced modulo the width.
    # -- For an index below the width nothing changes; for one at or above
    # -- it, the extract bounds wrap around (left) or the right-to-left
    # -- conversion wraps (right), so the formula is malformed or a wrong
    # -- rotation. Seen only with an index >= the width.
    ("itp: decode rotate index not reduced modulo width",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    unsigned k = static_cast<unsigned>(t.indices().at(0) % w);''',
     r'''    unsigned k = static_cast<unsigned>(t.indices().at(0));'''),

    # -- (v2, new) Left and right are swapped: rotate left is converted as if
    # -- it were right, and right is kept as left. Every rotation by k with
    # -- 2k != w is read as the opposite rotation: a wrong formula silently;
    # -- the confirmation rejects it, or a decode test sees the wrong bits.
    ("itp: decode rotate left and right swapped",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    if (t.kind() == Kind::BV_RORI)
      k = (w - k) % w;''',
     r'''    if (t.kind() == Kind::BV_ROLI)
      k = (w - k) % w;'''),

    # -- (v2, new) The modulo is dropped when right is turned into left. A
    # -- rotation right by 0 (or a multiple of the width) then gives k = w,
    # -- which is not caught by k == 0, and the extracts get bounds w - w - 1
    # -- (wrapped) and w - w: a malformed formula. Other right rotations are
    # -- unaffected.
    ("itp: decode rotate right without the modulo",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''      k = (w - k) % w;''',
     r'''      k = w - k;'''),

    # -- (v2, new) Off by one in the low part of a rotation: extract(w-k, 0)
    # -- takes one bit too many, so the concat is w + 1 bits wide. Every
    # -- rotation by a non-zero amount is mis-sorted: the confirmation cannot
    # -- encode it, or a decode test sees the wrong width.
    ("itp: decode rotate low extract one bit too wide",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    return mk<BCONCAT>(bv::extract(w - k - 1, 0, a[0]),''',
     r'''    return mk<BCONCAT>(bv::extract(w - k, 0, a[0]),'''),

    # -- (v2, new) The two halves are concatenated in the wrong order:
    # -- concat(x[w-1:w-k], x[w-k-1:0]) is x itself, so every rotation is read
    # -- as the identity. Well-sorted, so a wrong formula silently; the
    # -- confirmation rejects it, or a decode test sees x.
    ("itp: decode rotate halves in the wrong order",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    return mk<BCONCAT>(bv::extract(w - k - 1, 0, a[0]),
                       bv::extract(w - 1, w - k, a[0]));''',
     r'''    return mk<BCONCAT>(bv::extract(w - 1, w - k, a[0]),
                       bv::extract(w - k - 1, 0, a[0]));'''),

    # -- BV_COMP, which Bitwuzla's interpolator makes, is read inverted: #b0
    # -- when equal and #b1 when not. Any interpolant using bvcomp is then a
    # -- different formula (often its negation): the confirmation rejects it,
    # -- or a decode test sees the wrong value.
    ("itp: decode BV_COMP inverted",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''    return arity(2) ? mk<ITE>(mk<EQ>(a[0], a[1]), one(1),
                              bv::bvnum(mpz_class(0ul), 1, efac))''',
     r'''    return arity(2) ? mk<ITE>(mk<EQ>(a[0], a[1]),
                              bv::bvnum(mpz_class(0ul), 1, efac), one(1))'''),

    # -- Only bit-vector values are read; Boolean values are refused. The
    # -- interpolants true and false, which Bitwuzla gives whenever one side
    # -- alone is unsat, and any interpolant containing a Boolean constant
    # -- value, are refused: "a value of sort Bool", so no interpolants.
    ("itp: decode refuses Boolean values",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''          Expr v = t.sort().is_bool() || t.sort().is_bv()
                       ? decode_bitwuzla_value(t, efac)
                       : Expr();''',
     r'''          Expr v = t.sort().is_bv() ? decode_bitwuzla_value(t, efac)
                                    : Expr();'''),

    # -- Typo in the post-order step: every argument is the first child's
    # -- decoding, so (bvult x y) becomes (bvult x x) and (and p q) becomes
    # -- (and p p). Unary operators are unaffected; everything else is a wrong
    # -- formula silently, caught only by the confirmation or a decode test.
    ("itp: decode arguments all from the first child",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''        args.push_back(done.at(t[i]));''',
     r'''        args.push_back(done.at(t[0]));'''),

    # -- Only VARIABLE is refused up front; LAMBDA, FORALL, EXISTS and APPLY go
    # -- on to their children. Likely equivalent for safety: their bound
    # -- variable is still refused as a child, and an applied function is a
    # -- lambda or a constant not in the map. Only the reason changes (it names
    # -- VARIABLE or a constant instead of the binder).
    ("itp: decode binder refusals reduced to VARIABLE",
     "lib/seahorn/Smt/MarshalBitwuzla.cc",
     r'''        switch (t.kind()) {
        case Kind::VARIABLE:
        case Kind::LAMBDA:
        case Kind::FORALL:
        case Kind::EXISTS:
        case Kind::APPLY:
          why = std::string("a term of kind ") + std::to_string(t.kind());
          return Expr();''',
     r'''        switch (t.kind()) {
        case Kind::VARIABLE:
          why = std::string("a term of kind ") + std::to_string(t.kind());
          return Expr();'''),

    # ======================================================================
    # lib/seahorn/Smt/BitwuzlaSolverImpl.cc: the adapter
    # ======================================================================

    # -- The refusal after a check with assumptions is dropped. After an unsat
    # -- check_with_assumptions, Bitwuzla is asked for interpolants of the
    # -- assertions alone, though the unsat may need the assumptions: the
    # -- answer can be no interpolant (I & B sat), or Bitwuzla throws. An
    # -- adapter test expecting "the last check had assumptions" fails.
    ("itp: adapter allows a check with assumptions",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (!m_assumptions.empty())
    return "the last check had assumptions";
''',
     r''''''),

    # -- A leading run of empty increments gets false instead of true. With A
    # -- empty, false is not implied by A, so the interpolant is wrong
    # -- silently at the adapter; the engine's first confirmation link
    # -- (true & F_0 & !false) is then sat and the engine gives none.
    ("itp: leading empty increment gets false",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (inA.empty())
      from.push_back(ALL_TRUE);''',
     r'''    if (inA.empty())
      from.push_back(ALL_FALSE);'''),

    # -- A trailing run that leaves B empty gets true instead of false. true
    # -- with an empty B is satisfiable, so it is no interpolant: wrong
    # -- silently at the adapter. In the engine B is never empty unless the
    # -- last block adds nothing new, so mainly a direct adapter test with a
    # -- part that completes A sees it.
    ("itp: trailing empty increment gets true",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    else if (inA.size() == all.size())
      from.push_back(ALL_FALSE);''',
     r'''    else if (inA.size() == all.size())
      from.push_back(ALL_TRUE);'''),

    # -- An empty increment in the middle gets true instead of repeating the
    # -- interpolant before it. true & B is sat whenever B alone is sat, so
    # -- the interpolant is wrong silently at the adapter; the engine's
    # -- confirmation of the next increment (true & F & !I) then fails and the
    # -- run says "confirming increment ... answered sat" with an error.
    ("itp: middle empty increment gets true",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''      // -- A did not grow, so B is the same: the interpolant before
      from.push_back(from.back());''',
     r'''      // -- A did not grow: nothing to say about it
      from.push_back(ALL_TRUE);'''),

    # -- Deduplication of terms across parts is dropped: a term already in A
    # -- is sent again, and a part made only of repeats is no longer "empty"
    # -- but sent to Bitwuzla. Possibly equivalent (Bitwuzla may accept a
    # -- repeated term and give a valid interpolant for the same partition);
    # -- seen if Bitwuzla rejects a term in two increments.
    ("itp: adapter does not deduplicate terms",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''      if (inA.insert(it->second).second)
        inc.push_back(it->second);''',
     r'''      inA.insert(it->second);
      inc.push_back(it->second);'''),

    # -- The try/catch around get_interpolants is forgotten. When Bitwuzla
    # -- refuses (lemmas mixing A and B, e.g. with arrays), its exception
    # -- escapes through the engine and BmcPass and SeaHorn aborts after the
    # -- answer, instead of "no interpolants: Bitwuzla gives no interpolants".
    ("itp: adapter lets Bitwuzla's exception escape",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    try {
      itps = m_bzla->get_interpolants(asked);
    } catch (std::exception &ex) {
      return std::string("Bitwuzla gives no interpolants: ") + ex.what();
    }''',
     r'''    itps = m_bzla->get_interpolants(asked);'''),

    # -- A term SeaHorn cannot read becomes true instead of a refusal ("true
    # -- is implied by any A"). But true & B is satisfiable, so the adapter
    # -- returns a non-interpolant silently, breaking all-or-nothing; the
    # -- engine's confirmation should reject it, a direct adapter test not.
    ("itp: unreadable interpolant becomes true",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (!e)
      return "an interpolant has a term SeaHorn cannot read: " + why;''',
     r'''    if (!e)
      // -- a term SeaHorn cannot read: true is implied by any A
      e = mk<TRUE>(efac);'''),

    # -- enable_interpolants() sets the option but does not rebuild the
    # -- instance, so the live Bitwuzla has no PRODUCE_INTERPOLANTS:
    # -- get_interpolants throws and every run says "no interpolants: Bitwuzla
    # -- gives no interpolants: ...". (A later enableCores() rebuild would pick
    # -- the option up, so a test that also asks for cores may still pass.)
    ("itp: enable_interpolants without rebuild",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    m_options.set(Option::PRODUCE_INTERPOLANTS, true);
    rebuild("interpolants");''',
     r'''    m_options.set(Option::PRODUCE_INTERPOLANTS, true);'''),

    # -- reset() turns the option off but leaves the flag on. After a reset,
    # -- enable_interpolants() thinks the option is still on and does
    # -- nothing, so interpolants after a reset fail with Bitwuzla's exception
    # -- ("Bitwuzla gives no interpolants"), and interpolants() without enable
    # -- no longer says "not turned on". BmcPass never resets an engine.
    ("itp: reset keeps the interpolants flag",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_assertion_cores = false;
  m_interpolants = false;''',
     r'''  m_assertion_cores = false;'''),

    # -- The rebuild (shared by cores and interpolants) asserts every term at
    # -- the base level and pushes all scopes at the end. A later pop() then
    # -- leaves the inner scopes' assertions in Bitwuzla: wrong answers
    # -- silently (unsat where the remaining assertions are sat), for cores as
    # -- well as interpolants, after enable_* and push/pop.
    ("itp: rebuild asserts everything at the base level",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    for (size_t i = 0, n = m_terms.size(); i < n; ++i) {
      for (; level < lv[i]; ++level)
        fresh->push(1);
      fresh->assert_formula(m_terms[i]);
    }''',
     r'''    for (size_t i = 0, n = m_terms.size(); i < n; ++i)
      fresh->assert_formula(m_terms[i]);'''),

    # -- --horn-bw-opt produce-interpolants=... is accepted again instead of
    # -- refused ("the adapter sets it"). Every instance then interpolates
    # -- (different preprocessing) until a reset turns it off. A command-line
    # -- test of the refusal sees seahorn run instead of stop with the error.
    ("itp: option produce-interpolants no longer refused",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  case Option::PRODUCE_INTERPOLANTS:
    return "the adapter sets it (when interpolants are asked for)";
''',
     r''''''),

    # -- (v2, new) --horn-bw-opt interpolants-print-stats=1 is accepted (as
    # -- interpolants-stats now is). Bitwuzla then prints its interpolation
    # -- statistics to standard output, after the answer, so stdout is no
    # -- longer just sat/unsat. A command-line test of the refusal sees
    # -- seahorn run instead of stop.
    ("itp: option interpolants-print-stats no longer refused",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  case Option::INTERPOLANTS_PRINT_STATS:
    return "it prints to standard output";
''',
     r''''''),

    # ======================================================================
    # lib/seahorn/VCGen.cc: block ends
    # ======================================================================

    # -- The last step (the Phi nodes of the edge's target) is not recorded.
    # -- Its side conditions join the next block (or, after the last edge,
    # -- the last increment), so there is one boundary fewer per edge and the
    # -- labels shift: fewer "after f@bb" lines than blocks, and none after
    # -- the target's block.
    ("itp: VCGen does not record the last step",
     "lib/seahorn/VCGen.cc",
     r'''      checkSideAtEnd(head, ctx.side(), *smt);
    if (m_blockEnds)
      m_blockEnds->push_back(
          {&target.bb(), static_cast<unsigned>(ctx.side().size())});''',
     r'''      checkSideAtEnd(head, ctx.side(), *smt);'''),

    # -- Each block's end is recorded as the index of its last side condition
    # -- rather than the size, so that condition moves into the next block's
    # -- increment. The interpolants are still valid for the shifted split
    # -- (engine and Z3 check use the same increments), but each is labelled
    # -- with a block whose last condition it does not include: hard to see.
    # -- (An empty side wraps to a huge end, which blockIncrements refuses.)
    ("itp: VCGen block end off by one",
     "lib/seahorn/VCGen.cc",
     r'''      m_blockEnds->push_back({&bb, static_cast<unsigned>(ctx.side().size())});''',
     r'''      m_blockEnds->push_back({&bb, static_cast<unsigned>(ctx.side().size() - 1)});'''),

    # ======================================================================
    # lib/seahorn/SolverBmc.cc: the engine
    # ======================================================================

    # -- (v2, new) blockIncrements refuses an end equal to the side's size
    # -- (>= for >). The last block's end is always the side's size, so every
    # -- run says "no interpolants: the side condition shrank while it was
    # -- encoded ...", and a unit test of blockIncrements gets no increments.
    ("itp: blockIncrements refuses an end at the side's size",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (ends[b] > side.size() || (b > 0 && ends[b] < ends[b - 1]))''',
     r'''    if (ends[b] >= side.size() || (b > 0 && ends[b] < ends[b - 1]))'''),

    # -- (v2, new) The decrease test is dropped: only an end past the side's
    # -- size is refused. When a branch on a constant clears the side
    # -- condition and it grows again, the old ends point at new side
    # -- conditions, so the split and the "after f@bb" labels are wrong
    # -- silently (valid formulas, attributed to the wrong blocks) instead of
    # -- a refusal.
    ("itp: blockIncrements accepts decreasing ends",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (ends[b] > side.size() || (b > 0 && ends[b] < ends[b - 1]))''',
     r'''    if (ends[b] > side.size())'''),

    # -- (v2, new) Ends must increase strictly (<= for <), as if every block
    # -- added a side condition. A block that adds none (e.g. one that only
    # -- branches, or a target without Phi nodes) makes the whole run refuse:
    # -- "no interpolants: the side condition shrank ...", on programs where
    # -- nothing shrank.
    ("itp: blockIncrements refuses a block that adds nothing",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (ends[b] > side.size() || (b > 0 && ends[b] < ends[b - 1]))''',
     r'''    if (ends[b] > side.size() || (b > 0 && ends[b] <= ends[b - 1]))'''),

    # -- (v2, new) Side conditions after the last end go to the first block
    # -- instead of the last. In the engine the last end is the side's size,
    # -- so nothing is left over (equivalent end to end); a unit test of
    # -- blockIncrements with ends short of the side sees them in increment 0.
    ("itp: blockIncrements puts the tail in the first block",
     "lib/seahorn/SolverBmc.cc",
     r'''      out.back().push_back(side[k]);''',
     r'''      out.front().push_back(side[k]);'''),

    # -- (v2, new) The split no longer deduplicates: an Expr that occurs
    # -- twice in the side condition is in every block that added it, not
    # -- only its first. The adapter still sends the term once (in its first
    # -- part), so interpolants stay valid, but the increments, the
    # -- shared-constants check and the Z3 check see the Expr in B as well:
    # -- seen by a unit test with a repeated Expr.
    ("itp: blockIncrements does not deduplicate",
     "lib/seahorn/SolverBmc.cc",
     r'''    for (size_t k = start; k < ends[b]; ++k)
      if (seen.insert(side[k]).second)
        out[b].push_back(side[k]);''',
     r'''    for (size_t k = start; k < ends[b]; ++k)
      out[b].push_back(side[k]);'''),

    # -- interpolants() takes its own limit and skips secondLimit(), so the
    # -- solver's limit (--horn-bmc-solver-timeout) no longer caps the second
    # -- check and the confirmations; with --horn-bmc-itp-timeout=0 they have
    # -- no limit at all. Seen only when the solver limit is the smaller one
    # -- and a check runs past it.
    ("itp: engine ignores the solver limit",
     "lib/seahorn/SolverBmc.cc",
     r'''    return "this solver gives no interpolants";
  unsigned limit = secondLimit(timeout_ms);''',
     r'''    return "this solver gives no interpolants";
  unsigned limit = timeout_ms;'''),

    # -- The second check is inlined without recheck(), and setTimeout()'s
    # -- limit is not restored: the solver keeps the interpolant limit for
    # -- any later check on it. Seen only if the engine's solver checks again
    # -- afterwards (a unit test); BmcPass does nothing after interpolants.
    ("itp: engine does not restore the limit",
     "lib/seahorn/SolverBmc.cc",
     r'''  solver::SolverResult r = recheck(limit);
  if (r == solver::SolverResult::SAT)
    ERR << "with interpolants on''',
     r'''  m_new_smt_solver->set_timeout(limit);
  solver::SolverResult r = m_new_smt_solver->check();
  if (r == solver::SolverResult::SAT)
    ERR << "with interpolants on'''),

    # -- The second check is skipped ("the first check already answered
    # -- unsat"). But enable_interpolants() made a new instance that never
    # -- checked, so the adapter refuses: every run says "no interpolants: the
    # -- last check did not answer unsat, or the solver changed since".
    ("itp: engine skips the second check",
     "lib/seahorn/SolverBmc.cc",
     r'''  solver::SolverResult r = recheck(limit);
  if (r == solver::SolverResult::SAT)
    ERR << "with interpolants on''',
     r'''  solver::SolverResult r = m_result;
  if (r == solver::SolverResult::SAT)
    ERR << "with interpolants on'''),

    # -- B is sent as a part too (off by one in the split). The adapter gives
    # -- false for it, so there is one interpolant per increment; (v2) the
    # -- count check in confirmInterpolants now refuses that, so every run
    # -- says "no interpolants: the solver gave N interpolants for N
    # -- increments".
    ("itp: engine sends B as a part",
     "lib/seahorn/SolverBmc.cc",
     r'''  std::vector<ExprVector> parts(incs.begin(), incs.end() - 1);''',
     r'''  std::vector<ExprVector> parts(incs.begin(), incs.end());'''),

    # -- (v2, new) The count check accepts one interpolant too many (< for
    # -- !=). The extra last interpolant is never in a link of the chain (the
    # -- last link ends with false), so a constant-free extra one (true or
    # -- false) is accepted unchecked. Equivalent in the engine (the adapter
    # -- gives one per part); seen by a unit test that passes n interpolants.
    ("itp: confirm accepts one interpolant too many",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (incs.empty() || itps.size() + 1 != incs.size())''',
     r'''  if (incs.empty() || itps.size() + 1 < incs.size())'''),

    # -- The shared-constants check accepts a constant whose last use is in
    # -- increment j itself (in A only). An interpolant over an A-local
    # -- variable is then given, wrong silently; seen only if Bitwuzla returns
    # -- such an interpolant, or a unit test of confirmInterpolants passes one.
    ("itp: engine accepts A-local constants",
     "lib/seahorn/SolverBmc.cc",
     r'''          it->second.second <= j) {''',
     r'''          it->second.second < j) {'''),

    # -- The shared-constants check rejects a constant first used in
    # -- increment j, which is part of A_j. Most interpolants talk about the
    # -- state the last block of A just wrote, so many valid sequences are
    # -- refused: "interpolant J uses a constant that is not in both sides".
    ("itp: engine rejects constants of the last A block",
     "lib/seahorn/SolverBmc.cc",
     r'''      if (it == uses.end() || it->second.first > j ||''',
     r'''      if (it == uses.end() || it->second.first >= j ||'''),

    # -- (v2: retargeted to confirmInterpolants.) The chain starts from false
    # -- instead of true: the first link (false & F_0 & !I_0) is trivially
    # -- unsat, so A_0 -> I_0 is never confirmed. A too-strong first
    # -- interpolant is given silently; seen if Bitwuzla gives a wrong I_0 or
    # -- a unit test passes one (or by the Z3 check's "A does not imply it").
    ("itp: confirmation chain starts with false",
     "lib/seahorn/SolverBmc.cc",
     r'''    fresh->add(j == 0 ? mk<TRUE>(efac) : itps[j - 1]);''',
     r'''    fresh->add(j == 0 ? mk<FALSE>(efac) : itps[j - 1]);'''),

    # -- (v2: retargeted to confirmInterpolants.) The chain ends with true
    # -- instead of false: the last link (I & B & !true) is trivially unsat,
    # -- so I_last & B unsat is never confirmed. A too-weak last interpolant
    # -- is given silently; seen if Bitwuzla gives one or a unit test passes
    # -- one (or by the Z3 check's "it is consistent with B").
    ("itp: confirmation chain ends with true",
     "lib/seahorn/SolverBmc.cc",
     r'''    fresh->add(mk<NEG>(j + 1 == n ? mk<FALSE>(efac) : itps[j]));''',
     r'''    fresh->add(mk<NEG>(j + 1 == n ? mk<TRUE>(efac) : itps[j]));'''),

    # -- A confirmation that answers unknown (it ran out of time) counts as
    # -- confirmed; only an error stops it. Breaks safe failure: unconfirmed
    # -- interpolants are printed. Seen only with a confirmation that times
    # -- out (a tiny --horn-bmc-itp-timeout on a non-trivial program).
    ("itp: confirmation accepts unknown",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (r != solver::SolverResult::UNSAT)
      return "confirming increment " + std::to_string(j) + " answered " +''',
     r'''    if (r == solver::SolverResult::ERROR)
      return "confirming increment " + std::to_string(j) + " answered " +'''),

    # -- (v2: retargeted to confirmInterpolants.) One confirming solver is
    # -- made before the loop and reused, without push/pop. Link j then also
    # -- holds !I_{j-1} from link j-1 next to I_{j-1}, so every link after the
    # -- first is trivially unsat: only A_0 -> I_0 is really checked, and
    # -- wrong later interpolants are given.
    ("itp: confirmation reuses one solver for all links",
     "lib/seahorn/SolverBmc.cc",
     r'''  for (size_t j = 0, n = incs.size(); j < n; ++j) {
    std::unique_ptr<solver::Solver> fresh = freshSolver(kind);
    if (!fresh)
      return "this solver cannot confirm interpolants";
    fresh->set_timeout(limit_ms);''',
     r'''  std::unique_ptr<solver::Solver> fresh = freshSolver(kind);
  if (!fresh)
    return "this solver cannot confirm interpolants";
  fresh->set_timeout(limit_ms);
  for (size_t j = 0, n = incs.size(); j < n; ++j) {'''),

    # -- Each interpolant is labelled with the next block instead of the last
    # -- block of its A. The formulas are right but the "after f@bb" lines
    # -- name the wrong block (the first one names the second block, and so
    # -- on); seen by a test that checks which block an interpolant follows.
    ("itp: engine reports the next block",
     "lib/seahorn/SolverBmc.cc",
     r'''    out.push_back({m_blockEnds[j].first, itps[j]});''',
     r'''    out.push_back({m_blockEnds[j + 1].first, itps[j]});'''),

    # -- constantsOf returns at the first constant it pops instead of going
    # -- on, so each set holds one constant of the formula. The shared-
    # -- constants check then works on partial sets: valid interpolants are
    # -- refused ("uses a constant that is not in both sides") when their one
    # -- found constant is missing from the partial map, others pass unchecked.
    ("itp: constantsOf stops at the first constant",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (bind::IsConst()(x)) {
      out.insert(x);
      continue;
    }''',
     r'''    if (bind::IsConst()(x)) {
      out.insert(x);
      return;
    }'''),

    # ======================================================================
    # lib/seahorn/BmcPass.cc
    # ======================================================================

    # -- The print guard counts the DAG instead of the tree. An interpolant
    # -- with much sharing (small DAG, huge tree) is printed in full, taking
    # -- time and memory exponential in its DAG, instead of the "(not printed:
    # -- ...)" placeholder. Seen only with such an interpolant.
    ("itp: print guard by DAG size",
     # -- (retargeted 2026-12-17: the guard moved from BmcPass.cc into
     # -- SolverBmcEngine::printBounded(), shared with cores, so that a unit
     # -- test reaches it; the same bug)
     "lib/seahorn/SolverBmc.cc",
     r'''  if (printsWithin(e, cap, size))
    os << *e;''',
     r'''  if (dagSize(e) <= cap)
    os << *e;'''),

    # -- The answer is not flushed before the interpolants are computed. With
    # -- stdout a pipe or file, "unsat" stays buffered: it comes after the ITP
    # -- lines in a merged log, and is lost if the run is killed while
    # -- interpolating.
    ("itp: no flush before interpolants",
     "lib/seahorn/BmcPass.cc",
     r'''  void printInterpolants(SolverBmcEngine &bmc) {
    outs().flush();
    errs().flush();''',
     r'''  void printInterpolants(SolverBmcEngine &bmc) {'''),

    # -- (v2, new) The fallback for an unnamed block is forgotten: it prints
    # -- its empty name, so the line reads "after main@: I" instead of
    # -- "after main@%3: I". Named blocks are unaffected; seen with a program
    # -- whose blocks are numbered, not named.
    ("itp: unnamed block prints an empty name",
     "lib/seahorn/BmcPass.cc",
     r'''        if (i.after->hasName())
          errs() << i.after->getName();
        else
          i.after->printAsOperand(errs(), false);''',
     r'''        errs() << i.after->getName();'''),

    # -- The Z3 check puts increment j in B instead of A (the A and B
    # -- assertions; the constant sets stay right). A_j then misses its last
    # -- block, so correct interpolants are reported "ITP-BAD J A does not
    # -- imply it", and a wrong one may pass the B test.
    ("itp: Z3 check puts increment j in B",
     # -- (retargeted 2026-12-17: the Z3 check moved from BmcPass.cc into
     # -- SolverBmcEngine::checkInterpolantsWithZ3() for the unit tests; the
     # -- same bug, here and in the next two)
     "lib/seahorn/SolverBmc.cc",
     r'''      ExprVector &side = b <= j ? A : B;''',
     r'''      ExprVector &side = b < j ? A : B;'''),

    # -- The Z3 check's constants test flags only a constant in neither side,
    # -- not one in only one side. An interpolant over an A-local or B-local
    # -- variable is reported ITP-OK: the checker is weaker silently; seen
    # -- only if the engine lets such an interpolant through.
    ("itp: Z3 shared-constants check uses and",
     "lib/seahorn/SolverBmc.cc",
     r'''      if (!inA.count(c) || !inB.count(c))''',
     r'''      if (!inA.count(c) && !inB.count(c))'''),

    # -- The Z3 inductive step uses I_j instead of I_{j-1}: it checks I_j &
    # -- F_j & !I_j, which is always unsat. The "not inductive" test never
    # -- fires; the checker is weaker silently.
    ("itp: Z3 inductive step uses the same interpolant",
     "lib/seahorn/SolverBmc.cc",
     r'''      step.push_back(itps[j - 1]);''',
     r'''      step.push_back(itps[j]);'''),

    # -- --horn-bmc-itp-timeout is passed as milliseconds, not seconds: the
    # -- default 60 becomes 60 ms. The second check and the confirmations of
    # -- any non-trivial program time out: "no interpolants: with interpolants
    # -- on, the check answered unknown". Tiny programs may still pass.
    ("itp: itp timeout not converted to ms",
     "lib/seahorn/BmcPass.cc",
     r'''    uint64_t limit = static_cast<uint64_t>(BmcItpTimeout) * 1000;''',
     r'''    uint64_t limit = static_cast<uint64_t>(BmcItpTimeout);'''),

    # -- (v2: retargeted to the new block.) The direct Z3 engine warns on sat
    # -- instead of unsat. With --log=bmc_itp, an unsat run prints no "no
    # -- interpolants: the z3 engine gives none" warning, and a sat run
    # -- prints it.
    ("itp: direct engine warns on sat",
     "lib/seahorn/BmcPass.cc",
     r'''    LOG("bmc_itp", if (!res) {
      outs().flush();''',
     r'''    LOG("bmc_itp", if (res) {
      outs().flush();'''),

    # -- (v2, new) The direct engine's warning no longer flushes the answer
    # -- first. With stdout a pipe or file, the warning on stderr comes before
    # -- "unsat" in a merged log (the answer is flushed only at exit). Seen
    # -- only by a test that checks the order of a merged stream.
    ("itp: direct engine warns before flushing the answer",
     "lib/seahorn/BmcPass.cc",
     r'''    LOG("bmc_itp", if (!res) {
      outs().flush();
      WARN << "no interpolants: the z3 engine gives none (use "''',
     r'''    LOG("bmc_itp", if (!res) {
      WARN << "no interpolants: the z3 engine gives none (use "'''),

    # -- After the NO-ITP line, the Z3 check runs anyway on no interpolants.
    # -- The check file gets a second line per failed run (e.g. "ITP-BAD 0 0
    # -- interpolants for 0 increments", or ITP-OK 0 when increments exist),
    # -- so a failed run can read as OK or BAD to a script.
    ("itp: NO-ITP falls through to the Z3 check",
     "lib/seahorn/BmcPass.cc",
     r'''      log << "NO-ITP " << ms << " ms " << why << "\n";
      return;
    }''',
     r'''      log << "NO-ITP " << ms << " ms " << why << "\n";
    }'''),
]

# -- plan 3.5: CNF and AIGER export (MUTATE_MODE=cnf), written by an agent
# -- that had not seen the tests
# -- (~/builds/seahorn/results/step-3.5-2026-12-17/mutants_cnf.py)
MUTANTS_CNF = [
    # ================================================================
    # Adapter: bitwuzla_solver_impl::write_bitblasted / only_bitvectors
    # ================================================================

    # -- write_bitblasted() is accepted after an add() outside a scope: it
    # -- replaces the Bitwuzla instance, dropping the assertions already
    # -- given, while m_terms keeps them, so the next check answers on an
    # -- empty formula (sat). Seen only by a test that calls it after add();
    # -- the engine always calls it on a fresh solver.
    ("cnf: write_bitblasted accepted after add",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (!m_terms.empty() || !m_scopes.empty())
    return false;
  changed();
  m_options.set(Option::WRITE_CNF, cnf);''',
     r'''  if (!m_scopes.empty())
    return false;
  changed();
  m_options.set(Option::WRITE_CNF, cnf);'''),

    # -- Abstraction is left on (Bitwuzla's default). For widths of 33 bits
    # -- and more, wide *, / and % are left to later rounds, so the first
    # -- round's CNF is only an abstraction yet is labelled "exact". A check
    # -- that decides rewrites the file with the lemmas, so its answer still
    # -- matches: seen only by a wide multiplication under a time limit, or
    # -- a test comparing variable counts (16944 vs 15877 in background.md).
    ("cnf: abstraction left on",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_options.set(Option::WRITE_AIGER, aiger);
  m_options.set(Option::ABSTRACTION, uint64_t{0});
''',
     r'''  m_options.set(Option::WRITE_AIGER, aiger);
'''),

    # -- The CNF and AIGER names are swapped in Bitwuzla's options. With no
    # -- AIGER asked for, no CNF is ever written (NO-CNF, "stopped" or
    # -- "decided without bit-blasting"); with both, the CNF goes to the
    # -- AIGER name and an AIGER-less Bitwuzla writes no CNF.
    ("cnf: CNF and AIGER option names swapped",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_options.set(Option::WRITE_CNF, cnf);
  m_options.set(Option::WRITE_AIGER, aiger);''',
     r'''  m_options.set(Option::WRITE_CNF, aiger);
  m_options.set(Option::WRITE_AIGER, cnf);'''),

    # -- The options are set but the old instance is kept: Bitwuzla copies
    # -- its options when the instance is made, so nothing is ever written.
    # -- Every run refuses the CNF.
    ("cnf: write options set without a new instance",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_bzla.reset();
  m_bzla = newInstance();
  return true;
}

bool bitwuzla_solver_impl::only_bitvectors() const {''',
     r'''  return true;
}

bool bitwuzla_solver_impl::only_bitvectors() const {'''),

    # -- Quantifiers and bound variables count as bit-vectors (FORALL and
    # -- EXISTS have sort Bool, VARIABLE a bit-vector sort, so only the kind
    # -- check caught them). A quantified formula is labelled exact, and its
    # -- CNF is kept even when the check answered unknown. Seen only with a
    # -- quantified side condition (rare in SeaHorn's BMC formulas).
    ("cnf: quantifiers counted as bit-vectors",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    case bitwuzla::Kind::APPLY:
    case bitwuzla::Kind::LAMBDA:
    case bitwuzla::Kind::FORALL:
    case bitwuzla::Kind::EXISTS:
    case bitwuzla::Kind::VARIABLE:
      return false;''',
     r'''    case bitwuzla::Kind::APPLY:
    case bitwuzla::Kind::LAMBDA:
      return false;'''),

    # -- only_bitvectors() looks at the first assertion only. A formula
    # -- whose arrays appear in a later assertion is labelled exact: "exact"
    # -- instead of "decided" in the check lines, and its CNF is kept even
    # -- when the check answered unknown.
    ("cnf: only_bitvectors looks at the first assertion only",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  std::vector<bitwuzla::Term> todo(m_terms.begin(), m_terms.end());''',
     r'''  std::vector<bitwuzla::Term> todo(
      m_terms.begin(), m_terms.begin() + (m_terms.empty() ? 0 : 1));'''),

    # ================================================================
    # Engine: Bitblasted (destructor, keep), moveFile, writeBitblasted
    # ================================================================

    # -- The destructor never removes the temporary directory: one
    # -- sea-bitblast* directory (with bitblast.cnf when refused or not
    # -- named) is leaked per run. Seen only by a test that looks at the
    # -- temporary directory afterwards.
    ("cnf: temporary directory leaked",
     "lib/seahorn/SolverBmc.cc",
     r'''SolverBmcEngine::Bitblasted::~Bitblasted() {
  if (!dir.empty())''',
     r'''SolverBmcEngine::Bitblasted::~Bitblasted() {
  if (dir.empty())'''),

    # -- moveFile() reads rename()'s error code backwards: a rename that
    # -- worked falls through to copy the file that is no longer there, and
    # -- every kept file gives "cannot write ..." (the success message is
    # -- missing); a rename that failed is reported as done, with no file.
    ("cnf: moveFile rename result inverted",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (!llvm::sys::fs::rename(from, to))
    return "";''',
     r'''  if (llvm::sys::fs::rename(from, to))
    return "";'''),

    # -- keep() moves the CNF even when no CNF name was given: a move to ""
    # -- fails, so runs with only --horn-bw-write-aiger or only
    # -- --horn-bw-check-bitblast print an error "cannot write : ...".
    ("cnf: keep moves the CNF without a name",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (!cnf.empty() && !cnf_file.empty()) {''',
     r'''  if (!cnf_file.empty()) {'''),

    # -- keep() moves the CNF but does not record its new place: the file
    # -- is kept, but BmcPass sees cnf_file != the name and prints neither
    # -- "bit-blasted: CNF in ..." nor a warning.
    ("cnf: keep does not record the CNF's new name",
     "lib/seahorn/SolverBmc.cc",
     r'''    why = moveFile(cnf_file, cnf);
    if (why.empty())
      cnf_file = cnf;
''',
     r'''    why = moveFile(cnf_file, cnf);
'''),

    # -- The AIGER file is moved to the CNF's name: with both named, the
    # -- kept CNF is overwritten by the AIGER file and no AIGER file exists;
    # -- with only AIGER named, an error. Needs a Bitwuzla built with AIGER.
    ("cnf: AIGER file moved onto the CNF name",
     "lib/seahorn/SolverBmc.cc",
     r'''    std::string w = moveFile(aig_file, aiger);''',
     r'''    std::string w = moveFile(aig_file, cnf);'''),

    # -- Only Yices is refused: with --horn-bmc-solver=smt-z3 a Bitwuzla
    # -- check writes a CNF anyway, instead of the warning "only Bitwuzla
    # -- bit-blasts".
    ("cnf: z3 engine not refused",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (kind != SolverKind::BITWUZLA) {
    refuse("only Bitwuzla''',
     r'''  if (kind == SolverKind::YICES2) {
    refuse("only Bitwuzla'''),

    # -- The limit is taken as seconds: 5000 ms becomes 5 ms, so the writing
    # -- check stops early ("stopped before bit-blasting", or an exact CNF
    # -- with answer unknown). No effect without a time limit (0 stays 0),
    # -- so seen only by a test with --horn-bmc-timeout or a limit_ms.
    ("cnf: writing check's time limit in seconds",
     "lib/seahorn/SolverBmc.cc",
     r'''  w.set_timeout(limit_ms);''',
     r'''  w.set_timeout(limit_ms / 1000);'''),

    # -- Every formula is labelled exact: "exact" in every check line and
    # -- "the whole formula" in the message, and a formula with arrays whose
    # -- check answered unknown keeps its CNF (calloc.02-like formulas).
    ("cnf: every formula counted as exact",
     "lib/seahorn/SolverBmc.cc",
     r'''  out.exact = w.only_bitvectors();''',
     r'''  out.exact = true;'''),

    # -- The mismatch test is inverted: whenever both checks decide and
    # -- agree (the normal case), an error is printed and the CNF refused.
    ("cnf: agreeing answers refused as a mismatch",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (decided(out.answer) && decided(answer) && out.answer != answer) {''',
     r'''  if (decided(out.answer) && decided(answer) && out.answer == answer) {'''),

    # -- The arrays rule is inverted: a formula with arrays keeps its CNF
    # -- when the check answered unknown (a file that says nothing about the
    # -- formula) and loses it when the check decided.
    ("cnf: arrays kept when undecided, refused when decided",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (!out.exact && !decided(out.answer)) {''',
     r'''  if (!out.exact && decided(out.answer)) {'''),

    # -- Any undecided check is refused, exact or not: an exact CNF of a
    # -- check that ran out of time (the "race other SAT solvers" use) is
    # -- dropped. Seen only by a time-limited exact formula whose SAT call
    # -- times out after the file was written.
    ("cnf: exact formula refused when its check is undecided",
     "lib/seahorn/SolverBmc.cc",
     r'''  if (!out.exact && !decided(out.answer)) {''',
     r'''  if (!decided(out.answer)) {'''),

    # -- The AIGER existence test is inverted: with the installed (no-AIGER)
    # -- Bitwuzla, aig_file names a missing file (AIG-BAD "cannot open", and
    # -- keep() errs); with an AIGER Bitwuzla, the warning "built without
    # -- AIGER support" and no AIGER file.
    ("cnf: AIGER existence test inverted",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (llvm::sys::fs::exists(aig))
      out.aig_file = aig;''',
     r'''    if (!llvm::sys::fs::exists(aig))
      out.aig_file = aig;'''),

    # ================================================================
    # BmcPass: options, warnings, expectedAnswer, checkDimacs,
    # writeBitblasted
    # ================================================================

    # -- The z3 engine (--horn-bmc-solver=z3) warns only for the write
    # -- options: --horn-bw-check-bitblast alone gives no warning (and no
    # -- check lines).
    ("cnf: z3 engine silent for the check option",
     "lib/seahorn/BmcPass.cc",
     r'''    // -- plan 3.5: nor a bit-blasted formula
    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||
        !BwCheckBitblast.empty()) {''',
     r'''    // -- plan 3.5: nor a bit-blasted formula
    if (!BwWriteCnf.empty() || !BwCheckBitblast.empty()) {'''),

    # -- The generic engine ignores --horn-bw-write-aiger alone: nothing is
    # -- written and no warning (with the installed Bitwuzla, the expected
    # -- "no AIGER file: ... without AIGER support" is missing).
    ("cnf: AIGER option alone ignored",
     "lib/seahorn/BmcPass.cc",
     r'''    // -- and one that writes the bit-blasted formula (plan 3.5)
    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||
        !BwCheckBitblast.empty())''',
     r'''    // -- and one that writes the bit-blasted formula (plan 3.5)
    if (!BwWriteCnf.empty() || !BwCheckBitblast.empty())'''),

    # -- Path BMC warns only when all three options are given, so a single
    # -- option is ignored silently.
    ("cnf: path BMC warning needs all three options",
     "lib/seahorn/BmcPass.cc",
     r'''    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||
        !BwCheckBitblast.empty())
      WARN << "no bit-blasted formula: path BMC''',
     r'''    if (!BwWriteCnf.empty() && !BwWriteAiger.empty() &&
        !BwCheckBitblast.empty())
      WARN << "no bit-blasted formula: path BMC'''),

    # -- The check log is truncated instead of appended to: a test that
    # -- runs several programs into one log keeps only the last one's lines.
    ("cnf: check log truncated instead of appended",
     "lib/seahorn/BmcPass.cc",
     r'''                               llvm::sys::fs::OF_Append |
                                   llvm::sys::fs::OF_Text);''',
     r'''                               llvm::sys::fs::OF_Text);'''),

    # -- expectedAnswer() returns unknown instead of asking Z3 when the main
    # -- answer is unknown: an exact CNF of a check that ran out of time is
    # -- reported CNF-UNKNOWN instead of OK/BAD. Seen only when the main
    # -- answer is unknown and the CNF is kept (a time-limited exact formula).
    ("cnf: expectedAnswer skips Z3 on unknown",
     "lib/seahorn/BmcPass.cc",
     r'''    if (res == SolverResult::SAT || res == SolverResult::UNSAT)
      return res;
    solver::z3_solver_impl z3(bmc.efac());''',
     r'''    if (res == SolverResult::SAT || res == SolverResult::UNSAT ||
        res == SolverResult::UNKNOWN)
      return res;
    solver::z3_solver_impl z3(bmc.efac());'''),

    # -- answerText() swaps sat and unsat: the ANSWER field of CNF-/AIG-
    # -- lines and "which answered X" in the message are wrong (the verdict
    # -- itself compares SolverResults, so stays right).
    ("cnf: answerText swaps sat and unsat",
     "lib/seahorn/BmcPass.cc",
     r'''    return r == SolverResult::SAT     ? "sat"
           : r == SolverResult::UNSAT ? "unsat"
                                      : "unknown";''',
     r'''    return r == SolverResult::SAT     ? "unsat"
           : r == SolverResult::UNSAT ? "sat"
                                      : "unknown";'''),

    # -- checkDimacs() says OK only when Z3 answers unsat, whatever the
    # -- formula's answer: every sat formula gets CNF-BAD / AIG-BAD, and an
    # -- unsat CNF of a sat formula would get OK.
    ("cnf: checkDimacs OK only for unsat",
     "lib/seahorn/BmcPass.cc",
     r'''    return r == expected ? "OK" : "BAD";''',
     r'''    return r == SolverResult::UNSAT ? "OK" : "BAD";'''),

    # -- The check option no longer asks for an AIGER file: with only
    # -- --horn-bw-check-bitblast there is no AIG line at all (not even
    # -- NO-AIG with the installed Bitwuzla).
    ("cnf: check option does not ask for AIGER",
     "lib/seahorn/BmcPass.cc",
     r'''    bool wantAig = !aigName.empty() || !BwCheckBitblast.empty();''',
     r'''    bool wantAig = !aigName.empty();'''),

    # -- .xz is no longer refused: the name goes to the aiger library, which
    # -- compresses through a shell command made from it. With the installed
    # -- Bitwuzla the warning is "built without AIGER support" instead of
    # -- "compressed AIGER ... not supported".
    ("cnf: .xz not refused",
     "lib/seahorn/BmcPass.cc",
     r'''    if (StringRef(aigName).ends_with(".gz") ||
        StringRef(aigName).ends_with(".xz")) {''',
     r'''    if (StringRef(aigName).ends_with(".gz")) {'''),

    # -- The refusal of a compressed name is computed but never reported: a
    # -- .gz/.xz AIGER name gives no file and no warning (and no NO-AIG
    # -- line).
    ("cnf: compressed-name refusal lost",
     "lib/seahorn/BmcPass.cc",
     r'''    if (!aigRefused.empty())
      bb.aig_why = aigRefused;
''',
     r''''''),

    # -- ASCII is chosen for .aig and binary for .aag: the kept file's
    # -- format does not match its extension. The AIG- check reads the
    # -- header, not the name, so it still says OK: seen only by a test that
    # -- looks at the kept file's first bytes, with an AIGER Bitwuzla.
    ("cnf: AIGER format chosen by the wrong extension",
     "lib/seahorn/BmcPass.cc",
     r'''                : StringRef(aigName).ends_with(".aag") ? AF::Ascii''',
     r'''                : StringRef(aigName).ends_with(".aig") ? AF::Ascii'''),

    # -- "exact" and "decided" are swapped in the check lines.
    ("cnf: exact and decided swapped in check lines",
     "lib/seahorn/BmcPass.cc",
     r'''    std::string kind = bb.exact ? "exact" : "decided";''',
     r'''    std::string kind = bb.exact ? "decided" : "exact";'''),

    # -- The AIGER file's clauses are written without the .cnf extension, so
    # -- Z3 reads them as SMT-LIB and fails: every AIG line is AIG-BAD
    # -- ("z3 cannot read"). Needs an AIGER Bitwuzla. (".dimacs" would be
    # -- equivalent: Z3 also reads that extension as DIMACS.)
    ("cnf: AIGER clauses file without .cnf extension",
     "lib/seahorn/BmcPass.cc",
     r'''          std::string cnf = bb.dir + "/aig.cnf";''',
     r'''          std::string cnf = bb.dir + "/aig-clauses";'''),

    # -- The "no CNF" warning test is inverted: a refused CNF gives no
    # -- warning at all, and a failed move gives "no CNF: " with no reason.
    ("cnf: no-CNF warning condition inverted",
     "lib/seahorn/BmcPass.cc",
     r'''      else if (!bb.cnf_why.empty())
        WARN << "no CNF: " << bb.cnf_why;''',
     r'''      else if (bb.cnf_why.empty())
        WARN << "no CNF: " << bb.cnf_why;'''),

    # -- The AIGER warning prints the CNF's reason: with the installed
    # -- Bitwuzla and a kept CNF it says "no AIGER file: " with an empty
    # -- reason instead of "... built without AIGER support".
    ("cnf: AIGER warning gives the CNF's reason",
     "lib/seahorn/BmcPass.cc",
     r'''        WARN << "no AIGER file: " << bb.aig_why;''',
     r'''        WARN << "no AIGER file: " << bb.cnf_why;'''),

    # -- The answer is not flushed before the second check: when stdout is
    # -- a pipe, "sat"/"unsat" can come out after the bit-blast messages, or
    # -- not before a long second check. Seen only by a test that looks at
    # -- the order of stdout and stderr in one stream, or that stops
    # -- SeaHorn during the second check; otherwise likely equivalent.
    ("cnf: answer not flushed before the second check",
     "lib/seahorn/BmcPass.cc",
     r'''  void writeBitblasted(SolverBmcEngine &bmc, SolverResult res) {
    outs().flush();
    errs().flush();''',
     r'''  void writeBitblasted(SolverBmcEngine &bmc, SolverResult res) {
    errs().flush();'''),

    # ================================================================
    # BitblastFiles: dimacsHeader, z3CheckDimacs, aigerToDimacs
    # ================================================================

    # -- Comment lines are not skipped: a DIMACS file starting with "c ..."
    # -- has "no header". Bitwuzla writes no comments (aig_printer.cpp), so
    # -- seen only by a unit test of dimacsHeader with comment lines.
    ("cnf: dimacsHeader does not skip comments",
     "lib/seahorn/BitblastFiles.cc",
     r'''    if (line.empty() || line[0] == 'c')''',
     r'''    if (line.empty())'''),

    # -- Variables and clauses swapped: the message says "C variables, V
    # -- clauses", and the CNF- line too.
    ("cnf: dimacsHeader swaps variables and clauses",
     "lib/seahorn/BitblastFiles.cc",
     r'''      vars = v;
      clauses = c;''',
     r'''      vars = c;
      clauses = v;'''),

    # -- Z3's timeout taken as seconds: 60000 ms becomes 60 ms, so larger
    # -- CNFs give CNF-UNKNOWN. Small test formulas solve in well under 60 ms,
    # -- so this may survive.
    ("cnf: z3CheckDimacs timeout divided by 1000",
     "lib/seahorn/BitblastFiles.cc",
     r'''    Z3_params_set_uint(ctx, p, Z3_mk_string_symbol(ctx, "timeout"),
                       timeout_ms);''',
     r'''    Z3_params_set_uint(ctx, p, Z3_mk_string_symbol(ctx, "timeout"),
                       timeout_ms / 1000);'''),

    # -- Z3's sat and unsat are swapped: every decided CNF gets CNF-BAD.
    ("cnf: z3CheckDimacs swaps sat and unsat",
     "lib/seahorn/BitblastFiles.cc",
     r'''    r = b == Z3_L_TRUE    ? solver::SolverResult::SAT
        : b == Z3_L_FALSE ? solver::SolverResult::UNSAT''',
     r'''    r = b == Z3_L_TRUE    ? solver::SolverResult::UNSAT
        : b == Z3_L_FALSE ? solver::SolverResult::SAT'''),

    # -- A file Z3 cannot read gives unknown with no error, so checkDimacs
    # -- says UNKNOWN instead of BAD "z3 cannot read". Seen only by a test
    # -- with a missing or malformed file.
    ("cnf: z3CheckDimacs read error not reported",
     "lib/seahorn/BitblastFiles.cc",
     r'''    err = std::string("z3 cannot read ") + path + ": " +
          Z3_get_error_msg(ctx, ec);''',
     r'''    r = solver::SolverResult::UNKNOWN;'''),

    # -- The continuation bit is kept in the value: every delta of two bytes
    # -- or more (>= 128) is wrong, so binary AIGER files with such gates are
    # -- refused ("a bad AND gate") or give wrong clauses. A tiny binary file
    # -- with only one-byte deltas is unaffected.
    ("cnf: readDelta keeps the continuation bit",
     "lib/seahorn/BitblastFiles.cc",
     r'''    x |= uint64_t(c & 0x7f) << shift;''',
     r'''    x |= uint64_t(c) << shift;'''),

    # -- The magic word is not checked: any first word is read as ASCII
    # -- AIGER. Seen only by a unit test with a non-AIGER header.
    ("cnf: AIGER magic word not checked",
     "lib/seahorn/BitblastFiles.cc",
     r'''  if (!(hs >> fmt >> M >> I >> L >> O >> A) || (fmt != "aag" && fmt != "aig"))''',
     r'''  if (!(hs >> fmt >> M >> I >> L >> O >> A))'''),

    # -- One bad-state/constraint/justice/fairness property is accepted
    # -- (only counts above 1 refused), and its lines are then misread. Seen
    # -- only by a unit test: Bitwuzla writes no properties.
    ("cnf: a single AIGER property accepted",
     "lib/seahorn/BitblastFiles.cc",
     r'''    if (extra != 0)
      return "an AIGER file with properties''',
     r'''    if (extra > 1)
      return "an AIGER file with properties'''),

    # -- Latches are not refused: an ASCII file with latches has its latch
    # -- lines read as outputs (wrong clauses or another refusal), a binary
    # -- one is refused for M != I + A. Seen only by a unit test: Bitwuzla
    # -- writes no latches.
    ("cnf: AIGER latches not refused",
     "lib/seahorn/BitblastFiles.cc",
     r'''  if (L != 0)
    return "an AIGER file with latches";
''',
     r''''''),

    # -- Off by one in the literal range: 2M+1 (the negation of the highest
    # -- variable) is refused. Bitwuzla's outputs or gates often use a
    # -- negated top gate, so many AIGER files are refused ("a bad output
    # -- line" / "a bad AND gate").
    ("cnf: literal range off by one",
     "lib/seahorn/BitblastFiles.cc",
     r'''  auto valid = [&](uint64_t lit) { return lit <= 2 * M + 1; };''',
     r'''  auto valid = [&](uint64_t lit) { return lit < 2 * M + 1; };'''),

    # -- A variable may be defined twice (input and gate, or two gates): the
    # -- clauses then constrain one variable twice. Seen only by a unit test
    # -- with such a file.
    ("cnf: double definition accepted",
     "lib/seahorn/BitblastFiles.cc",
     r'''    if (lit < 2 || (lit & 1) || !valid(lit) || defined[v])''',
     r'''    if (lit < 2 || (lit & 1) || !valid(lit))'''),

    # -- Binary inputs: the last input is not marked defined, so a gate or
    # -- output that uses it is refused ("uses an undefined variable").
    ("cnf: binary inputs off by one",
     "lib/seahorn/BitblastFiles.cc",
     r'''    for (uint64_t i = 1; i <= I; ++i)
      defined[i] = true;''',
     r'''    for (uint64_t i = 1; i < I; ++i)
      defined[i] = true;'''),

    # -- ASCII inputs: one input line too few is read, so the last input
    # -- line is read as the first output and every later section is
    # -- shifted (wrong clauses or a refusal).
    ("cnf: ASCII inputs off by one",
     "lib/seahorn/BitblastFiles.cc",
     r'''    for (uint64_t i = 0; i < I; ++i) {''',
     r'''    for (uint64_t i = 1; i < I; ++i) {'''),

    # -- Binary AND gates: the left-hand side is one variable too low, so
    # -- the first gate redefines the last input: "a bad AND gate" (or, with
    # -- no inputs, the constant).
    ("cnf: binary gate lhs off by one",
     "lib/seahorn/BitblastFiles.cc",
     r'''      lhs = 2 * (I + i + 1);''',
     r'''      lhs = 2 * (I + i);'''),

    # -- Binary AND gates: the second operand is taken from lhs instead of
    # -- from the first operand, so gates compute the wrong function: wrong
    # -- answers on binary AIGER files (both deltas nonzero is the usual
    # -- case).
    ("cnf: binary second operand from lhs",
     "lib/seahorn/BitblastFiles.cc",
     r'''      r1 = r0 - d1;''',
     r'''      r1 = lhs - d1;'''),

    # -- The constant's variable is M instead of M + 1: it collides with the
    # -- highest AIG variable, which the unit clause then forces false.
    # -- Files whose top gate matters (nearly all) get wrong answers.
    ("cnf: constant variable collides with the top variable",
     "lib/seahorn/BitblastFiles.cc",
     r'''  const int64_t K = int64_t(M) + 1;''',
     r'''  const int64_t K = int64_t(M);'''),

    # -- The constant's unit clause has the wrong sign: literal 0 becomes
    # -- true and 1 false. Seen only when a gate or an output uses the
    # -- constant, which Bitwuzla's AIG mostly folds away: may survive.
    ("cnf: constant unit clause sign flipped",
     "lib/seahorn/BitblastFiles.cc",
     r'''  out << -K << " 0\n";''',
     r'''  out << K << " 0\n";'''),

    # -- The third clause of an AND gate drops b: (x | -a) instead of
    # -- (x | -a | -b), which forces x <-> a and a -> b, so satisfiable
    # -- formulas can become unsatisfiable (AIG-BAD on sat formulas).
    ("cnf: AND gate third clause drops b",
     "lib/seahorn/BitblastFiles.cc",
     r'''    out << x << " " << -a << " " << -b << " 0\n";''',
     r'''    out << x << " " << -a << " 0\n";'''),

    # -- The second clause of an AND gate uses a instead of b (copy and
    # -- paste): x -> b is lost, so unsatisfiable formulas can become
    # -- satisfiable (AIG-BAD on unsat formulas that depend on it).
    ("cnf: AND gate second clause uses a",
     "lib/seahorn/BitblastFiles.cc",
     r'''    out << -x << " " << b << " 0\n";''',
     r'''    out << -x << " " << a << " 0\n";'''),

    # -- Outputs are asserted false instead of true: the clauses say some
    # -- input makes every output false. Wrong answers on most files.
    ("cnf: outputs asserted false",
     "lib/seahorn/BitblastFiles.cc",
     r'''    out << lit(o) << " 0\n";''',
     r'''    out << -lit(o) << " 0\n";'''),

    # -- Only the first output is asserted (the header still counts all):
    # -- with several assertions, an unsat formula can become sat. Seen
    # -- only with more than one output whose conjunction matters.
    ("cnf: only the first output asserted",
     "lib/seahorn/BitblastFiles.cc",
     r'''  for (uint64_t o : outs)
    out << lit(o) << " 0\n";''',
     r'''  for (uint64_t o : outs) {
    out << lit(o) << " 0\n";
    break;
  }'''),

    # -- An output that is the constant (literal 0 or 1) is refused as
    # -- "an output that uses an undefined variable". Seen only when an
    # -- assertion bit-blasts to a constant, or by a unit test with one.
    ("cnf: constant output refused",
     "lib/seahorn/BitblastFiles.cc",
     r'''  for (uint64_t lit : outs)
    if ((lit >> 1) != 0 && !defined[lit >> 1])''',
     r'''  for (uint64_t lit : outs)
    if (!defined[lit >> 1])'''),
]

# -- plan 3.6: models with quantifiers (MUTATE_MODE=quant), written by an
# -- agent that had not seen the tests
# -- (~/builds/seahorn/results/step-3.6-2026-12-17/mutants_quant.py)
MUTANTS_QUANT = [
    # -- eval_in_model: an assertion with a narrow-index array equality no
    # -- longer blocks values; shows when such an equality is asserted and a
    # -- value is read (a value instead of nondet)
    ("quant: no narrow guard for assertions",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_narrow_array_eq) {
    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assertion has "
                            "an equality between arrays with narrow indices";);
    return mk<NONDET>(e->efac());
  }
''',
     r''''''),

    # -- eval_in_model: an assumption with a narrow-index array equality no
    # -- longer blocks values; shows after check_with_assumptions with such an
    # -- assumption, then reading a value (a value instead of nondet)
    ("quant: no narrow guard for assumptions",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_assumed_narrow_array_eq) {
    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assumption has "
                            "an equality between arrays with narrow "
                            "indices";);
    return mk<NONDET>(e->efac());
  }
''',
     r''''''),

    # -- eval_in_model: the old blanket guard is back: every value is nondet
    # -- while an assertion has a quantifier; shows when a quantified
    # -- assertion is sat and a quantifier-free term is read (nondet instead of
    # -- a value)
    ("quant: blanket guard on quantified assertions restored",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  // -- (a quantifier in an assertion or assumption is no reason: values come
  // -- from the final model, see hasQuantifier)
  if (m_assumed_narrow_array_eq) {''',
     r'''  if (m_quantified) {
    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assertion has "
                            "a quantifier";);
    return mk<NONDET>(e->efac());
  }
  if (m_assumed_narrow_array_eq) {'''),

    # -- eval_in_model: half of the old guard kept: a quantified assumption
    # -- still blocks every value; shows after check_with_assumptions with a
    # -- quantified assumption that is sat (nondet instead of a value)
    ("quant: assumption guard still counts quantifiers",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_assumed_narrow_array_eq) {
    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assumption has "''',
     r'''  if (m_assumed_narrow_array_eq || m_assumed_quantified) {
    LOG("bitwuzla", WARN << "Bitwuzla model has no values: an assumption has "'''),

    # -- eval_in_model: the term's quantifier search reuses the set the array
    # -- search just filled with every subterm, so it never finds anything
    # -- (same as no per-term quantifier guard); shows when a term with a
    # -- forall or exists inside is read (its abstraction's value instead of
    # -- nondet)
    ("quant: term quantifier search reuses the array search's set",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (hasQuantifier(t, m_no_quantifier)) {
      LOG("bitwuzla", WARN << "Bitwuzla model does not evaluate quantifiers";);''',
     r'''    if (hasQuantifier(t, none)) {
      LOG("bitwuzla", WARN << "Bitwuzla model does not evaluate quantifiers";);'''),

    # -- eval_in_model: the term's own array-equality search only counts
    # -- narrow indices; shows when a term with an equality between arrays with
    # -- indices of 32 bits or more is read (a possibly wrong value instead of
    # -- nondet)
    ("quant: term array guard counts only narrow indices",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (hasArrayEquality(t, none, std::numeric_limits<uint64_t>::max())) {''',
     r'''    if (hasArrayEquality(t, none, WIDE_INDEX)) {'''),

    # -- eval_in_model: the term's array-equality search reuses the guard's
    # -- set of terms with no NARROW equality, so a wide-index equality that
    # -- was asserted is skipped; shows when an asserted term with such an
    # -- equality (or the equality itself) is read (a value instead of
    # -- nondet); a fresh term is still caught
    ("quant: term array guard reuses the assertion cache",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (hasArrayEquality(t, none, std::numeric_limits<uint64_t>::max())) {''',
     r'''    if (hasArrayEquality(t, m_no_array_eq, std::numeric_limits<uint64_t>::max())) {'''),

    # -- eval_in_model: the generation check refuses only models made without
    # -- a sat check; shows when a model is kept across a later check that is
    # -- sat (values of the new model) or across an unknown that never reached
    # -- Bitwuzla, e.g. a non-Bool assumption (old values), instead of nondet
    ("quant: generation check refuses only generation 0",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (generation != m_generation) {
    ERR << "Bitwuzla adapter: a model was used after the solver changed, or "''',
     r'''  if (generation == 0) {
    ERR << "Bitwuzla adapter: a model was used after the solver changed, or "'''),

    # -- eval_in_model: a value that does not decode is returned as a null
    # -- Expr instead of nondet; shows when a term with no value is read
    # -- (a function/lambda, or anything get_value answers with a non-value):
    # -- the caller gets null and crashes or misreads it
    ("quant: undecodable value returned as null",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (Expr v = decode_bitwuzla_value(m_bzla->get_value(t), e->efac()))
      return v;''',
     r'''    return decode_bitwuzla_value(m_bzla->get_value(t), e->efac());'''),

    # -- hasQuantifier: a search that finds a quantifier still marks what it
    # -- visited (the forall and its ancestors) as clean; shows when a
    # -- quantified assertion is added and then that assertion, or a term
    # -- over its forall, is read (a value instead of nondet), and when the
    # -- same quantified term is read twice
    ("quant: hasQuantifier caches terms of a found quantifier",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (u.kind() == bitwuzla::Kind::FORALL ||
        u.kind() == bitwuzla::Kind::EXISTS)
      return true;''',
     r'''    if (u.kind() == bitwuzla::Kind::FORALL ||
        u.kind() == bitwuzla::Kind::EXISTS) {
      clean.insert(seen.begin(), seen.end());
      return true;
    }'''),

    # -- hasQuantifier: an exists does not count; shows when a term with an
    # -- exists inside is read (a value instead of nondet), and an assertion
    # -- with only an exists skips the time limit's child
    ("quant: hasQuantifier ignores exists",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''    if (u.kind() == bitwuzla::Kind::FORALL ||
        u.kind() == bitwuzla::Kind::EXISTS)
      return true;''',
     r'''    if (u.kind() == bitwuzla::Kind::FORALL)
      return true;'''),

    # -- hasQuantifier: descends only below Boolean terms, so a quantifier
    # -- under a bit-vector or array term (an ite's condition inside a
    # -- bit-vector) is missed; shows when such a term is read (a value instead
    # -- of nondet) and for the time limit's child
    ("quant: hasQuantifier descends only into Boolean terms",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''        u.kind() == bitwuzla::Kind::EXISTS)
      return true;
    for (const bitwuzla::Term &ch : u.children())
      todo.push_back(ch);''',
     r'''        u.kind() == bitwuzla::Kind::EXISTS)
      return true;
    if (u.sort().is_bool())
      for (const bitwuzla::Term &ch : u.children())
        todo.push_back(ch);'''),

    # -- guard: assertions set the assumption's narrow flag (which the next
    # -- check clears) and assumptions set the assertions' flag; shows as a
    # -- value after a narrow-index array equality is asserted, and as nondet
    # -- for later checks after such an assumption
    ("quant: guard swaps the narrow flags",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  bool &narrow = assumed ? m_assumed_narrow_array_eq : m_narrow_array_eq;''',
     r'''  bool &narrow = assumed ? m_narrow_array_eq : m_assumed_narrow_array_eq;'''),

    # -- hasArrayEquality: an index of exactly 32 bits counts as narrow; shows
    # -- when an equality between arrays with 32-bit indices is asserted (or
    # -- assumed) and a value is read (nondet instead of a value). Indices of
    # -- 64 bits are unaffected
    ("quant: 32-bit indices count as narrow",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''      if (!index.is_bv() || index.bv_size() < width)''',
     r'''      if (!index.is_bv() || index.bv_size() <= width)'''),

    # -- guard: an asserted quantifier sets the assumption's flag, which
    # -- check() clears before solving, so a quantified assertion under a time
    # -- limit runs without the child and can overrun the limit; shows only
    # -- with a time limit and a quantified check Bitwuzla cannot finish in it
    ("quant: guard swaps the quantified flags",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  bool &quantified = assumed ? m_assumed_quantified : m_quantified;''',
     r'''  bool &quantified = assumed ? m_quantified : m_assumed_quantified;'''),

    # -- push: saves the quantified flag as narrow and vice versa; shows after
    # -- a push/pop when exactly one is set: a narrow equality before the push
    # -- loses its guard (a value instead of nondet), a quantified assertion
    # -- before the push blocks values (nondet instead of a value)
    ("quant: push saves the flags swapped",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''      {m_assertions.size(), m_unsupported, m_narrow_array_eq, m_quantified});''',
     r'''      {m_assertions.size(), m_unsupported, m_quantified, m_narrow_array_eq});'''),

    # -- pop: the narrow flag of the popped scope stays; shows after push, a
    # -- narrow-index array equality, pop, and a sat check (nondet instead of a
    # -- value)
    ("quant: pop keeps the narrow flag",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_narrow_array_eq = s.narrow_array_eq;
  m_quantified = s.quantified;''',
     r'''  m_quantified = s.quantified;'''),

    # -- reset: the narrow flag stays; shows after a narrow-index array
    # -- equality, reset, new assertions and a sat check (nondet instead of a
    # -- value)
    ("quant: reset keeps the narrow flag",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_scopes.clear();
  m_narrow_array_eq = false;
  m_quantified = false;''',
     r'''  m_scopes.clear();
  m_quantified = false;'''),

    # -- check(): the narrow flag of the last check's assumptions stays; shows
    # -- after check_with_assumptions with a narrow-index array equality, then
    # -- a plain sat check (nondet instead of a value)
    ("quant: check keeps the assumptions' narrow flag",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''SolverResult bitwuzla_solver_impl::check() {
  changed();
  m_assumptions.clear();
  m_assumed_narrow_array_eq = false;
  m_assumed_quantified = false;''',
     r'''SolverResult bitwuzla_solver_impl::check() {
  changed();
  m_assumptions.clear();
  m_assumed_quantified = false;'''),

    # -- solve: the time limit's child runs only for quantified assertions, so
    # -- a quantified assumption under a time limit can overrun it; shows only
    # -- with a time limit and a quantified assumption Bitwuzla cannot decide
    # -- in it
    ("quant: time limit ignores quantified assumptions",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_timeout_ms != 0 && (m_quantified || m_assumed_quantified) &&''',
     r'''  if (m_timeout_ms != 0 && m_quantified &&'''),
]

# -- plan 3.3 added enable_assertion_cores() (a second "changed();
# -- enableCores();"), cleared m_assertion_cores in reset(), and made the
# -- engine's setTimeout() remember its limit: these earlier mutants keep
# -- their bug on the new code (found 2026-12-16 by a dry run: each matched
# -- 0 or 2 times)
RETARGETED_33 = {
    'interface: assumption check keeps generation':
        ('  changed();\n  enableCores();\n  m_assumptions.clear();',
         '  enableCores();\n  m_assumptions.clear();'),
    'interface2: reset keeps cores flag':
        ('  m_cores = false;\n  m_assertion_cores = false;\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);',
         '  m_assertion_cores = false;\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);'),
    'interface2: reset leaves option on':
        ('  m_cores = false;\n  m_assertion_cores = false;\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);',
         '  m_cores = false;\n  m_assertion_cores = false;'),
    'timeout-bmc: setTimeout ignores the result':
        ('    m_timeout_ms = ms;\n    return m_new_smt_solver->set_timeout(ms);',
         '    m_timeout_ms = ms;\n    m_new_smt_solver->set_timeout(ms);\n    return true;'),
}
assert set(RETARGETED_33) <= {m[0] for m in MUTANTS + MUTANTS_BMC}
MUTANTS = [(n, f) + RETARGETED_33.get(n, (o, w)) for n, f, o, w in MUTANTS]

# -- plan 3.5 added write_bitblasted(), which also ends in "m_bzla.reset();
# -- m_bzla = newInstance();": this earlier mutant matched twice (found
# -- 2026-12-17 by a dry run on the 3.6 code); it keeps its bug in reset()
RETARGETED_35 = {
    'reset keeps the assertions':
        ('  m_options.set(Option::PRODUCE_INTERPOLANTS, false);\n'
         '  m_bzla.reset();\n  m_bzla = newInstance();\n',
         '  m_options.set(Option::PRODUCE_INTERPOLANTS, false);\n'),
}
MUTANTS = [(n, f) + RETARGETED_35.get(n, (o, w)) for n, f, o, w in MUTANTS]

# -- the plan 3.5 review fixes (2026-12-17) moved or repeated the text of
# -- these mutants; each keeps its bug on the new code
RETARGETED_35R = {
    'interface: assumed narrow guard not cleared':
        ('  m_assumed_narrow_array_eq = false;\n'
         '  m_assumed_quantified = false;\n'
         '  if (refuseAfterWriting("a check with assumptions"))',
         '  m_assumed_quantified = false;\n'
         '  if (refuseAfterWriting("a check with assumptions"))'),
    'cnf: AIGER existence test inverted':
        ('    if (!llvm::sys::fs::exists(aig)) {\n      out.aig_why =',
         '    if (llvm::sys::fs::exists(aig)) {\n      out.aig_why ='),
    'cnf: AIGER option alone ignored':
        ('    // -- the files every round)\n'
         '    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||\n'
         '        !BwCheckBitblast.empty())',
         '    // -- the files every round)\n'
         '    if (!BwWriteCnf.empty() || !BwCheckBitblast.empty())'),
    'cnf: path BMC warning needs all three options':
        ('    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||\n'
         '        !BwCheckBitblast.empty()) {\n'
         '      WARN << "no bit-blasted formula: path BMC',
         '    if (!BwWriteCnf.empty() && !BwWriteAiger.empty() &&\n'
         '        !BwCheckBitblast.empty()) {\n'
         '      WARN << "no bit-blasted formula: path BMC'),
    'cnf: .xz not refused':
        ('    } else if (StringRef(aigName).ends_with(".gz") ||\n'
         '               StringRef(aigName).ends_with(".xz")) {',
         '    } else if (StringRef(aigName).ends_with(".gz")) {'),
    'cnf: AIGER clauses file without .cnf extension':
        ('          std::string cnf = bb.tmp("aig.cnf");',
         '          std::string cnf = bb.tmp("aig-clauses");'),
    'cnf: dimacsHeader does not skip comments':
        ("  while (std::getline(in, line)) {\n"
         "    if (line.empty() || line[0] == 'c')\n"
         "      continue;\n"
         "    std::istringstream ls(line);\n"
         "    std::string p, cnf;",
         "  while (std::getline(in, line)) {\n"
         "    if (line.empty())\n"
         "      continue;\n"
         "    std::istringstream ls(line);\n"
         "    std::string p, cnf;"),
}
MUTANTS = [(n, f) + RETARGETED_35R.get(n, (o, w)) for n, f, o, w in MUTANTS]
MUTANTS_CNF = [(n, f) + RETARGETED_35R.get(n, (o, w)) for n, f, o, w in MUTANTS_CNF]

# -- plan 3.5: planted bugs for the fixes after the fresh review, by a second
# -- agent that had not seen the tests (results/step-3.5-2026-12-17/
# -- mutants_cnf_fix.py); MUTATE_MODE=cnf runs them with MUTANTS_CNF
MUTANTS_CNF_FIX = [
    # ================================================================
    # BitblastFiles: dimacsComplete
    # ================================================================

    # -- A token that is not a number is accepted: strtoll reads its prefix
    # -- ("12x" as 12, "x" as 0, which ends a clause). Bitwuzla only writes
    # -- numbers, and a file cut short ends in a number prefix, so this
    # -- shows only in a unit test with a non-numeric token.
    ("cnf-fix: dimacsComplete accepts non-numeric tokens",
     "lib/seahorn/BitblastFiles.cc",
     r'''      if (tok.empty() || *end != '\0')''',
     r'''      if (tok.empty())'''),

    # -- A 0 ends the count but not the open clause: every file with a
    # -- literal is refused as "the last clause is not ended", so every CNF
    # -- is refused (NO-CNF "Bitwuzla's CNF is incomplete").
    ("cnf-fix: dimacsComplete never closes a clause",
     "lib/seahorn/BitblastFiles.cc",
     r'''      if (lit == 0) {
        ++found;
        open = false;
        continue;
      }''',
     r'''      if (lit == 0) {
        ++found;
        continue;
      }'''),

    # -- Off by one: the header's highest variable is refused as "above the
    # -- header's" count. Bitwuzla numbers its variables 1..V and uses V, so
    # -- every non-empty CNF is refused.
    ("cnf-fix: dimacsComplete variable range off by one",
     "lib/seahorn/BitblastFiles.cc",
     r'''      if (v > vars)''',
     r'''      if (v >= vars)'''),

    # -- A negative literal is cast without its sign, so it becomes a huge
    # -- variable: every CNF with a negative literal (nearly all) is refused.
    ("cnf-fix: dimacsComplete negative literal not negated",
     "lib/seahorn/BitblastFiles.cc",
     r'''      uint64_t v = lit < 0 ? uint64_t(-lit) : uint64_t(lit);''',
     r'''      uint64_t v = uint64_t(lit);'''),

    # -- Only extra clauses are refused, not missing ones: a file cut short
    # -- (the case the fix is for) whose last clause ends on a line break is
    # -- accepted. Shows only in a test with a truncated CNF.
    ("cnf-fix: dimacsComplete accepts too few clauses",
     "lib/seahorn/BitblastFiles.cc",
     r'''  if (found != clauses)''',
     r'''  if (found > clauses)'''),

    # ================================================================
    # Engine: Bitblasted::tmp, moveFile, writeBitblasted
    # ================================================================

    # -- The temporary files are not registered with RemoveFileOnSignal, so
    # -- a run killed during the second check (sea --cpu) leaves them.
    # -- Shows only in a test that kills SeaHorn and looks at the temporary
    # -- directory: likely to survive.
    ("cnf-fix: temporary files not removed on a signal",
     "lib/seahorn/SolverBmc.cc",
     r'''  llvm::sys::RemoveFileOnSignal(f);
  m_on_signal.push_back(f);''',
     r'''  m_on_signal.push_back(f);'''),

    # -- The "/" between directory and name is missing: the files are
    # -- written next to the sea-bitblast-* directory, not inside it, so
    # -- remove_directories() does not remove them and every run leaves
    # -- bitblast.cnf files in the temporary directory. Answers and lines
    # -- are unchanged: shows only in a test that looks for leftovers.
    ("cnf-fix: temporary files outside the directory",
     "lib/seahorn/SolverBmc.cc",
     r'''  std::string f = dir + "/" + name;''',
     r'''  std::string f = dir + name;'''),

    # -- Across file systems, the copy goes straight to the target and the
    # -- empty .part file is then renamed over it: the kept file is empty.
    # -- Runs only when rename() fails (temporary directory and target on
    # -- different file systems): likely to survive.
    ("cnf-fix: cross-file-system copy over the target",
     "lib/seahorn/SolverBmc.cc",
     r'''  std::error_code ec = llvm::sys::fs::copy_file(from, partName);''',
     r'''  std::error_code ec = llvm::sys::fs::copy_file(from, to);'''),

    # -- The result of add() is ignored, so the "could not be encoded"
    # -- refusal is lost: the check answers unknown without running
    # -- Bitwuzla, and the reason becomes "Bitwuzla stopped before
    # -- bit-blasting the formula (its check answered unknown)". Shows only
    # -- with an assertion Bitwuzla cannot encode, by its reason text.
    ("cnf-fix: encoding failure not noticed",
     "lib/seahorn/SolverBmc.cc",
     r'''    encoded &= w.add(e);''',
     r'''    w.add(e);'''),

    # -- dimacsComplete() gets the variables and clauses swapped: the clause
    # -- count is compared with the variable count, so every CNF whose two
    # -- counts differ (all real ones) is refused as incomplete.
    ("cnf-fix: dimacsComplete called with counts swapped",
     "lib/seahorn/SolverBmc.cc",
     r'''  std::string cut = bitblast::dimacsComplete(cnf, out.vars, out.clauses);''',
     r'''  std::string cut = bitblast::dimacsComplete(cnf, out.clauses, out.vars);'''),

    # -- The read-back writes its clauses over the AIGER file itself (the
    # -- reader has finished reading before it opens the output), so the kept
    # -- "AIGER" file is DIMACS: the AIG- check gives AIG-BAD "not an AIGER
    # -- header". Needs a Bitwuzla built with AIGER.
    ("cnf-fix: AIGER read-back overwrites the AIGER file",
     "lib/seahorn/SolverBmc.cc",
     r'''      std::string why = bitblast::aigerToDimacs(aig, out.tmp("readback.cnf"),''',
     r'''      std::string why = bitblast::aigerToDimacs(aig, aig,'''),

    # -- The existence test is inverted: with the installed Bitwuzla (no
    # -- AIGER) the missing file is read back, and the reason becomes
    # -- "cannot be read back (cannot open ...)" instead of "built without
    # -- AIGER support"; with an AIGER Bitwuzla, the file is never kept.
    ("cnf-fix: AIGER existence test inverted before read-back",
     "lib/seahorn/SolverBmc.cc",
     r'''    if (!llvm::sys::fs::exists(aig)) {''',
     r'''    if (llvm::sys::fs::exists(aig)) {'''),

    # ================================================================
    # BmcPass: sameFile, logNoBitblast, warnNotSolved, writeBitblasted,
    # the order of the second check
    # ================================================================

    # -- sameFile() no longer compares the paths, only asks the file system:
    # -- equivalent() fails when a file does not exist yet, so the same name
    # -- for the check log and a new CNF (or for CNF and AIGER) is not
    # -- refused on a first run. Shows only when the files do not exist yet.
    ("cnf-fix: sameFile skips the path comparison",
     "lib/seahorn/BmcPass.cc",
     r'''    if (x == y)
      return true;
    bool eq = false;''',
     r'''    bool eq = false;'''),

    # -- A failed equivalent() (a file that does not exist yet) counts as
    # -- the same file: any run with a check log and a CNF or AIGER name
    # -- that does not exist yet is refused ("names the file of ..."), and
    # -- any new AIGER name is refused as "names the CNF's file".
    ("cnf-fix: sameFile treats an error as the same file",
     "lib/seahorn/BmcPass.cc",
     r'''    return !llvm::sys::fs::equivalent(a, b, eq) && eq;''',
     r'''    return !llvm::sys::fs::equivalent(a, b, eq) || eq;'''),

    # -- Only a check log naming the CNF is refused: a check log naming the
    # -- AIGER file gets its lines appended to the AIGER file (and the file
    # -- then moved over it, or the log lost).
    ("cnf-fix: check log naming the AIGER file not refused",
     "lib/seahorn/BmcPass.cc",
     r'''    if (sameFile(BwCheckBitblast, BwWriteCnf) ||
        sameFile(BwCheckBitblast, BwWriteAiger)) {''',
     r'''    if (sameFile(BwCheckBitblast, BwWriteCnf)) {'''),

    # -- A compressed CNF name is refused in words but the CNF is still
    # -- kept: the warning "no CNF: compressed CNF ..." is printed and a
    # -- plain DIMACS file is moved to the .gz/.xz name anyway.
    ("cnf-fix: refused compressed CNF still kept",
     "lib/seahorn/BmcPass.cc",
     r'''      bb.cnf_why = cnfRefused;
      bb.cnf_file.clear();''',
     r'''      bb.cnf_why = cnfRefused;'''),

    # -- The AIGER name is compared with the CNF's as strings, so two empty
    # -- names are "the same": a run with only --horn-bw-check-bitblast (or
    # -- with neither name) gets NO-AIG "--horn-bw-write-aiger names the
    # -- CNF's file" instead of the AIGER reason; "./a.cnf" and "a.cnf" are
    # -- no longer caught.
    ("cnf-fix: AIGER and CNF names compared as strings",
     "lib/seahorn/BmcPass.cc",
     r'''    if (sameFile(aigName, BwWriteCnf)) {''',
     r'''    if (aigName == BwWriteCnf) {'''),

    # -- logNoBitblast()'s guard is inverted: with a check log, the z3
    # -- engine and path BMC write no NO-CNF/NO-AIG lines; without one, it
    # -- tries to open "" and prints "cannot open : ...".
    ("cnf-fix: logNoBitblast guard inverted",
     "lib/seahorn/BmcPass.cc",
     r'''    if (BwCheckBitblast.empty())
      return;''',
     r'''    if (!BwCheckBitblast.empty())
      return;'''),

    # -- The generic engine (smt-bw, smt-z3) forgets the warning when SeaHorn
    # -- stops before solving (the z3 engine still warns): the options are
    # -- ignored silently.
    ("cnf-fix: generic engine does not warn when not solving",
     "lib/seahorn/BmcPass.cc",
     r'''    Stats::uset("bmc.circ_sz", boolop::circSize(bmc.getFormula()));

    if (m_out)
      bmc.toSmtLib(*m_out);

    if (!m_solve) {
      LOG("bmc", errs() << "Stopping before solving\n";);
      warnNotSolved();''',
     r'''    Stats::uset("bmc.circ_sz", boolop::circSize(bmc.getFormula()));

    if (m_out)
      bmc.toSmtLib(*m_out);

    if (!m_solve) {
      LOG("bmc", errs() << "Stopping before solving\n";);'''),

    # -- The second check runs before the counterexample again (the order
    # -- before the review): with --cex or --log=cex the trace and harness
    # -- come after the second check, so a long second check (or a run
    # -- killed in it) delays or loses them. Answers and check lines are the
    # -- same: shows only in a test of the output order, or one that stops
    # -- SeaHorn during the second check. Likely to survive.
    ("cnf-fix: second check before the counterexample",
     "lib/seahorn/BmcPass.cc",
     r'''    LOG("bmc_itp", if (res == SolverResult::UNSAT) printInterpolants(bmc));
    LOG("cex", {
      if (res == SolverResult::SAT) {
        errs() << "Analyzed Function:\n" << F << "\n";
        errs() << "Trace \n";
        SolverBmcTraceTy trace(bmc.getTrace());
        trace.print(errs());
        StringRef CexFileRef(HornCexFile);
        if (CexFileRef != "") {
          if (CexFileRef.ends_with(".ll") || CexFileRef.ends_with(".bc")) {
            auto const &tli = m_tliGetter(F);
            auto const &dl = F.getParent()->getDataLayout();
            if (BmcCexGen) {
              cexGen::CexExeGenerator<SolverBmcTraceTy> cex(trace, dl, tli,
                                                            F.getContext());
              cex.saveCexModuleToFile(CexFileRef);
            } else {
              BmcTraceWrapper<SolverBmcTraceTy> trace_wrapper(trace);
              dumpLLVMCex(trace_wrapper, CexFileRef, dl, tli, F.getContext());
            }
          } else {
            WARN << "The Bmc engine only generates harnesses in bitcode "
                    "format";
          }
        }
      }
    });

    // -- and one that writes the bit-blasted formula (plan 3.5), after the
    // -- counterexample: it can take longer than the main check (it rewrites
    // -- the files every round)
    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||
        !BwCheckBitblast.empty())
      writeBitblasted(bmc, res);
  }''',
     r'''    LOG("bmc_itp", if (res == SolverResult::UNSAT) printInterpolants(bmc));
    // -- and one that writes the bit-blasted formula (plan 3.5)
    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||
        !BwCheckBitblast.empty())
      writeBitblasted(bmc, res);
    LOG("cex", {
      if (res == SolverResult::SAT) {
        errs() << "Analyzed Function:\n" << F << "\n";
        errs() << "Trace \n";
        SolverBmcTraceTy trace(bmc.getTrace());
        trace.print(errs());
        StringRef CexFileRef(HornCexFile);
        if (CexFileRef != "") {
          if (CexFileRef.ends_with(".ll") || CexFileRef.ends_with(".bc")) {
            auto const &tli = m_tliGetter(F);
            auto const &dl = F.getParent()->getDataLayout();
            if (BmcCexGen) {
              cexGen::CexExeGenerator<SolverBmcTraceTy> cex(trace, dl, tli,
                                                            F.getContext());
              cex.saveCexModuleToFile(CexFileRef);
            } else {
              BmcTraceWrapper<SolverBmcTraceTy> trace_wrapper(trace);
              dumpLLVMCex(trace_wrapper, CexFileRef, dl, tli, F.getContext());
            }
          } else {
            WARN << "The Bmc engine only generates harnesses in bitcode "
                    "format";
          }
        }
      }
    });
  }'''),

    # ================================================================
    # Adapter: refuseAfterWriting, m_writes_files, only_bitvectors
    # ================================================================

    # -- write_bitblasted() does not record that files are written, so
    # -- push, pop and assumption checks are accepted afterwards and the
    # -- files keep popped outputs. Shows only in a unit test: the engine
    # -- never pushes on its writing solver.
    ("cnf-fix: write_bitblasted does not set m_writes_files",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  m_options.set(Option::ABSTRACTION, uint64_t{0});
  m_writes_files = true;
''',
     r'''  m_options.set(Option::ABSTRACTION, uint64_t{0});
'''),

    # -- A refused push/pop/assumption is skipped but does not make later
    # -- checks unknown: after a refused pop, the next check answers on the
    # -- unpopped formula (a wrong answer), and only_bitvectors() still
    # -- answers. Shows only in a unit test.
    ("cnf-fix: refusal after writing does not lose the solver",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (m_lost.empty())
    m_lost = std::string(what) + " after write_bitblasted()";
  return true;''',
     r'''  return true;'''),

    # -- The guard is inverted: every solver that does not write files
    # -- refuses push, pop and checks with assumptions (path BMC, cores,
    # -- interpolants with smt-bw all answer unknown), while a writing solver
    # -- accepts them.
    ("cnf-fix: refuseAfterWriting guard inverted",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (!m_writes_files)
    return false;''',
     r'''  if (m_writes_files)
    return false;'''),

    # -- pop() is not refused after write_bitblasted(): it pops, and the
    # -- files keep the popped assertions as outputs (wrong answers in a
    # -- CNF written by a later check). Shows only in a unit test.
    ("cnf-fix: pop not refused after writing",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  if (refuseAfterWriting("pop"))
    return;
''',
     r''''''),

    # -- only_bitvectors() answers from the terms even after a refused push,
    # -- pop or assumption: true where it should be false. Shows only in a
    # -- unit test.
    ("cnf-fix: only_bitvectors ignores a lost solver",
     "lib/seahorn/Smt/BitwuzlaSolverImpl.cc",
     r'''  // -- (after a refused push, pop or assumption, nothing is known)
  if (!m_lost.empty())
    return false;
''',
     r'''  // -- (after a refused push, pop or assumption, nothing is known)
'''),
]
MUTANTS_CNF = MUTANTS_CNF + MUTANTS_CNF_FIX

# -- plan 3.6 removed the guard this mutant weakens (a quantifier in an
# -- assumption no longer blanks the model): its bug is now the intended
# -- behaviour, so it is dropped
DROPPED_36 = {'interface: model ignores assumed quantifier'}
MUTANTS = [m for m in MUTANTS if m[0] not in DROPPED_36]
# -- plan 3.8: by a separate agent that did not see the tests
# -- (results/step-3.8-2026-12-17/mutants_inc.py, pasted unchanged)
# Planted bugs (mutants) for plan step 3.8: incremental BMC of a loop
# (code.diff, design.md). Written without seeing the tests. Each entry is
# (name, file relative to the SeaHorn tree, old text, new text); `old`
# occurs exactly once in the file, and the lines it changes are + lines of
# code.diff. Each one is applied alone to the unmodified tree.
#
# Notation: E the entry, H the loop head, X the exit; bound i = executions
# that visit H i times. "The chain" is SolverBmcEngine::solveIncremental;
# "the fresh engine" is BmcPass's confirmation of a sat (fresh(i)).
#
# Bugs meant to make the chain itself answer sat on a safe program (the
# fresh engine should then refuse: ERR and answer unknown):
#   "inc: exit constraints copied after they are dropped"   (both modes)
#   "inc: push mode pops before the exit check"             (push, default)
#   "inc: assume mode checks without the assumption"        (assume)
# and, for programs whose safety depends on the loop's history:
#   "inc: visit constraints sent before the visit is encoded"
#   "inc: store snapshot taken before the visit"
#
# Two mutants touch Python files (py/sea/commands.py, py/seapy): they take
# effect only once the build is installed (py/CMakeLists.txt installs them),
# so the harness must run `install` before the tests for those two.

MUTANTS_INC = [
    # ================================================================
    # lib/seahorn/SolverBmc.cc: SolverBmcEngine::solveIncremental
    # ================================================================

    # -- The exit edge is looked up backwards (X->H, which no graph has):
    # -- `leave` is null, so no bound's exit is ever checked and every
    # -- bound is unsat. A failure after or inside the loop is missed:
    # -- "unsat within K visits" (or complete) where the answer is sat.
    ("inc: exit edge looked up from X to H",
     "lib/seahorn/SolverBmc.cc",
     r'''  const CpEdge *leave = m_cpg->getEdge(head, exit);''',
     r'''  const CpEdge *leave = m_cpg->getEdge(exit, head);'''),

    # -- The constraints of the visit are sent to the solver before the
    # -- visit is encoded, so they are still in m_side[added, end) when the
    # -- exit is encoded: they go into the exit check, then m_side.resize
    # -- drops them, and they never reach the solver for good. Bound 1 is
    # -- still right; from bound 2 the state at the previous visit is
    # -- unconstrained (E->H and earlier H->H are lost), so the chain can
    # -- answer sat on a safe program whose assertion depends on the loop's
    # -- history (a counter, a sum); the fresh engine then refuses: unknown.
    # -- The reachability check sees nothing new, so the chain is never
    # -- complete either.
    ("inc: visit constraints sent before the visit is encoded",
     "lib/seahorn/SolverBmc.cc",
     r'''    vcgen.genVcForCpEdge(*m_semCtx, i == 1 ? *enter : *loop);
    for (; added < m_side.size(); ++added)
      m_new_smt_solver->add(m_side[added]);''',
     r'''    for (; added < m_side.size(); ++added)
      m_new_smt_solver->add(m_side[added]);
    vcgen.genVcForCpEdge(*m_semCtx, i == 1 ? *enter : *loop);'''),

    # -- When H cannot be visited i times the answer is unsat but not
    # -- marked complete: stderr says "unsat within i visits" instead of
    # -- "for every bound", and INC-END says bounded. The answer (unsat) is
    # -- unchanged; shows on a loop that always exits within K visits.
    ("inc: complete flag not set when the head is unreachable",
     "lib/seahorn/SolverBmc.cc",
     r'''      res.answer = SolverResult::UNSAT;
      res.complete = true;
''',
     r'''      res.answer = SolverResult::UNSAT;
'''),

    # -- After K bounds without a failure the chain claims completeness:
    # -- stderr "unsat for every bound (the loop head cannot be visited K
    # -- times)" and INC-END complete, though only K visits were checked.
    # -- The answer (unsat) is unchanged.
    ("inc: complete claimed after bound K",
     "lib/seahorn/SolverBmc.cc",
     r'''  res.answer = SolverResult::UNSAT;
  return res;
}''',
     r'''  res.answer = SolverResult::UNSAT;
  res.complete = true;
  return res;
}'''),

    # -- Off by one: bounds 1..K-1 are checked, not 1..K. A failure that
    # -- needs exactly K visits is missed (unsat), and the bound reported is
    # -- K-1; with K = 1 no bound is checked ("unsat within 0 visits").
    ("inc: only K-1 bounds checked",
     "lib/seahorn/SolverBmc.cc",
     r'''  for (unsigned i = 1; i <= maxBound; ++i) {''',
     r'''  for (unsigned i = 1; i < maxBound; ++i) {'''),

    # -- The bound reported is one lower than the bound checked. A sat at
    # -- bound i is confirmed on bound i-1, which (for a failure that needs
    # -- exactly i visits) is unsat: ERR and answer unknown. stderr and
    # -- INC-END give the wrong bound for unsat answers too.
    ("inc: bound reported one too low",
     "lib/seahorn/SolverBmc.cc",
     r'''    res.bound = i;''',
     r'''    res.bound = i - 1;'''),

    # -- The store is copied before the visit instead of before the exit,
    # -- so "restoring" it after the exit also undoes the visit: each H->H
    # -- is encoded from the store before the previous visit (at i = 2, the
    # -- store before E->H, where every register of H is a fresh, free
    # -- value). The exit is then checked from an unconstrained loop state:
    # -- the chain can answer sat on a safe program (fresh engine refuses:
    # -- unknown), and a failure that needs exactly i > 2 visits is found at
    # -- the wrong bound or not at all.
    ("inc: store snapshot taken before the visit",
     "lib/seahorn/SolverBmc.cc",
     r'''    // -- the i-th visit of H
    vcgen.genVcForCpEdge(*m_semCtx, i == 1 ? *enter : *loop);
    for (; added < m_side.size(); ++added)
      m_new_smt_solver->add(m_side[added]);
    if (m_new_smt_solver->check() == SolverResult::UNSAT) {
      onBound(i, SolverResult::UNSAT, ms());
      res.answer = SolverResult::UNSAT;
      res.complete = true;
      return res;
    }
    // -- out of the loop from there (none if the graph has no H->X)
    SolverResult r = SolverResult::UNSAT;
    if (leave) {
      SymStore at(m_ctxState);
''',
     r'''    SymStore at(m_ctxState);
    // -- the i-th visit of H
    vcgen.genVcForCpEdge(*m_semCtx, i == 1 ? *enter : *loop);
    for (; added < m_side.size(); ++added)
      m_new_smt_solver->add(m_side[added]);
    if (m_new_smt_solver->check() == SolverResult::UNSAT) {
      onBound(i, SolverResult::UNSAT, ms());
      res.answer = SolverResult::UNSAT;
      res.complete = true;
      return res;
    }
    // -- out of the loop from there (none if the graph has no H->X)
    SolverResult r = SolverResult::UNSAT;
    if (leave) {
'''),

    # -- H->X's constraints are not dropped from the side list, so the next
    # -- iteration adds them to the solver for good. They were unsat with
    # -- the chain at bound i, so from bound i+1 the solver is unsat: the
    # -- chain stops with a complete unsat at bound i+1. A failure at bound
    # -- 2 or later is missed, and "unsat for every bound" is claimed.
    ("inc: exit constraints kept in the side list",
     "lib/seahorn/SolverBmc.cc",
     r'''      m_side.resize(added);
      m_ctxState = at;''',
     r'''      m_ctxState = at;'''),

    # -- The exit's constraints are copied after the side list is cut back,
    # -- so `out` is empty: the exit check is the chain alone (H reachable),
    # -- which is sat at bound 1 whenever the loop can be entered. The chain
    # -- answers sat on safe programs (in both modes); the fresh engine
    # -- answers unsat, so SeaHorn prints the ERR and answers unknown.
    ("inc: exit constraints copied after they are dropped",
     "lib/seahorn/SolverBmc.cc",
     r'''      ExprVector out(m_side.begin() + added, m_side.end());
      m_side.resize(added);''',
     r'''      m_side.resize(added);
      ExprVector out(m_side.begin() + added, m_side.end());'''),

    # -- Push mode (the default) pops the exit's scope before checking, so
    # -- the check has no exit constraints: sat at bound 1 whenever H is
    # -- reachable. The chain answers sat on safe programs; the fresh
    # -- engine refuses (ERR, unknown). Assume mode is unchanged.
    ("inc: push mode pops before the exit check",
     "lib/seahorn/SolverBmc.cc",
     r'''        r = m_new_smt_solver->check();
        m_new_smt_solver->pop();''',
     r'''        m_new_smt_solver->pop();
        r = m_new_smt_solver->check();'''),

    # -- Assume mode checks without the literal assumed: the solver makes
    # -- a_i false, which switches the exit off, so the check is H's
    # -- reachability: sat at bound 1 whenever H is reachable. The chain
    # -- answers sat on safe programs with --horn-bmc-inc-mode=assume; the
    # -- fresh engine refuses (ERR, unknown). Push mode is unchanged.
    ("inc: assume mode checks without the assumption",
     "lib/seahorn/SolverBmc.cc",
     r'''        r = m_new_smt_solver->check_with_assumptions(
            llvm::make_range(lits.cbegin(), lits.cend()));''',
     r'''        r = m_new_smt_solver->check();'''),

    # -- Assume mode uses the same literal at every bound. After bound 1 is
    # -- unsat its negation is asserted, so every later check under that
    # -- literal is unsat at once: in assume mode a failure at bound 2 or
    # -- later is missed ("unsat within K visits").
    ("inc: assume mode reuses one literal for every bound",
     "lib/seahorn/SolverBmc.cc",
     r'''mkTerm<std::string>("sea.inc.exit." + std::to_string(i), m_efac)''',
     r'''mkTerm<std::string>(std::string("sea.inc.exit"), m_efac)'''),

    # -- Assume mode asserts the literal itself, not its negation, after an
    # -- unsat exit: that forces the exit's constraints, which were unsat,
    # -- so the next reachability check is unsat and the chain stops with a
    # -- complete unsat at bound 2. A failure at bound 2 or later is missed.
    ("inc: assume mode asserts the literal instead of its negation",
     "lib/seahorn/SolverBmc.cc",
     r'''          m_new_smt_solver->add(mk<NEG>(a));''',
     r'''          m_new_smt_solver->add(a);'''),

    # -- The callback is called only for bounds that continue the chain:
    # -- the bound that answers sat or unknown gets no INC line (and no
    # -- restarted check) in --horn-bmc-inc-check, and no "bound i" line
    # -- with --log=bmc. The answer is unchanged.
    ("inc: callback skipped for the bound that stops the chain",
     "lib/seahorn/SolverBmc.cc",
     r'''    onBound(i, r, ms());
    if (r != SolverResult::UNSAT) {
      res.answer = r;
      return res;
    }''',
     r'''    if (r != SolverResult::UNSAT) {
      res.answer = r;
      return res;
    }
    onBound(i, r, ms());'''),

    # ================================================================
    # include/seahorn/SolverBmc.hh: IncAnswer
    # ================================================================

    # -- The default answer is unsat instead of unknown: solveIncremental
    # -- called on a graph without E->H or H->H (its early return) answers
    # -- unsat at bound 0, which breaks safe failure. BmcPass checks both
    # -- edges before calling it, so this shows only in a direct call of
    # -- solveIncremental (a unit test).
    ("inc: IncAnswer defaults to unsat",
     "include/seahorn/SolverBmc.hh",
     r'''    /// (the loop head cannot be visited bound + 1 times)
    SolverResult answer = SolverResult::UNKNOWN;''',
     r'''    /// (the loop head cannot be visited bound + 1 times)
    SolverResult answer = SolverResult::UNSAT;'''),

    # ================================================================
    # lib/seahorn/BmcPass.cc: refusals (each should answer unknown)
    # ================================================================

    # -- Path BMC is not refused: with the path engine and
    # -- --horn-bmc-inc-bound, the incremental mono engine runs and answers
    # -- sat or unsat instead of warning and answering unknown.
    ("inc: path BMC not refused",
     "lib/seahorn/BmcPass.cc",
     r'''    if (m_engine != BmcEngineKind::mono_bmc)
      return refuse("path BMC is not supported");
''',
     r''''''),

    # -- genericSolverKind() maps the direct z3 engine to the generic one
    # -- with Z3: with the default --horn-bmc-solver=z3, incremental BMC
    # -- runs (sat/unsat) instead of refusing (unknown). Plain BMC only
    # -- calls it when the solver is smt-*, so it is unchanged.
    ("inc: direct z3 engine accepted as smt-z3",
     "lib/seahorn/BmcPass.cc",
     r'''    default:
      return false;
    }''',
     r'''    default:
      kind = SolverKind::Z3;
      return true;
    }'''),

    # -- The vacuity refusal tests --horn-bv2 the wrong way round: with
    # -- --horn-bv2 --horn-bv2-vacuity-check=ante|all incremental BMC runs
    # -- (the vacuity solver sees every bound's exit) instead of answering
    # -- unknown; without --horn-bv2, where the option does nothing, it is
    # -- refused.
    ("inc: vacuity refusal only without --horn-bv2",
     "lib/seahorn/BmcPass.cc",
     r'''    if (HornBv2 && Bv2OpSem::vacuityChecksOn())''',
     r'''    if (!HornBv2 && Bv2OpSem::vacuityChecksOn())'''),

    # -- Two loop heads are accepted: the chain runs on the first head as
    # -- if it were the only one (edges to or through the second are
    # -- missed or missing), so the answer can be wrong or unknown, without
    # -- the refusal's warning. Three or more heads are still refused.
    ("inc: two loop heads accepted",
     "lib/seahorn/BmcPass.cc",
     r'''    if (heads.size() > 1)''',
     r'''    if (heads.size() > 2)'''),

    # -- Every refusal (path BMC, direct z3, vacuity checks, several loops,
    # -- no path back to the head) answers unsat, claiming the program safe,
    # -- while the warning says the answer is unknown. INC-END says unsat.
    ("inc: refusals answer unsat",
     "lib/seahorn/BmcPass.cc",
     r'''      finish(SolverResult::UNKNOWN, 0, false);''',
     r'''      finish(SolverResult::UNSAT, 0, false);'''),

    # ================================================================
    # BmcPass.cc: warnings
    # ================================================================

    # -- --log=bmc_core with --horn-bmc-inc-bound no longer warns that no
    # -- unsat core is printed (the other extras still warn).
    ("inc: no warning for --log=bmc_core",
     "lib/seahorn/BmcPass.cc",
     r'''    LOG("bmc_core", extras = true);
''',
     r''''''),

    # -- Plain BMC (option off) warns about a loop only when there are two
    # -- or more heads: a function with one loop gets no warning that the
    # -- loop's paths are not checked. Answers unchanged.
    ("inc: plain BMC warns about a loop only with two heads",
     "lib/seahorn/BmcPass.cc",
     r'''    if (!heads.empty())
      WARN << F.getName() << " still has a loop (head "''',
     r'''    if (heads.size() > 1)
      WARN << F.getName() << " still has a loop (head "'''),

    # ================================================================
    # BmcPass.cc: bound 0 and the no-loop case
    # ================================================================

    # -- Bound 0 is not checked in a function with a loop ("the chain
    # -- covers it"): a failure on the path E->X that never reaches H (a
    # -- loop that can run zero times, after loop rotation) is missed: the
    # -- answer is unsat where it is sat, and INC 0 says unsat. Loop-free
    # -- functions are unchanged.
    ("inc: bound 0 not checked in a loop function",
     "lib/seahorn/BmcPass.cc",
     r'''    SolverResult r0 = zero.bmc ? zero.bmc->solve() : SolverResult::UNSAT;''',
     r'''    SolverResult r0 =
        zero.bmc && !head ? zero.bmc->solve() : SolverResult::UNSAT;'''),

    # -- A function with no loop (or a head E cannot reach) gets INC-END
    # -- "unsat 0 bounded" instead of "complete". Only the check file shows
    # -- it; the answer and stderr are unchanged.
    ("inc: no-loop unsat reported as bounded",
     "lib/seahorn/BmcPass.cc",
     r'''      return finish(SolverResult::UNSAT, 0, true);''',
     r'''      return finish(SolverResult::UNSAT, 0, false);'''),

    # ================================================================
    # BmcPass.cc: the fresh engine's confirmation of a sat
    # ================================================================

    # -- The sat is confirmed on bound i+1 instead of i. A failure that
    # -- needs exactly i visits is not confirmed: ERR, answer unknown. When
    # -- bound i+1 also fails, sat is answered with the trace of bound i+1
    # -- (one more visit than stderr says).
    ("inc: sat confirmed at the next bound",
     "lib/seahorn/BmcPass.cc",
     r'''      IncEngine e = fresh(res.bound);''',
     r'''      IncEngine e = fresh(res.bound + 1);'''),

    # -- The confirmation only rejects unknown: when the fresh engine says
    # -- unsat, the chain's sat is still answered. With a correct chain the
    # -- fresh engine always agrees, so this shows only when the chain is
    # -- made to answer a wrong sat (an injected fault); otherwise it
    # -- survives. (A sat with a missing edge would also print no trace.)
    ("inc: confirmation accepts an unsat answer",
     "lib/seahorn/BmcPass.cc",
     r'''      if (again == SolverResult::SAT)
        return answerSat(e, res.bound);''',
     r'''      if (again != SolverResult::UNKNOWN)
        return answerSat(e, res.bound);'''),

    # -- The counterexample is taken from the chain's engine instead of the
    # -- fresh one: the chain's engine never ran solve() (its result is
    # -- unknown, and it has no edges or states), so with --log=cex the
    # -- trace and harness are empty or wrong, or getTrace's assertion
    # -- aborts in a build with assertions. Without --log=cex the output is
    # -- unchanged.
    ("inc: counterexample from the chain engine",
     "lib/seahorn/BmcPass.cc",
     r'''        return answerSat(e, res.bound);''',
     r'''        return answerSat(chain, res.bound);'''),

    # ================================================================
    # BmcPass.cc: the check file and stderr messages
    # ================================================================

    # -- The restarted check in --horn-bmc-inc-check is of bound i-1, not
    # -- i: the RESTARTED column is the previous bound's answer, so a bound
    # -- where the answer changes (the sat bound) gets an INC-DIFF line, and
    # -- the timing compares different bounds. Answers unchanged.
    ("inc: restarted check of the previous bound",
     "lib/seahorn/BmcPass.cc",
     r'''        IncEngine e = fresh(i);''',
     r'''        IncEngine e = fresh(i - 1);'''),

    # -- Complete and bounded unsat swapped: a run that stops at K says
    # -- "unsat for every bound" and INC-END complete; one where H cannot be
    # -- visited again says "unsat within i visits" and INC-END bounded.
    ("inc: complete and bounded unsat swapped",
     "lib/seahorn/BmcPass.cc",
     r'''    if (res.complete) {''',
     r'''    if (!res.complete) {'''),

    # ================================================================
    # BmcPass.cc: option defaults
    # ================================================================

    # -- Incremental BMC is on by default (bound 1): every BMC run without
    # -- the option goes through runIncrementalBmc. With the default direct
    # -- z3 engine it is refused, so every plain BMC run answers unknown;
    # -- with smt-* a loop-free function gets "incremental BMC" lines and no
    # -- bmc_core/bmc_itp/bit-blasted output.
    ("inc: incremental BMC on by default",
     "lib/seahorn/BmcPass.cc",
     r'''    llvm::cl::value_desc("K"), llvm::cl::init(0));''',
     r'''    llvm::cl::value_desc("K"), llvm::cl::init(1));'''),

    # ================================================================
    # BmcPass.cc: helpers factored out of existing code (plain BMC too)
    # ================================================================

    # -- applyTimeout: max instead of min, so every limit becomes UINT_MAX
    # -- ms (about 49 days): --horn-bmc-solver-timeout no longer stops a
    # -- check, in plain smt-* BMC as well as incremental. A test whose
    # -- check should run out (unknown) now waits for the answer.
    ("inc: applyTimeout limit never applies",
     "lib/seahorn/BmcPass.cc",
     r'''            std::min<uint64_t>(ms, std::numeric_limits<unsigned>::max()))) &&''',
     r'''            std::max<uint64_t>(ms, std::numeric_limits<unsigned>::max()))) &&'''),

    # -- genericSolverKind: smt-bw silently runs Z3, in plain and
    # -- incremental BMC. Answers mostly unchanged, but every
    # -- Bitwuzla-only feature breaks: bit-blasted files refused,
    # -- --horn-bw-check-encoding finds no Bitwuzla formulas, Bitwuzla's
    # -- options and log lines are gone.
    ("inc: smt-bw runs Z3",
     "lib/seahorn/BmcPass.cc",
     r'''    case BmcSolverKind::SMT_BITWUZLA:
      kind = SolverKind::BITWUZLA;''',
     r'''    case BmcSolverKind::SMT_BITWUZLA:
      kind = SolverKind::Z3;'''),

    # -- mkMonoSem: the legacy opsem (the default, without --horn-bv2) is
    # -- built with track level PTR instead of MEM, so memory contents are
    # -- not tracked and loads are free values: plain and incremental BMC
    # -- can answer sat on safe programs whose assertions read memory.
    # -- --horn-bv2 and path BMC are unchanged.
    ("inc: mkMonoSem legacy opsem does not track memory",
     "lib/seahorn/BmcPass.cc",
     r'''                                      m_failure_analysis, MEM);''',
     r'''                                      m_failure_analysis, PTR);'''),

    # -- printCex: a harness ending in .ll is refused ("only generates
    # -- harnesses in bitcode format") and not written; .bc still works.
    # -- Plain BMC (--log=cex --cex=FILE.ll) is affected too.
    ("inc: printCex refuses .ll harnesses",
     "lib/seahorn/BmcPass.cc",
     r'''    if (CexFileRef != "") {
      if (CexFileRef.ends_with(".ll") || CexFileRef.ends_with(".bc")) {''',
     r'''    if (CexFileRef != "") {
      if (CexFileRef.ends_with(".bc")) {'''),

    # ================================================================
    # lib/seahorn/BvOpSem2.cc: vacuityChecksOn
    # ================================================================

    # -- Only --horn-bv2-vacuity-check=all counts as on: with
    # -- --horn-bv2 --horn-bv2-vacuity-check=ante incremental BMC is not
    # -- refused (its vacuity solver sees every bound's exit).
    ("inc: vacuityChecksOn misses ante",
     "lib/seahorn/BvOpSem2.cc",
     r'''  return VacuityCheckOpt != seahorn::details::VacCheckOptions::NONE;''',
     r'''  return VacuityCheckOpt == seahorn::details::VacCheckOptions::ALL;'''),

    # ================================================================
    # py/sea/commands.py and py/seapy (take effect after install)
    # ================================================================

    # -- sea bpf-inc cuts the loop's back edge (copied from bpf): the loop
    # -- no longer reaches BMC, so incremental BMC sees no head and answers
    # -- from bound 0 alone ("no loop"): failures that need the loop to
    # -- repeat are missed (unsat where the answer is sat).
    ("inc: sea bpf-inc cuts the loop",
     "py/sea/commands.py",
     r'''                     BndFeCmds + [Seahorn(solve=True)])''',
     r'''                     BndFeCmds + [CutLoops(), Seahorn(solve=True)])'''),

    # -- bpf-inc is not registered with the sea driver: `sea bpf-inc` is an
    # -- unknown command.
    ("inc: sea bpf-inc not registered",
     "py/seapy",
     r'''            sea.commands.BpfInc,
''',
     r''''''),
]

MUTANTS_BMC = [(n, f) + RETARGETED_33.get(n, (o, w)) for n, f, o, w in MUTANTS_BMC]

# -- plan 3.4 moved enableCores()'s rebuild (and its log) into rebuild(),
# -- shared with enable_interpolants(); cleared m_interpolants in reset();
# -- accepted DBG_CHECK_INTERPOLANT (no longer in refusedReason()); and
# -- added code to SolverBmc.cc and BmcPass.cc that repeats lines of the
# -- cores code (the second check's limit went into secondLimit() and
# -- recheck(), shared by both). These earlier mutants keep their bug:
RETARGETED_34 = {
    'interface: enableCores sets option too late':
        ('  m_cores = true;\n  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);\n'
         '  rebuild("unsat assumptions");',
         '  m_cores = true;\n  rebuild("unsat assumptions");\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, true);'),
    'interface2: reset keeps cores flag':
        ('  m_cores = false;\n  m_assertion_cores = false;\n  m_interpolants = false;\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);',
         '  m_assertion_cores = false;\n  m_interpolants = false;\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);'),
    'interface2: reset leaves option on':
        ('  m_cores = false;\n  m_assertion_cores = false;\n  m_interpolants = false;\n'
         '  m_options.set(Option::PRODUCE_UNSAT_ASSUMPTIONS, false);',
         '  m_cores = false;\n  m_assertion_cores = false;\n  m_interpolants = false;'),
    # -- (the same kind of bug, a wrong case label in the refused list: the
    # -- label it used is gone, so now an option that prints to standard
    # -- output is let through and check-interpolant is refused)
    'options: wrong label check-unsat-core for check-interpolant':
        ('  case Option::INTERPOLANTS_PRINT_STATS:\n',
         '  case Option::DBG_CHECK_INTERPOLANT:\n'),
    'cores: engine core after unknown':
        ('  if (m_result != solver::SolverResult::UNSAT)\n'
         '    return "the last answer was not unsat";\n'
         '  if (!m_new_smt_solver->enable_assertion_cores())',
         '  if (m_result == solver::SolverResult::SAT)\n'
         '    return "the last answer was not unsat";\n'
         '  if (!m_new_smt_solver->enable_assertion_cores())'),
    'cores: check file truncated':
        ('    llvm::raw_fd_ostream log(BmcCheckCore, ec,\n'
         '                             llvm::sys::fs::OF_Append | llvm::sys::fs::OF_Text);',
         '    llvm::raw_fd_ostream log(BmcCheckCore, ec,\n'
         '                             llvm::sys::fs::OF_Text);'),
    'cores: engine enables after check':
        ('  if (!m_new_smt_solver->enable_assertion_cores())\n'
         '    return "this solver gives no cores of assertions";\n'
         '  unsigned limit = secondLimit(timeout_ms);\n'
         '  solver::SolverResult r = recheck(limit);',
         '  unsigned limit = secondLimit(timeout_ms);\n'
         '  solver::SolverResult r = recheck(limit);\n'
         '  if (!m_new_smt_solver->enable_assertion_cores())\n'
         '    return "this solver gives no cores of assertions";'),
    # -- (now in freshSolver(), so the interpolants' confirmations get it too)
    'cores: fresh solver for wrong kind':
        ('  if (k == solver::SolverKind::BITWUZLA)\n'
         '    return std::make_unique<solver::bitwuzla_solver_impl>();',
         '  if (k != solver::SolverKind::BITWUZLA)\n'
         '    return std::make_unique<solver::bitwuzla_solver_impl>();'),
}
# -- ...and this one has no place left: the log is in rebuild(), which both
# -- callers reach after setting their option, so logging before the change
# -- is now only 'interface: enableCores sets option too late'
DROPPED_34 = {'options: enableCores log before the change'}
assert set(RETARGETED_34) | DROPPED_34 <= {m[0] for m in MUTANTS + MUTANTS_OPT + MUTANTS_CORES}
MUTANTS, MUTANTS_OPT, MUTANTS_CORES = (
    [(n, f) + RETARGETED_34.get(n, (o, w)) for n, f, o, w in ms if n not in DROPPED_34]
    for ms in (MUTANTS, MUTANTS_OPT, MUTANTS_CORES))


# -- plan 3.4 (2026-12-17, after its mutation run) moved the print guard
# -- (printsWithin, the placeholder) from BmcPass.cc into
# -- SolverBmcEngine::printBounded() in SolverBmc.cc, shared by cores and
# -- interpolants, so that a unit test reaches it; printCore() now prints the
# -- newline after every constraint. These earlier mutants keep their bug in
# -- the new place (file, old, new):
MOVED_34 = {
    'cores: constraints on one line':
        ('lib/seahorn/BmcPass.cc',
         '      SolverBmcEngine::printBounded(errs(), c, MaxCorePrintNodes, size);\n'
         '      errs() << "\\n";',
         '      SolverBmcEngine::printBounded(errs(), c, MaxCorePrintNodes, size);\n'
         '      errs() << " ";'),
    'cores: DAG size decides printing':
        ('lib/seahorn/SolverBmc.cc',
         '  if (printsWithin(e, cap, size))\n    os << *e;',
         '  if (dagSize(e) <= cap)\n    os << *e;'),
    'cores: placeholder condition inverted':
        ('lib/seahorn/SolverBmc.cc',
         '  if (printsWithin(e, cap, size))\n    os << *e;\n  else',
         '  if (!printsWithin(e, cap, size))\n    os << *e;\n  else'),
    'cores: node sized before its arguments':
        ('lib/seahorn/SolverBmc.cc',
         '      todo.push_back({n, true});\n'
         '      for (auto it = n->args_begin(), end = n->args_end(); it != end; ++it)\n'
         '        if (!size.count(*it))\n'
         '          todo.push_back({*it, false});',
         '      for (auto it = n->args_begin(), end = n->args_end(); it != end; ++it)\n'
         '        if (!size.count(*it))\n'
         '          todo.push_back({*it, false});\n'
         '      todo.push_back({n, true});'),
}
# -- ...and this one has no place left: the placeholder no longer ends its
# -- own line (printCore() ends every line), so leaving out the newline is
# -- 'cores: constraints on one line'
DROPPED_34B = {'cores: placeholder line not ended'}
assert set(MOVED_34) | DROPPED_34B <= {m[0] for m in MUTANTS_CORES}
MUTANTS_CORES = [(n,) + MOVED_34.get(n, (f, o, w)) for n, f, o, w in MUTANTS_CORES
                 if n not in DROPPED_34B]


# -- plan 3.8 moved the per-check limit into applyTimeout() (shared by plain
# -- and incremental BMC) and the counterexample into printCex(). These
# -- earlier mutants keep their bug on the new code; 'limit only for
# -- Bitwuzla' goes on the plain engine's call, where it was before:
RETARGETED_38 = {
    'timeout-bmc: no seconds to ms conversion':
        ('    uint64_t ms = static_cast<uint64_t>(BmcSolverTimeout) * 1000;\n',
         '    uint64_t ms = static_cast<uint64_t>(BmcSolverTimeout);\n'),
    'timeout-bmc: limit of 1 s ignored':
        ('    if (BmcSolverTimeout == 0)\n      return;\n',
         '    if (BmcSolverTimeout <= 1)\n      return;\n'),
    'timeout-bmc: cannot-limit warning inverted':
        ('    if (!bmc.setTimeout(static_cast<unsigned>(\n',
         '    if (bmc.setTimeout(static_cast<unsigned>(\n'),
    'timeout-bmc: limit only for Bitwuzla':
        ('        applyTimeout(bmc);\n\n        bmc.addCutPoint(src);\n',
         '        if (solver_kind == SolverKind::BITWUZLA)\n          applyTimeout(bmc);\n\n'
         '        bmc.addCutPoint(src);\n'),
    'cnf-fix: second check before the counterexample':
        ('    LOG("cex", if (res == SolverResult::SAT) printCex(bmc, F));\n\n'
         '    // -- and one that writes the bit-blasted formula (plan 3.5), after the\n'
         '    // -- counterexample: it can take longer than the main check (it rewrites\n'
         '    // -- the files every round)\n'
         '    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||\n'
         '        !BwCheckBitblast.empty())\n'
         '      writeBitblasted(bmc, res);\n',
         '    // -- and one that writes the bit-blasted formula (plan 3.5)\n'
         '    if (!BwWriteCnf.empty() || !BwWriteAiger.empty() ||\n'
         '        !BwCheckBitblast.empty())\n'
         '      writeBitblasted(bmc, res);\n'
         '    LOG("cex", if (res == SolverResult::SAT) printCex(bmc, F));\n'),
}
assert set(RETARGETED_38) <= {m[0] for m in MUTANTS + MUTANTS_BMC + MUTANTS_CNF}
MUTANTS = [(n, f) + RETARGETED_38.get(n, (o, w)) for n, f, o, w in MUTANTS]
MUTANTS_BMC = [(n, f) + RETARGETED_38.get(n, (o, w)) for n, f, o, w in MUTANTS_BMC]
MUTANTS_CNF = [(n, f) + RETARGETED_38.get(n, (o, w)) for n, f, o, w in MUTANTS_CNF]


def write(rel, text):
    with open(os.path.join(SEA, rel), 'w') as f:
        f.write(text)


def run(cmd, timeout, **kw):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           **kw)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return 'TIMEOUT', ''


def build(target):
    for attempt in range(5):
        rc, out = run(['nice', '-n', '10', 'ninja', '-j', MUTATE_JOBS, '-C', BUILD, target],
                      1800)
        if rc == 0 or 'Operation timed out' not in out:
            break
    return rc, out


def lit_verdict():
    """opsem with smt-bw and the formula check: KILLED if some formula
    differs from Z3's encoding"""
    env = dict(os.environ)
    env['PATH'] = ':'.join([os.path.join(BUILD, 'run', 'bin'),
                            '/opt/homebrew/opt/llvm@18/bin', env['PATH']])
    suite = os.path.join(BUILD, 'run', 'share', 'seahorn', 'test', 'opsem')
    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, 'encoding.log')
        opts = f'--horn-bmc-solver=smt-bw --horn-bw-check-encoding={log}'
        run([LIT, '-q', '-D', 'opsem_opts=' + opts, suite], 3600, env=env,
            cwd=d)
        verdicts = {}
        if os.path.exists(log):
            for line in open(log):
                v = line.split('\t', 1)[0]
                verdicts[v] = verdicts.get(v, 0) + 1
    detail = ' '.join(f'{k}={v}' for k, v in sorted(verdicts.items()))
    return ('KILLED' if verdicts.get('DIFFERENT') else 'SURVIVED'), detail


def random_verdict():
    """random programs with smt-bw against their native runs: KILLED if some
    answer is wrong, some harness does not reach the error, seahorn gives no
    answer, or smt-bw answers unknown too often (random_programs.py)"""
    env = dict(os.environ, SOLVERS='smt-bw', NO_CHECK='1',
               BUILD=os.path.basename(BUILD))
    with tempfile.TemporaryDirectory() as d:
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'random_programs.py'),
                       os.environ.get('RANDOM_N', '150'), 'mutant', d], 3600, env=env)
    if rc == 'TIMEOUT':
        return 'KILLED', 'timeout'
    wrong = len(re.findall(r'smt-bw: answered (?:sat|unsat), truth', out))
    harness = len(re.findall(r'smt-bw: harness: ', out))
    # -- seahorn crashed or printed no answer: caught, as a crash is in the
    # -- units mode (review of 2026-11-19)
    noanswer = len(re.findall(r'smt-bw: no answer', out))
    # -- unknown on more than UNKNOWN_MAX_PCT of the runs: safe, but caught
    # -- (a mutant that made every answer unknown survived before, 2026-11-19)
    giveup = 1 if re.search(r'ALL smt-bw: unknown on \d+ of \d+ runs', out) else 0
    # -- an answer, then a crash; too many harnesses put down to the known
    # -- lambda-mode case (random_programs.py bounds each excuse)
    crashed = len(re.findall(r'smt-bw: answered \w+, then exited', out))
    excused = 1 if re.search(r'ALL smt-bw harnesses excused', out) else 0
    ok = re.search(r'^smt-bw OK: (\d+)$', out, re.M)
    unknown = re.search(r'^smt-bw UNKNOWN: (\d+)$', out, re.M)
    detail = (f'wrong={wrong} harness-failures={harness} no-answer={noanswer} '
              f'ok={ok.group(1) if ok else 0} unknown={unknown.group(1) if unknown else 0}'
              f'{" too-many-unknown" if giveup else ""}'
              f'{f" crashed-after-answer={crashed}" if crashed else ""}'
              f'{" too-many-excused" if excused else ""}')
    if 'RANDOM PROGRAMS' not in out:
        return 'NO-RUN', detail + ' ' + out[-300:].replace('\n', ' ')
    return ('KILLED' if wrong or harness or noanswer or giveup or crashed or excused
            else 'SURVIVED'), detail


def vacuity_verdict():
    """opsem2's assertion tests and the hand inputs with each vacuity
    solver, quick (run_vacuity.sh, check_vacuity.py): KILLED if the check
    fails"""
    env = dict(os.environ, QUICK='1')
    with tempfile.TemporaryDirectory() as d:
        env['OUT'] = d
        rc, out = run(['bash', os.path.join(URA, 'scratch', 'run_vacuity.sh'),
                       'lit', 'default', 'hand'], 1800, env=env)
        if rc == 'TIMEOUT':
            return 'KILLED', 'timeout'
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_vacuity.py'),
                       d, VAC_BASELINE], 300, env=env)
    if 'VACUITY PASS' in out:
        return 'SURVIVED', ''
    if 'VACUITY FAIL' in out:
        bad = [l.split('problem: ', 1)[1] for l in out.splitlines() if 'problem: ' in l]
        return 'KILLED', '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


def options_verdict():
    """the option test cases of units_bitwuzla, then the quick SeaHorn-level
    check (run_options.sh hand refuse clam, check_options.py): KILLED if
    either fails"""
    rc, out = run([units, '-tc=bitwuzla.engine*,bitwuzla.--horn-bw-opt,'
                   'bitwuzla.--log=bw.opts,bitwuzla.a check that throws,'
                   'bitwuzla.local search with no limit,*under engine options'],
                  1800)
    if rc == 'TIMEOUT':
        return 'KILLED', 'units: timeout'
    if rc != 0:
        return 'KILLED', 'units: ' + ('; '.join(failed_tests(out)) or f'exit {rc}')
    env = dict(os.environ, QUICK='1')
    with tempfile.TemporaryDirectory() as d:
        env['OUT'] = d
        rc, out = run(['bash', os.path.join(URA, 'scratch', 'run_options.sh'),
                       'hand', 'refuse', 'clam'], 1800, env=env)
        if rc == 'TIMEOUT':
            return 'KILLED', 'options: timeout'
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_options.py'),
                       d], 600, env=env)
    if 'OPTIONS PASS' in out:
        return 'SURVIVED', ''
    if 'OPTIONS FAIL' in out:
        bad = [l.split('PROBLEM ', 1)[1] for l in out.splitlines() if l.startswith('PROBLEM ')]
        return 'KILLED', 'options: ' + '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


def localsearch_verdict():
    """the local-search test cases of units_bitwuzla, then the quick
    SeaHorn-level check (run_localsearch.sh hand, check_localsearch.py):
    KILLED if either fails"""
    rc, out = run([units, '-tc=bitwuzla.local search*,bitwuzla.--log=bw.opts,'
                   'bitwuzla.engine options reach every instance,'
                   '*under engine options'], 1800)
    if rc == 'TIMEOUT':
        return 'KILLED', 'units: timeout'
    if rc != 0:
        return 'KILLED', 'units: ' + ('; '.join(failed_tests(out)) or f'exit {rc}')
    env = dict(os.environ, QUICK='1')
    with tempfile.TemporaryDirectory() as d:
        env['OUT'] = d
        rc, out = run(['bash', os.path.join(URA, 'scratch', 'run_localsearch.sh'), 'hand'],
                      1800, env=env)
        if rc == 'TIMEOUT':
            return 'KILLED', 'localsearch: timeout'
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_localsearch.py'),
                       d], 600, env=env)
    if 'LOCALSEARCH PASS' in out:
        return 'SURVIVED', ''
    if 'LOCALSEARCH FAIL' in out:
        bad = [l.split('PROBLEM ', 1)[1] for l in out.splitlines() if l.startswith('PROBLEM ')]
        return 'KILLED', 'localsearch: ' + '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


def cores_verdict():
    """the cores, script-fuzzer and engine-option test cases of
    units_bitwuzla, then the quick SeaHorn-level check (run_cores.sh hand,
    check_cores.py): KILLED if either fails"""
    rc, out = run([units, '-tc=bitwuzla.cores of assertions,bitwuzla.random scopes*,'
                   '*under engine options'], 1800)
    if rc == 'TIMEOUT':
        return 'KILLED', 'units: timeout'
    if rc != 0:
        return 'KILLED', 'units: ' + ('; '.join(failed_tests(out)) or f'exit {rc}')
    env = dict(os.environ, QUICK='1')
    with tempfile.TemporaryDirectory() as d:
        env['OUT'] = d
        rc, out = run(['bash', os.path.join(URA, 'scratch', 'run_cores.sh'), 'hand'],
                      1800, env=env)
        if rc == 'TIMEOUT':
            return 'KILLED', 'cores: timeout'
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_cores.py'),
                       d], 600, env=env)
    if 'CORES PASS' in out:
        return 'SURVIVED', ''
    if 'CORES FAIL' in out:
        bad = [l.split('PROBLEM ', 1)[1] for l in out.splitlines() if l.startswith('PROBLEM ')]
        return 'KILLED', 'cores: ' + '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


def itp_verdict():
    """the interpolant, decoder, cores and engine-option test cases of
    units_bitwuzla, then the quick SeaHorn-level check (run_itp.sh hand,
    check_itp.py): KILLED if either fails"""
    rc, out = run([units, '-tc=bitwuzla.interpolants,bitwuzla.decoded terms*,'
                   'bitwuzla.random interpolants*,bitwuzla.decoder on*,'
                   "bitwuzla.engine's checks*,bitwuzla.cores of assertions,"
                   '*under engine options,bitwuzla.engine option settings are checked'],
                  1800)
    if rc == 'TIMEOUT':
        return 'KILLED', 'units: timeout'
    if rc != 0:
        return 'KILLED', 'units: ' + ('; '.join(failed_tests(out)) or f'exit {rc}')
    env = dict(os.environ, QUICK='1', BUILD=os.path.basename(BUILD))
    with tempfile.TemporaryDirectory() as d:
        env['OUT'] = d
        rc, out = run(['bash', os.path.join(URA, 'scratch', 'run_itp.sh'), 'hand'],
                      1800, env=env)
        if rc == 'TIMEOUT':
            return 'KILLED', 'itp: timeout'
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_itp.py'),
                       d], 600, env=env)
    if 'ITP PASS' in out:
        return 'SURVIVED', ''
    if 'ITP FAIL' in out:
        bad = [l.split('PROBLEM ', 1)[1] for l in out.splitlines() if l.startswith('PROBLEM ')]
        return 'KILLED', 'itp: ' + '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


def cnf_verdict():
    """the bit-blasted-file test cases of units_bitwuzla, with the installed
    Bitwuzla and with the one built with AIGER (units_bitwuzla-aiger, made
    by aiger_run.sh), then the quick SeaHorn-level check (run_cnf.sh hand,
    check_cnf.py): KILLED if any fails"""
    env = dict(os.environ, QUICK='1', BUILD=os.path.basename(BUILD))
    rc, out = run(['bash', os.path.join(URA, 'scratch', 'aiger_run.sh'),
                   os.path.basename(BUILD)], 600, env=env)
    if rc != 0:
        return 'NO-RUN', 'aiger_run: ' + out[-300:].replace('\n', ' ')
    tcs = ('-tc=bitwuzla.AIGER read back as clauses,bitwuzla.bit-blasted files,'
           'bitwuzla.random bit-blasted files agree with z3')
    for exe in (units, units + '-aiger'):
        rc, out = run([exe, tcs], 1800)
        tag = os.path.basename(exe)
        if rc == 'TIMEOUT':
            return 'KILLED', f'{tag}: timeout'
        if rc != 0:
            return 'KILLED', f'{tag}: ' + ('; '.join(failed_tests(out)) or f'exit {rc}')
    with tempfile.TemporaryDirectory() as d:
        env['OUT'] = d
        rc, out = run(['bash', os.path.join(URA, 'scratch', 'run_cnf.sh'), 'hand'],
                      1800, env=env)
        if rc == 'TIMEOUT':
            return 'KILLED', 'cnf: timeout'
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_cnf.py'),
                       d], 600, env=env)
    if 'CNF PASS' in out:
        return 'SURVIVED', ''
    if 'CNF FAIL' in out:
        bad = [l.split('PROBLEM ', 1)[1] for l in out.splitlines() if l.startswith('PROBLEM ')]
        return 'KILLED', 'cnf: ' + '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


def inc_verdict():
    """plan 3.8: run_inc.sh and check_inc.py (the hand runs, with their
    negative controls), random_loops.py on 20 programs (seed 38; unknown up
    to 20%), then the examples (run_mwe.sh, check_traces.py, which run
    incbmc.c with sea bpf-inc and every other example with sea bpf):
    KILLED if any fails"""
    tag = os.path.basename(BUILD)
    env = dict(os.environ, BUILD=tag)
    sc = os.path.join(URA, 'scratch')

    def problems(out, prefix):
        return '; '.join(l.split('PROBLEM ', 1)[1] for l in out.splitlines()
                         if l.startswith('PROBLEM '))[:300] or prefix
    with tempfile.TemporaryDirectory() as d:
        rc, out = run(['bash', os.path.join(sc, 'run_inc.sh'), tag], 1800,
                      env=dict(env, OUT=d))
        if rc == 'TIMEOUT':
            return 'KILLED', 'inc: timeout'
        rc, out = run(['python3', '-I', os.path.join(sc, 'check_inc.py'), d], 900, env=env)
    if 'INC FAIL' in out:
        return 'KILLED', 'inc: ' + problems(out, 'controls')
    if 'INC PASS' not in out:
        return 'NO-RUN', 'inc: ' + out[-300:].replace('\n', ' ')
    with tempfile.TemporaryDirectory() as d:
        rc, out = run(['python3', '-I', os.path.join(sc, 'random_loops.py'), '20', '38', d],
                      3600, env=dict(env, JOBS='3', NO_BPF='1', UNKNOWN_MAX_PCT='20'))
    if rc == 'TIMEOUT':
        return 'KILLED', 'loops: timeout'
    if 'RANDOM LOOPS FAIL' in out:
        return 'KILLED', 'loops: ' + problems(out, 'fail')
    if 'RANDOM LOOPS PASS' not in out:
        return 'NO-RUN', 'loops: ' + out[-300:].replace('\n', ' ')
    rc, out = run(['bash', os.path.join(sc, 'run_mwe.sh'), tag], 1800, env=env)
    if rc != 0:
        bad = [l for l in out.splitlines() if l.rstrip().endswith(('FAIL', 'DIFFERS'))]
        return 'KILLED', 'examples: ' + ('; '.join(bad)[:300] or f'exit {rc}')
    with tempfile.TemporaryDirectory() as d:
        rc, out = run(['python3', '-I', os.path.join(sc, 'check_traces.py'), d], 1800,
                      env=env)
    if rc == 'TIMEOUT':
        return 'KILLED', 'traces: timeout'
    m = re.search(r'TRACES: .*', out)
    if not m:
        return 'NO-RUN', 'traces: ' + out[-300:].replace('\n', ' ')
    if rc != 0:
        return 'KILLED', 'traces: ' + m.group(0)[:300]
    return 'SURVIVED', ''


def quant_verdict():
    """the whole of units_bitwuzla, then check_traces.py on the examples
    (every counterexample replayed natively, none a known limitation):
    KILLED if either fails"""
    rc, out = run([units], 900)
    if rc == 'TIMEOUT':
        return 'KILLED', 'units_bitwuzla: timeout'
    if rc != 0:
        return 'KILLED', 'units_bitwuzla: ' + ('; '.join(failed_tests(out)) or f'exit {rc}')
    env = dict(os.environ, BUILD=os.path.basename(BUILD))
    with tempfile.TemporaryDirectory() as d:
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_traces.py'), d],
                      900, env=env)
    if rc == 'TIMEOUT':
        return 'KILLED', 'traces: timeout'
    m = re.search(r'TRACES: (\d+)/(\d+) counterexamples OK, (\d+) pending, (\d+) known', out)
    if not m:
        return 'NO-RUN', out[-300:].replace('\n', ' ')
    ok, n, pending, known = map(int, m.groups())
    if ok == n and pending == 0 and known == 0 and rc == 0:
        return 'SURVIVED', ''
    bad = [l.strip() for l in out.splitlines() if 'FAIL' in l or 'KNOWN' in l][:4]
    return 'KILLED', 'traces: ' + m.group(0) + ('; ' + '; '.join(bad) if bad else '')


def timeout_verdict():
    """--horn-bmc-solver-timeout end to end, quick (check_timeout.py): KILLED
    if a hard program does not answer unknown at the limit, or the direct
    engine does not warn"""
    env = dict(os.environ, QUICK='1')
    with tempfile.TemporaryDirectory() as d:
        rc, out = run(['python3', '-I', os.path.join(URA, 'scratch', 'check_timeout.py'), d],
                      900, env=env)
    if rc == 'TIMEOUT':
        return 'KILLED', 'timeout'
    if 'TIMEOUT PASS' in out:
        return 'SURVIVED', ''
    if 'TIMEOUT FAIL' in out:
        bad = [l.split(': FAIL: ', 1)[1] for l in out.splitlines() if ': FAIL: ' in l]
        return 'KILLED', '; '.join(bad)[:300]
    return 'NO-RUN', out[-300:].replace('\n', ' ')


# -- plan 4.1: the benchmark tools (MUTATE_MODE=bench). Their bugs are
# -- planted in a copy of the scripts, never in scratch/ (a long benchmark
# -- run may be using them), and nothing is built. MUTANTS_BENCH: (name,
# -- script file, old, new), written by an agent that had not seen the
# -- tests (bench_controls.py, bench_smoke.txt, the verify_all row);
# -- MUTANTS_BENCH is above, before def write( (verify_all counts the lists
# -- defined there)
BENCH_FILES = ['bench_manifest.py', 'bench_run.py', 'bench_check.py', 'bench_controls.py',
               'run_bench.sh', 'bench_smoke.txt']


def run_group(cmd, timeout, **kw):
    """run() with the command's whole process group killed at the timeout"""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         start_new_session=True, **kw)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return 'TIMEOUT', ''


def bench_copy(dst):
    """a URA of its own: the scripts, and seahorn linked"""
    os.makedirs(os.path.join(dst, 'scratch'))
    for f in BENCH_FILES:
        shutil.copy(os.path.join(URA, 'scratch', f), os.path.join(dst, 'scratch', f))
    os.symlink(SEA, os.path.join(dst, 'seahorn'))


def bench_verdict(ura, fname, base_run):
    """the scripts of ura (one of them with a planted bug, in fname) on
    verify_all's bench row: KILLED if the manifest they build is not the
    fixed one (for bench_manifest.py), or the smoke run's check or the
    controls fail. A bug in the runner reruns the smoke tasks; one in the
    checker judges base_run, a run of the original scripts"""
    sc = os.path.join(ura, 'scratch')
    man = os.path.join(BUILDS, 'bench', 'manifest-svcomp26.tsv')
    ids = os.path.join(sc, 'bench_smoke.txt')
    if fname == 'bench_manifest.py':
        out = os.path.join(ura, 'manifest.tsv')
        rc, o = run_group(['python3', '-I', os.path.join(sc, 'bench_manifest.py'),
                           os.path.join(BUILDS, 'bench'), out], 600)
        if rc != 0 or open(out, 'rb').read() != open(man, 'rb').read():
            return 'KILLED', 'manifest: ' + ('differs' if rc == 0 else f'exit {rc}: {o[-200:]}')
        # -- the same manifest: on to the check and the controls, as in
        # -- verify_all's row (bench_controls.py runs this copy's
        # -- bench_manifest.py on a made-up tree)
    run_dir = base_run
    if fname in ('bench_run.py', 'run_bench.sh'):
        run_dir = os.path.join(ura, 'run')
        env = dict(os.environ, OUT=run_dir, IDS=ids, LIMIT='30', JOBS='3', SLOW_JOBS='3',
                   CONFIRM_LIMIT='60')
        rc, o = run_group(['bash', os.path.join(sc, 'run_bench.sh'), 'prepare', 'timed',
                           'formulas', 'models', 'confirm'], 3600, env=env)
        if rc == 'TIMEOUT':
            # -- each seahorn run has a process group of its own
            subprocess.run(['pkill', '-9', '-f', run_dir + '/'])
            return 'KILLED', 'run: timeout'
    rc, o = run_group(['python3', '-I', os.path.join(sc, 'bench_check.py'), man, run_dir,
                       '--ids', ids, '--limit', '30', '--formulas', 'formulas', '--models',
                       'models', '--confirm', 'confirm', '--confirm-limit', '60',
                       '--reference', os.path.join(BUILDS, 'bench', 'reference')],
                      1800)
    if rc != 0 or 'BENCH PASS' not in o:
        bad = [l[len('BENCH PROBLEM '):] for l in o.splitlines() if l.startswith('BENCH PROBLEM ')]
        return 'KILLED', 'check: ' + ('; '.join(bad) or f'exit {rc}: {o[-200:]}')[:300]
    rc, o = run_group(['python3', '-I', os.path.join(sc, 'bench_controls.py'), man, run_dir,
                       '--ids', ids, '--limit', '30'], 1800)
    if rc != 0:
        bad = [l for l in o.splitlines() if 'NOT AS EXPECTED' in l]
        return 'KILLED', 'controls: ' + ('; '.join(bad) or f'exit {rc}: {o[-200:]}')[:300]
    return 'SURVIVED', ''


if MODE == 'bench':
    counts = {}
    with tempfile.TemporaryDirectory(prefix='mutate-bench-') as tmp:
        # -- the original scripts first: their run is the checker's base, and
        # -- must pass, or every KILLED means nothing
        orig = os.path.join(tmp, 'original')
        bench_copy(orig)
        verdict, detail = bench_verdict(orig, 'bench_run.py', None)
        print(f'ORIGINAL  {verdict} {detail}', flush=True)
        if verdict != 'SURVIVED':
            print('ERROR: the check fails without a planted bug; no mutant run', flush=True)
            sys.exit(2)
        base_run = os.path.join(orig, 'run')
        for k, (name, fname, old, new) in enumerate(MUTANTS_BENCH):
            if not re.search(ONLY, name):
                continue
            text = open(os.path.join(URA, 'scratch', fname)).read()
            n = text.count(old)
            if n != 1:
                print(f'BAD-PATTERN ({n} matches) {name}', flush=True)
                counts['BAD-PATTERN'] = counts.get('BAD-PATTERN', 0) + 1
                continue
            ura = os.path.join(tmp, f'm{k}')
            bench_copy(ura)
            with open(os.path.join(ura, 'scratch', fname), 'w') as f:
                f.write(text.replace(old, new))
            verdict, detail = bench_verdict(ura, fname, base_run)
            counts[verdict] = counts.get(verdict, 0) + 1
            print(f'{verdict:9} {name:40} {detail}', flush=True)
            shutil.rmtree(ura, ignore_errors=True)
    print(counts)
    sys.exit(0)

BACKUP = os.path.join(BUILD, 'mutation-backup')
if os.path.exists(BACKUP):
    sys.exit(f'{BACKUP} exists: an earlier run was interrupted. Copy its files '
             f'back over {SEA} if they differ, then remove it.')

originals = {}
for rel in (M, S, E, B, MI, SH, MH, SL, Z3H, SOLH, BP, SBH, BO, BOH, SB, MAH, VC, VCH,
            BBH, BBC, BO2H, CMDS, SEAPY):
    with open(os.path.join(SEA, rel)) as f:
        originals[rel] = f.read()
    os.makedirs(os.path.dirname(os.path.join(BACKUP, rel)), exist_ok=True)
    shutil.copyfile(os.path.join(SEA, rel), os.path.join(BACKUP, rel))


def stop(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGHUP, stop)


def failed_tests(out):
    """the doctest test cases with a failed check: doctest prints a TEST
    CASE header for messages too, so only blocks with an error count"""
    names = set()
    for block in out.split('=' * 79):
        m = re.search(r'^TEST CASE:\s+(.*)$', block, re.M)
        if m and re.search(r'\b(ERROR|FATAL ERROR)\b', block):
            names.add(m.group(1).strip())
    return sorted(names)

units = os.path.join(BUILD, 'units', 'units_bitwuzla')


def crashed_tests():
    """the test cases that crash when run alone: a crash loses doctest's
    buffered output, so the failed checks cannot be read from it"""
    rc, out = run([units, '-ltc'], 300)
    names = [l.strip() for l in out.splitlines()
             if l.startswith('bitwuzla.')] if rc == 0 else []
    crashed = []
    for n in names:
        rc, _ = run([units, '-tc=' + n.replace(',', '\\,')], 900)
        if rc == 'TIMEOUT' or (isinstance(rc, int) and rc < 0):
            crashed.append(f'{n} ({rc})')
    return crashed


counts = {}
try:
    # -- the check must pass without a planted bug, or every KILLED means
    # -- nothing (2026-12-01: a broken quick mode "killed" all 22 vacuity
    # -- mutants)
    if MODE in ('timeout', 'vacuity', 'options', 'localsearch', 'cores', 'itp', 'cnf',
                'quant', 'inc'):
        rc, out = build('install')
        if rc == 0 and MODE in ('options', 'localsearch', 'cores', 'itp', 'cnf', 'quant'):
            rc, out = build('units_bitwuzla')
        if rc != 0:
            verdict, detail = 'NO-BUILD', out[-300:].replace('\n', ' ')
        else:
            verdict, detail = {'timeout': timeout_verdict, 'vacuity': vacuity_verdict,
                               'options': options_verdict,
                               'localsearch': localsearch_verdict,
                               'cores': cores_verdict, 'itp': itp_verdict,
                               'cnf': cnf_verdict, 'quant': quant_verdict,
                               'inc': inc_verdict}[MODE]()
        print(f'ORIGINAL  {verdict} {detail}', flush=True)
        if verdict != 'SURVIVED':
            print('ERROR: the check fails without a planted bug; no mutant run', flush=True)
            sys.exit(2)
    for name, rel, old, new in (MUTANTS_BMC if MODE == 'timeout' else
                                MUTANTS_VAC if MODE == 'vacuity' else
                                MUTANTS_OPT if MODE == 'options' else
                                MUTANTS_LS if MODE == 'localsearch' else
                                MUTANTS_CORES if MODE == 'cores' else
                                MUTANTS_ITP if MODE == 'itp' else
                                MUTANTS_CNF if MODE == 'cnf' else
                                MUTANTS_QUANT if MODE == 'quant' else
                                MUTANTS_INC if MODE == 'inc' else MUTANTS):
        if not re.search(ONLY, name):
            continue
        n = originals[rel].count(old)
        if n != 1:
            print(f'BAD-PATTERN ({n} matches) {name}', flush=True)
            counts['BAD-PATTERN'] = counts.get('BAD-PATTERN', 0) + 1
            continue
        write(rel, originals[rel].replace(old, new))
        rc, out = build('install' if MODE in ('lit', 'random', 'timeout', 'vacuity',
                                              'options', 'localsearch', 'cores', 'itp',
                                              'cnf', 'quant', 'inc')
                        else 'units_bitwuzla')
        if rc == 0 and MODE in ('options', 'localsearch', 'cores', 'itp', 'cnf', 'quant'):
            rc, out = build('units_bitwuzla')
        if rc != 0:
            verdict, detail = 'NO-BUILD', out[-300:].replace('\n', ' ')
        elif MODE == 'lit':
            verdict, detail = lit_verdict()
        elif MODE == 'random':
            verdict, detail = random_verdict()
        elif MODE == 'timeout':
            verdict, detail = timeout_verdict()
        elif MODE == 'vacuity':
            verdict, detail = vacuity_verdict()
        elif MODE == 'options':
            verdict, detail = options_verdict()
        elif MODE == 'localsearch':
            verdict, detail = localsearch_verdict()
        elif MODE == 'cores':
            verdict, detail = cores_verdict()
        elif MODE == 'itp':
            verdict, detail = itp_verdict()
        elif MODE == 'cnf':
            verdict, detail = cnf_verdict()
        elif MODE == 'quant':
            verdict, detail = quant_verdict()
        elif MODE == 'inc':
            verdict, detail = inc_verdict()
        else:
            rc, out = run([units], 900)
            failed = failed_tests(out)
            if rc == 'TIMEOUT':
                verdict, detail = 'KILLED', 'timeout'
            elif rc != 0:
                verdict, detail = 'KILLED', '; '.join(failed) or f'exit {rc}'
                if isinstance(rc, int) and rc < 0:
                    detail += '; crashes in: ' + ('; '.join(crashed_tests())
                                                  or 'none when run alone')
            else:
                verdict, detail = 'SURVIVED', ''
        counts[verdict] = counts.get(verdict, 0) + 1
        print(f'{verdict:9} {name:40} {detail}', flush=True)
        write(rel, originals[rel])
finally:
    for rel, text in originals.items():
        write(rel, text)
    shutil.rmtree(BACKUP)
    if MODE in ('lit', 'random', 'timeout', 'vacuity', 'options', 'localsearch', 'cores',
                'itp', 'cnf', 'quant', 'inc'):
        rc, out = build('install')
        if rc == 0 and MODE in ('options', 'localsearch', 'cores', 'itp', 'cnf', 'quant'):
            rc, out = build('units_bitwuzla')
        print('original seahorn reinstalled' if rc == 0
              else 'ERROR: rebuilding the original seahorn failed', flush=True)
print(counts)
