// Modified for Windows from Studio mac/metal/Fall.mm at 66d818d (Apache-2.0).
// CPU path only: no Objective-C, unistd, GPU buffers or retries. Keep the Studio ABI.
#include "Fall.h"

typedef void (*Step)(float4*,const int4*,const float4*,const int4*,int*,const float4*,const int*,const float4*,float4*,const float4*,const int4*,int);

// plan has two rows for each stretch of time: from key, to key, steps, where to keep the end from one, and the last row of tick.
// air has the first and the last row of load for each stretch. squares are the ends of four lists of squares of the weave. No
// two in one list share a point. The first two lists have every thread once.
extern "C" int ashen_fall(const char *, void **p, const long *, const float4 *load, const int4 *plan, const float4 *air, int stretches,
                          const int *squares, int seams) {
    int n=load[3][0];
    float4 now[]={air[0],load[1],load[2],load[3],air[1],load[4]};
    Step works[]={fall,pull,sew,keep};
    int step=0;
    for (int s=0;s<stretches;++s) {
        now[0]=air[2*s]; now[4]=air[2*s+1];
        const int4 &go=plan[2*s];
        for (int j=1;j<=go[2];++j,++step) {
            int4 tick[]={{n*(step%2),n*((step+1)%2),0,step},{go[0],go[1],j,go[2]},plan[2*s+1]};
            auto run=[&](int k,int count,int first,int what) {
                if (!count) return;
                tick[0][2]=first; tick[0][3]=what;
                for (int i=0;i<count;++i) works[k]((float4*)p[0],(int4*)p[1],(float4*)p[2],(int4*)p[3],(int*)p[4],(float4*)p[5],
                                                    (int*)p[6],(float4*)p[7],(float4*)p[8],now,tick,i);
            };
            run(0,n,0,step);
            // Threads pull after the skin has pushed, for in the crook of a knee it pushes from both sides. They always pull in the
            // same order, or cloth never comes to rest. The slants of one half of the squares take turns with the others.
            auto pull=[&](int k,int what) { run(1,squares[k+1]-squares[k],squares[k],what); };
            if (step%2) pull(2,1), pull(3,1);
            for (int k : {1,0}) pull(k,step%2 ? 2 : 3);
            // A seam has the last word, so its two sides have one place and one speed.
            run(2,seams,0,0);
            if (j==go[2] && go[3]) run(3,n,go[3]-1,0);
        }
    }
    return 0; // CPU, not Metal
}
