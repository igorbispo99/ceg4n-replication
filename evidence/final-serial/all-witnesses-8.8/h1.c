#include <stdlib.h>
float nondet_float();
const float lo[1][2] = {{0.0f, 0.0f}};
const float hi[1][2] = {{1.0f, 1.0f}};
int main() {
  float input[2];
  float x[1][2];
  for (size_t i = 0; i < 2; i++) input[i] = nondet_float();
  size_t i = 0;
  for (size_t b = 0; b < 1; b++)
    for (size_t w = 0; w < 2; w++) {
      x[b][w] = input[i];
      __ESBMC_assume(lo[b][w] <= x[b][w] && x[b][w] <= hi[b][w]);
      i++;
    }
  float out[1][2] = {{x[0][0] * 0.75f - x[0][1], x[0][1] * 0.5f}};
  int top = out[0][1] > out[0][0];
  __ESBMC_assert(top == 0, "top");
  return 0;
}
