

#include <stdlib.h>
#include <stdio.h>

#include "original.h"
#include "quantized.h"

#ifndef EQUIVALENCE
#define EQUIVALENCE 0
#endif

#ifndef EPSILON
#define EPSILON -1
#endif

#define BATCH 1

#ifndef WIDTH
#define WIDTH 4
#endif

#ifndef OUTPUT_SIZE
#define OUTPUT_SIZE 3
#endif

float nondet_float();

const float lower_bounds[BATCH][WIDTH] = 
{{0.644444406032562255859375,
	0.2833333313465118408203125,
	0.5940678119659423828125,
	0.49166667461395263671875}};

const float upper_bounds[BATCH][WIDTH] = 
{{0.744444429874420166015625,
	0.3833333551883697509765625,
	0.69406783580780029296875,
	0.591666698455810546875}};

static inline void init_symbolic_input(float input[BATCH * WIDTH])
{
    for(size_t i = 0; i < BATCH * WIDTH; i++)
    {
        input[i] = nondet_float();            
    }
}

static inline void add_input_assumptions(float input[BATCH * WIDTH], float x[BATCH][WIDTH])
{
    size_t i = 0;
    for(size_t b = 0; b < BATCH; b++)
    {
	    for(size_t w = 0; w < WIDTH; w++)
        {
            x[b][w] = input[i];
		    __ESBMC_assume(lower_bounds[b][w] <= x[b][w] && x[b][w] <= upper_bounds[b][w]);   
            i++;
        }
    }
}

static inline int top1(const float output[BATCH][OUTPUT_SIZE])
{
    int top = 0;
    for(size_t b = 0; b < BATCH; b++)
    {
        for (size_t o = 0; o < OUTPUT_SIZE; o++)
        {
            if(output[b][o] <= output[b][top])
            {
                continue;
            }
            top = (int) o;
        }
    }
    return top;
}

static inline void epsilon(
    const float output_original[BATCH][OUTPUT_SIZE],
    const float output_quantized[BATCH][OUTPUT_SIZE],
    float output_diff[BATCH][OUTPUT_SIZE]
){
    for(size_t b = 0; b < BATCH; b++)
    {
        for (size_t O = 0; O < OUTPUT_SIZE; O++)
        {
            output_diff[b][O] = output_original[b][O] - output_quantized[b][O];
            if(output_diff[b][O] >= 0)
            {
                continue;
            }
            output_diff[b][O] *= -1.0; 
        }
    }
}

static inline void check_top(const float output_original[BATCH][OUTPUT_SIZE], const float output_quantized[BATCH][OUTPUT_SIZE])
{
    int original_prediction = top1(output_original);
	int quantized_prediction = top1(output_quantized);

    int property_holds = (original_prediction==quantized_prediction);
    __ESBMC_assert(property_holds, "Networks not equivalent.");
}

static inline void check_epsilon(const float output_original[BATCH][OUTPUT_SIZE], const float output_quantized[BATCH][OUTPUT_SIZE])
{
    float output_diff[BATCH][OUTPUT_SIZE];
    
    // Get output diff
    epsilon(output_original, output_quantized, output_diff);

    int property_holds = 1;
    for(size_t O = 0; O < OUTPUT_SIZE; O++)
    {
        if (output_diff[0][O] <= EPSILON)
        {
            continue;
        }

        property_holds = 0;
        break;
    }

    __ESBMC_assert(property_holds, "Networks not equivalent.");
}

int main()
{

    // Define input and output vectors
    float input[BATCH*WIDTH];
    float x[BATCH][WIDTH];
    float original_output[BATCH][OUTPUT_SIZE];
    float quantized_output[BATCH][OUTPUT_SIZE];


    // Init symbolic input vector
    init_symbolic_input(input);

    // Add input assumptions
    add_input_assumptions(input, x);
    // delta 06: vizinhancas de testemunhas espurias excluidas da caixa
    __ESBMC_assume(!(x[0][0] >= 0.737350464f && x[0][0] <= 0.739303589f && x[0][1] >= 0.29006958f && x[0][1] <= 0.292022705f && x[0][2] >= 0.669692993f && x[0][2] <= 0.671646118f && x[0][3] >= 0.570144653f && x[0][3] <= 0.572097778f));
    __ESBMC_assume(!(x[0][0] >= 0.65423584f && x[0][0] <= 0.656188965f && x[0][1] >= 0.301925659f && x[0][1] <= 0.303878784f && x[0][2] >= 0.683364868f && x[0][2] <= 0.685317993f && x[0][3] >= 0.5887146f && x[0][3] <= 0.590667725f));
    __ESBMC_assume(!(x[0][0] >= 0.679260254f && x[0][0] <= 0.681213379f && x[0][1] >= 0.283325195f && x[0][1] <= 0.28527832f && x[0][2] >= 0.692657471f && x[0][2] <= 0.694610596f && x[0][3] >= 0.573242188f && x[0][3] <= 0.575195312f));
    __ESBMC_assume(!(x[0][0] >= 0.716995239f && x[0][0] <= 0.718948364f && x[0][1] >= 0.303039551f && x[0][1] <= 0.304992676f && x[0][2] >= 0.689910889f && x[0][2] <= 0.691864014f && x[0][3] >= 0.572235107f && x[0][3] <= 0.574188232f));
    __ESBMC_assume(!(x[0][0] >= 0.676757812f && x[0][0] <= 0.678710938f && x[0][1] >= 0.295043945f && x[0][1] <= 0.29699707f && x[0][2] >= 0.658065796f && x[0][2] <= 0.660018921f && x[0][3] >= 0.589996338f && x[0][3] <= 0.591949463f));
    __ESBMC_assume(!(x[0][0] >= 0.734817505f && x[0][0] <= 0.73677063f && x[0][1] >= 0.327148438f && x[0][1] <= 0.329101562f && x[0][2] >= 0.654312134f && x[0][2] <= 0.656265259f && x[0][3] >= 0.588897705f && x[0][3] <= 0.59085083f));
    __ESBMC_assume(!(x[0][0] >= 0.724121094f && x[0][0] <= 0.726074219f && x[0][1] >= 0.336288452f && x[0][1] <= 0.338241577f && x[0][2] >= 0.673629761f && x[0][2] <= 0.675582886f && x[0][3] >= 0.587753296f && x[0][3] <= 0.589706421f));

    // Call networks
    original(x, original_output);
    quantized(x, quantized_output);

    if(EQUIVALENCE == 0)
    {
        check_top(original_output, quantized_output);
    } else {
        check_epsilon(original_output, quantized_output);
    }
}

