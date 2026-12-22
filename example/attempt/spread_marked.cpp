#include "shapes.h"

int spread(const int *values, int count)
{
   {{* int highest = values[0]; ||| int lowest = values[0]; }}
   for (int i = 1; i < count; i++)
   {
      if ({{ values[i] < lowest ||| lowest > values[i] }})
         lowest = values[i];
      if (values[i] > highest)
         highest = values[i];
   }
   return highest - lowest;
}
