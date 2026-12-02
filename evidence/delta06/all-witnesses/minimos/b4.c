int nondet_int();
int w[2] = {1, 2};
int main() {
  int x = nondet_int();
  __ESBMC_assume(x >= 0 && x < 4);
  int y = w[0] * x + w[1];
  __ESBMC_assert(y != 5, "y != 5");
  return 0;
}
