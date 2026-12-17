// Windows DirectShow control experiment. No frames are persisted.
#include <windows.h>
#include <dshow.h>
#include <qedit.h>
#include <cstdio>
#include <cmath>
#include <atomic>
#include <mutex>
#include <string>
#include <vector>

static std::atomic<bool> interrupted{false};
BOOL WINAPI cancel(DWORD event) {
    if (event != CTRL_C_EVENT && event != CTRL_BREAK_EVENT) return FALSE;
    interrupted = true;
    return TRUE;
}

struct Meter : ISampleGrabberCB {
    std::mutex lock;
    int count=0;
    double mean=0, spatial=0, changes=0, first=0, last=0;
    BYTE previous[8192]{};
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void **p) override {
        *p=nullptr;
        if(id!=IID_IUnknown && id!=IID_ISampleGrabberCB) return E_NOINTERFACE;
        *p=this; AddRef(); return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override {return 2;}
    ULONG STDMETHODCALLTYPE Release() override {return 1;}
    HRESULT STDMETHODCALLTYPE SampleCB(double,IMediaSample*) override {return E_NOTIMPL;}
    HRESULT STDMETHODCALLTYPE BufferCB(double t,BYTE* data,long len) override {
        if(len<3) return S_OK;
        std::lock_guard<std::mutex> guard(lock);
        double sum=0, sq=0, delta=0;
        int n=0;
        for(long i=0;i+2<len && n<8192;i+=3*127){
            int v=(29*data[i]+150*data[i+1]+77*data[i+2])/256;
            sum+=v; sq+=v*v; delta+=std::abs(v-previous[n]); previous[n++]=v;
        }
        mean+=sum/n;
        spatial+=std::sqrt(std::abs(sq/n-sum*sum/n/n));
        if(count) changes+=delta/n; else first=t;
        ++count; last=t;
        return S_OK;
    }
    bool measure(const char* label) {
        Sleep(550);
        {
            std::lock_guard<std::mutex> guard(lock);
            count=0; mean=spatial=changes=0;
        }
        for(int i=0;i<24 && !interrupted;i++) Sleep(50);
        std::lock_guard<std::mutex> guard(lock);
        if(count<2 || last<=first){printf("%s: insufficient samples\n",label);return false;}
        printf("%s: n=%d fps=%.2f luminance=%.2f contrast=%.2f change=%.2f\n",
               label,count,(count-1)/(last-first),mean/count,spatial/count,changes/(count-1));
        return true;
    }
};
static Meter meter;

template<class T> void create(REFCLSID cls,REFIID iid,T** out){
    if(FAILED(CoCreateInstance(cls,nullptr,CLSCTX_INPROC_SERVER,iid,(void**)out)))throw "COM class unavailable";
}
IBaseFilter *findCamera() {
    ICreateDevEnum *devices=nullptr;
    create(CLSID_SystemDeviceEnum,IID_ICreateDevEnum,&devices);
    IEnumMoniker *list=nullptr;
    if(devices->CreateClassEnumerator(CLSID_VideoInputDeviceCategory,&list,0)!=S_OK)throw "No camera";
    IMoniker *m=nullptr,*selected=nullptr;
    while(list->Next(1,&m,nullptr)==S_OK){
        IPropertyBag *bag=nullptr; VARIANT value; VariantInit(&value);
        if(SUCCEEDED(m->BindToStorage(nullptr,nullptr,IID_IPropertyBag,(void**)&bag))){
            if(SUCCEEDED(bag->Read(L"DevicePath",&value,nullptr)) && value.vt==VT_BSTR){
                std::wstring path(value.bstrVal);
                CharLowerBuffW(path.data(),(DWORD)path.size());
                if(path.find(L"vid_046d&pid_0825&mi_00")!=std::wstring::npos){
                    if(selected)throw "Multiple C270 devices. Disconnect extras.";
                    selected=m; m->AddRef();
                }
            }
            VariantClear(&value);bag->Release();
        }
        m->Release();
    }
    if(!selected)throw "C270 not found";
    IBaseFilter *camera=nullptr;
    if(FAILED(selected->BindToObject(nullptr,nullptr,IID_IBaseFilter,(void**)&camera)))throw "Camera busy";
    return camera;
}

template<class T>
bool experiment(T *api,long id,const char *label,long target){
    if(!api || interrupted)return true;
    long low,high,step,def,caps,saved,flags;
    if(FAILED(api->GetRange(id,&low,&high,&step,&def,&caps)) ||
       FAILED(api->Get(id,&saved,&flags)) || !(caps&2) || flags<1 || flags>2 ||
       target<low || target>high || (step>0 && (target-low)%step)){
        printf("%s: unsupported, skipped\n",label); return true;
    }
    long actual=0,mode=0;
    printf("%s: original=%ld mode=%ld requested=%ld\n",label,saved,flags,target);
    if(SUCCEEDED(api->Set(id,target,2)) && SUCCEEDED(api->Get(id,&actual,&mode)) && mode==2 && actual==target)
        meter.measure(label);
    else printf("%s: manual setting unconfirmed, skipped\n",label);
    for(int i=0;i<3;i++){
        api->Set(id,saved,flags);Sleep(100);
        if(SUCCEEDED(api->Get(id,&actual,&mode)) && flags==mode && (flags==1 || actual==saved)){
            printf("%s: restored mode=%ld value=%ld\n",label,mode,actual);return true;
        }
    }
    printf("RESTORE FAILED: %s original=%ld mode=%ld\n",label,saved,flags);
    return false;
}

