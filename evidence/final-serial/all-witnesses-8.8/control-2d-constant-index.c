int nondet_int();
int main() {
  int out[1][3];
  for (int o = 0; o < 3; o++) out[0][o] = nondet_int();
  __ESBMC_assert(out[0][0] != 5, "out");
  return 0;
}
