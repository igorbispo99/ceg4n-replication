int nondet_int();
int main() {
  int a[3];
  for (int i = 0; i < 3; i++) a[i] = nondet_int();
  __ESBMC_assert(a[0] + a[1] + a[2] != 5, "sum != 5");
  return 0;
}