int run(int rate,bool manual,bool vga){
    IGraphBuilder *g=nullptr;
    ICaptureGraphBuilder2 *builder=nullptr;
    create(CLSID_FilterGraph,IID_IGraphBuilder,&g);
    create(CLSID_CaptureGraphBuilder2,IID_ICaptureGraphBuilder2,&builder);
    builder->SetFiltergraph(g);
    auto camera=findCamera();
    if(FAILED(g->AddFilter(camera,L"C270")))throw "Cannot add camera";
    IAMStreamConfig* config=nullptr;
    if(FAILED(builder->FindInterface(&PIN_CATEGORY_CAPTURE,&MEDIATYPE_Video,camera,IID_IAMStreamConfig,(void**)&config)))throw "No capture interface";
    int n,size;
    if(FAILED(config->GetNumberOfCapabilities(&n,&size)) || size<(int)sizeof(VIDEO_STREAM_CONFIG_CAPS))throw "No capabilities";
    std::vector<BYTE> storage(size);
    bool chosen=false;
    for(int i=0;i<n&&!chosen;i++){
        AM_MEDIA_TYPE* mt=nullptr;
        if(config->GetStreamCaps(i,&mt,storage.data())!=S_OK)continue;
        auto caps=(VIDEO_STREAM_CONFIG_CAPS*)storage.data();
        if(mt->formattype==FORMAT_VideoInfo && mt->cbFormat>=sizeof(VIDEOINFOHEADER) && mt->subtype==MEDIASUBTYPE_MJPG){
            auto info=(VIDEOINFOHEADER*)mt->pbFormat;
            if(info->bmiHeader.biWidth==(vga?640:1280) && info->bmiHeader.biHeight==(vga?480:720) &&
               caps->MinFrameInterval<=10000000/rate+1 && caps->MaxFrameInterval>=10000000/rate){
                info->AvgTimePerFrame=10000000/rate;
                chosen=SUCCEEDED(config->SetFormat(mt));
            }
        }
        if(mt->pUnk)mt->pUnk->Release();
        CoTaskMemFree(mt->pbFormat); CoTaskMemFree(mt);
    }
    if(!chosen)throw "Requested MJPEG rate unavailable. No settings changed.";
    IBaseFilter *grab=nullptr,*sink=nullptr;
    create(CLSID_SampleGrabber,IID_IBaseFilter,&grab);
    const GUID nullRenderer={0xc1f400a4,0x3f08,0x11d3,{0x9f,0x0b,0,0x60,0x08,0x03,0x9e,0x37}}; create(nullRenderer,IID_IBaseFilter,&sink);
    ISampleGrabber *samples=nullptr;
    if(FAILED(grab->QueryInterface(IID_ISampleGrabber,(void**)&samples)))throw "No sample grabber";
    g->AddFilter(grab,L"Meter");g->AddFilter(sink,L"Discard");
    AM_MEDIA_TYPE rgb{}; rgb.majortype=MEDIATYPE_Video;rgb.subtype=MEDIASUBTYPE_RGB24;
    samples->SetMediaType(&rgb); samples->SetCallback(&meter,1);
    if(FAILED(builder->RenderStream(&PIN_CATEGORY_CAPTURE,&MEDIATYPE_Video,camera,grab,sink)))throw "Cannot render";
    IAMCameraControl* cc=nullptr; IAMVideoProcAmp* amp=nullptr;
    camera->QueryInterface(IID_IAMCameraControl,(void**)&cc);
    camera->QueryInterface(IID_IAMVideoProcAmp,(void**)&amp);
    IMediaControl *control=nullptr;g->QueryInterface(IID_IMediaControl,(void**)&control);
    if(!control || FAILED(control->Run()))throw "Start failed";
    bool ok=meter.measure("baseline");
    if(ok && manual){
        ok=experiment(cc,CameraControl_Exposure,"exposure -7",-7)
        && experiment(cc,CameraControl_Exposure,"exposure -5",-5)
        && experiment(amp,VideoProcAmp_Gain,"gain 0",0)
        && experiment(amp,VideoProcAmp_Gain,"gain 64",64)
        && experiment(amp,13,"anti-flicker 50 Hz",1)
        && experiment(amp,13,"anti-flicker 60 Hz",2);
        if(ok && !interrupted) meter.measure("after");
    }
    control->Stop(); samples->SetCallback(nullptr,1);
    return ok&&!interrupted?0:2;
}
int main(int argc,char** argv){
    setbuf(stdout,nullptr);
    if(argc<2 || (std::string(argv[1])!="25" && std::string(argv[1])!="30")){
        puts("probe.exe 25|30 [--experiment] [--vga]");return 1;
    }
    bool manual=false,vga=false;
    for(int i=2;i<argc;i++){
        if(std::string(argv[i])=="--experiment")manual=true;
        else if(std::string(argv[i])=="--vga")vga=true;
        else return 1;
    }
    SetConsoleCtrlHandler(cancel,TRUE);
    CoInitializeEx(nullptr,COINIT_MULTITHREADED);
    try{return run(atoi(argv[1]),manual,vga);}
    catch(const char *error){puts(error);return 1;}
}
