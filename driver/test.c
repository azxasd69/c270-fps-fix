#include "limit.h"
#ifdef _WIN32
__declspec(dllexport)
#endif
int Test(unsigned char *p,unsigned long n) {return LimitFrames(p,n);}
