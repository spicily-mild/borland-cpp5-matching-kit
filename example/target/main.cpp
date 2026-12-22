#include <stdio.h>
#include "shapes.h"
static int numbers[] = { 4, -7, 12, 30, -2 };
static float weights[] = { 1.5f, 2.5f, 8.0f };

int main()
{
   Box b = { 2, 3, 14, 13 };
   int area = boxArea(&b);
   printf("area %d (%s)\n", area, sizeName(area));
   printf("sum %d, clamped %d\n", sumPositive(numbers, 5), clampTo(area, 0, 100));
   printf("spread %d\n", spread(numbers, 5));
   printf("average %f, calls %d\n", average(weights, 3), gCalls);
   return 0;
}
