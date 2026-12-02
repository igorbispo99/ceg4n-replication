float nondet_float();
int main() {
  float x[2];
  for (int i = 0; i < 2; i++) { x[i] = nondet_float(); __ESBMC_assume(x[i] >= 0.0f && x[i] <= 1.0f); }
  __ESBMC_assert(x[0] + x[1] < 1.5f, "sum");
  return 0;
}
