float nondet_float();
int main() {
  float x = nondet_float();
  __ESBMC_assume(x >= 0.0f && x <= 1.0f);
  __ESBMC_assert(x < 0.75f, "x < 0.75");
  return 0;
}
