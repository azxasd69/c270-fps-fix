#define main probe_main
#include "probe.cpp"
#undef main
#include <cassert>

struct FakeControl {
    long value=45, mode=2;
    bool broken=false;
    HRESULT GetRange(long, long* a,long* b,long* step,long* def,long* caps){
        *a=0; *b=100; *step=1; *def=50; *caps=3;
        return S_OK;
    }
    HRESULT Get(long,long* v,long* f){*v=value;*f=mode;return S_OK;}
    HRESULT Set(long,long v,long f){
        if(broken && v==45) return E_FAIL;
        value=v; mode=f;
        // Reproduce a device changing the control despite reporting failure.
        return v==20 ? E_FAIL : S_OK;
    }
};
int main(){
    FakeControl control;
    assert(experiment(&control,0,"manual rollback",20));
    assert(control.value==45 && control.mode==2);
    control.mode=1;
    assert(experiment(&control,0,"auto rollback",20));
    assert(control.value==45 && control.mode==1);
    assert(experiment(&control,0,"range check",999));
    assert(control.value==45 && control.mode==1);
    control.broken=true;
    assert(!experiment(&control,0,"simulated broken rollback",20));
    BYTE dark[1024]={}, bright[1024];
    memset(bright,255,sizeof bright);
    meter.BufferCB(0,dark,sizeof dark);
    meter.BufferCB(0.04,bright,sizeof bright);
    assert(meter.count==2 && meter.spatial==0 && meter.mean==255 && meter.changes==255);
    puts("PASS: rollback, range and sample tests. No camera opened.");
}
