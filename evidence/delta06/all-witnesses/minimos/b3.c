int nondet_int();
int main() {
  int x = nondet_int();
  int a[2];
  a[0] = x; a[1] = x + 1;
  __ESBMC_assume(x >= 0 && x < 4);
  __ESBMC_assert(a[1] != 3, "a[1] != 3");
  return 0;
}
