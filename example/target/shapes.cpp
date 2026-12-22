#include "shapes.h"
int gCalls = 0;

int boxArea(const Box *b)
{
   gCalls++;
   return (b->right - b->left) * (b->bottom - b->top);
}

int clampTo(int value, int low, int high)
{
   if (value < low)
      return low;
   if (value > high)
      return high;
   return value;
}

int sumPositive(const int *values, int count)
{
   int total = 0;
   for (int i = 0; i < count; i++)
      if (values[i] > 0)
         total += values[i];
   return total;
}

int spread(const int *values, int count)
{
   int lowest = values[0];
   int highest = values[0];
   for (int i = 1; i < count; i++)
   {
      if (values[i] < lowest)
         lowest = values[i];
      if (values[i] > highest)
         highest = values[i];
   }
   return highest - lowest;
}

float average(const float *values, int count)
{
   float total = 0.0f;
   for (int i = 0; i < count; i++)
      total += values[i];
   return total / count;
}

const char *sizeName(int area)
{
   gCalls++;
   if (area > 100)
      return "large";
   return "small";
}
