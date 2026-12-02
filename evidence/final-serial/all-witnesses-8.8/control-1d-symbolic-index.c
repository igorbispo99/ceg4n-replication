int nondet_int();
int main() {
  int a[3];
  for (int i = 0; i < 3; i++) a[i] = nondet_int();
  int k = nondet_int();
  __ESBMC_assume(k >= 0 && k < 3);
  __ESBMC_assert(a[k] != 5, "a[k] != 5");
  return 0;
}
