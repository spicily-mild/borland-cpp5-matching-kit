struct Box { int left, top, right, bottom; };
int   boxArea(const Box *b);
int   clampTo(int value, int low, int high);
int   sumPositive(const int *values, int count);
int   spread(const int *values, int count);
float average(const float *values, int count);
const char *sizeName(int area);
extern int gCalls;
