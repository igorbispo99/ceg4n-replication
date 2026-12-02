#include <stdlib.h>
float nondet_float();
const float lower_bounds[1][4] = {{0.64f, 0.28f, 0.59f, 0.49f}};
const float upper_bounds[1][4] = {{0.74f, 0.38f, 0.69f, 0.59f}};

static inline int top1(const float output[1][3])
{
    int top = 0;
    for (size_t o = 0; o < 3; o++)
        if (output[0][o] <= output[0][top]) continue; else top = o;
    return top;
}

int main()
{
    float input[4];
    float x[1][4];
    float out[1][3];
    for (size_t i = 0; i < 4; i++) input[i] = nondet_float();
    size_t i = 0;
    for (size_t w = 0; w < 4; w++) {
        x[0][w] = input[i];
        __ESBMC_assume(lower_bounds[0][w] <= x[0][w] && x[0][w] <= upper_bounds[0][w]);
        i++;
    }
    for (int o = 0; o < 3; o++) out[0][o] = x[0][o];
    __ESBMC_assert(top1(out) != 0, "top");
    return 0;
}
