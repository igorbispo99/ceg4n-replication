float nondet_float();
int main() {
  float in[2];
  for (int i = 0; i < 2; i++) { in[i] = nondet_float(); __ESBMC_assume(in[i] >= 0.0f && in[i] <= 1.0f); }
  float y = in[0] * 0.5f + in[1];
  __ESBMC_assert(y < 1.2f, "y < 1.2");
  return 0;
}
