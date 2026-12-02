int nondet_int();
int g[2];
int main() {
  g[0] = nondet_int(); g[1] = nondet_int();
  __ESBMC_assume(g[0] >= 0 && g[0] < 4 && g[1] >= 0 && g[1] < 4);
  __ESBMC_assert(g[0] + g[1] != 3, "sum != 3");
  return 0;
}
