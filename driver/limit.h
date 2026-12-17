#include "table.h"
/* Match the entire measured VS block, including all format and frame records.
   Preserve transport size with one opaque descriptor outside VS. */
static int LimitFrames(unsigned char *p, unsigned long n) {
    unsigned long i=0, j;
    if (!p || n<9 || n>65535 || p[0]!=9 || p[1]!=2 ||
        n!=(unsigned long)(p[2]+256*p[3])) return 0;
    while (i+9<=n) {
        unsigned long len=p[i];
        if (len<2 || len>n-i) return 0;
        if (len==9 && p[i+1]==4 && !p[i+3] && p[i+5]==14 && p[i+6]==2 &&
            n-i>=9+sizeof(original)) {
            unsigned char *vs=p+i+9;
            for (j=0;j<sizeof(original);j++) if (vs[j]!=original[j]) return 0;
            for (j=0;j<sizeof(limited);j++) vs[j]=limited[j];
            return 1;
        }
        i+=len;
    }
    return 0;
}
