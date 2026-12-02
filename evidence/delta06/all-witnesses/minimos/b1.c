float nondet_float();
float t[2];
int main() {
  for (int i = 0; i < 2; i++) { t[i] = nondet_float(); __ESBMC_assume(t[i] >= 0.0f && t[i] <= 1.0f); }
  __ESBMC_assert(t[0] + t[1] < 1.5f, "sum < 1.5");
  return 0;
}
