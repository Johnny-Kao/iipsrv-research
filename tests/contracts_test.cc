#include "Transforms.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>
#include <cstring>
#ifdef _OPENMP
#include <omp.h>
#endif
#ifdef INJECT_MALLOC
static std::atomic<long> fail_at(0);
extern "C" void* __real_malloc(size_t);
extern "C" void* __wrap_malloc(size_t n){
  long count=fail_at.load();
  while(count>0){
    if(fail_at.compare_exchange_weak(count,count-1)){
      if(count==1) return nullptr;
      break;
    }
  }
  return __real_malloc(n);
}
#endif
struct Model {
  int bands;
  std::vector<float> mean;
  std::vector<std::vector<float>> ev;
  explicit Model(int c):bands(c),mean(c),ev(2){
    ev[0].resize(c); ev[1].resize(size_t(c)*c);
    for(int i=0;i<c;++i){
      mean[i]=0.35f+i*0.0003f;
      ev[0][i]=0.002f+0.003f*i;
      if(i==0) ev[0][i]=1e-6f;
      if(i==1) ev[0][i]=std::nextafter(1e-6f,1.0f);
      if(i==2) ev[0][i]=0.0f;
      for(int j=0;j<c;++j) ev[1][size_t(i)*c+j]=float(std::sqrt((i==0?1.:2.)/c)*std::cos(3.14159265358979323846*i*(j+0.5)/c));
    }
  }
};
static void verify(bool b,const char* what){if(!b) throw std::runtime_error(what);}
static uint32_t random_value(uint32_t& s){s^=s<<13;s^=s>>17;s^=s<<5;return s;}
static std::vector<float> source(size_t n){std::vector<float> v(n);uint32_t s=87654321;for(float& x:v) x=(random_value(s)>>8)*(1.0f/16777216.0f);return v;}
static void test_reference(int channels,unsigned pixels,bool borrowed){
  Model m(channels); const size_t n=size_t(channels)*pixels; std::vector<float> original=source(n);
  // Guard both ends of externally owned storage to check the in-place contract.
  std::vector<float> external;
  RawTile tile(0,0,0,0,pixels,1,channels,32); tile.sampleType=SampleType::FLOATINGPOINT;
  if(borrowed){external.resize(n+2,-17.f); std::copy(original.begin(),original.end(),external.begin()+1); tile.data=external.data()+1; tile.memoryManaged=false; tile.capacity=n*4;}
  else {tile.allocate();std::memcpy(tile.data,original.data(),n*4);}
  tile.dataLength=n*4; tile.timestamp=123; void* initial=tile.data;
  Transform t; t.pca(tile,m.ev,m.mean);
  verify(tile.data==initial && tile.memoryManaged!=borrowed && tile.dataLength==n*4 && tile.capacity==n*4 && tile.timestamp==123 && tile.width==pixels && tile.height==1 && tile.channels==channels && tile.bpc==32 && tile.sampleType==SampleType::FLOATINGPOINT,"RawTile metadata/ownership changed");
  if(borrowed) verify(external.front()==-17.f && external.back()==-17.f,"guard changed");
  std::vector<int> order(channels); for(int i=0;i<channels;++i)order[i]=i;
  std::sort(order.begin(),order.end(),[&](int a,int b){return m.ev[0][a]>m.ev[0][b];});
  const float* out=static_cast<float*>(tile.data); size_t mismatches=0; double maxerr=0;
  // Full oracle for every pixel and component, including the last partial batch.
  for(unsigned p=0;p<pixels;++p){
    for(int j=0;j<channels;++j){
      int q=order[j];long double acc=0;
      for(int i=0;i<channels;++i)acc+=(long double)m.ev[1][size_t(q)*channels+i]*((long double)original[size_t(p)*channels+i]-m.mean[i]);
      long double y=0.5L;
      if(m.ev[0][q]>1e-6f)y+=acc/(5.5L*std::sqrt((long double)m.ev[0][q]));
      float expected=(float)std::max(0.L,std::min(1.L,y));double err=std::abs(double(out[size_t(p)*channels+j])-expected);
      if(err!=0)++mismatches;maxerr=std::max(maxerr,err);
    }
  }
  std::cout<<"oracle "<<channels<<" "<<pixels<<" borrowed="<<borrowed<<" n="<<n<<" mismatches="<<mismatches<<" maxerr="<<maxerr<<"\n";
  // Float64 computed from Float32 inputs, small differences near rounding ties are allowed.
  verify(maxerr<=std::numeric_limits<float>::epsilon(),"float64 oracle tolerance");
}
static void test_noop(){
  RawTile tile(0,0,0,0,3,1,2,32);tile.sampleType=SampleType::FLOATINGPOINT;tile.allocate();tile.dataLength=24;
  float* p=static_cast<float*>(tile.data);for(int i=0;i<6;++i)p[i]=i+0.5f;
  Model m(2);Transform t;t.pca(tile,{},m.mean);for(int i=0;i<6;++i)verify(p[i]==i+0.5f,"bad model changed input");
  t.pca(tile,m.ev,{});for(int i=0;i<6;++i)verify(p[i]==i+0.5f,"missing mean changed input");
  std::cout<<"invalid inputs unchanged\n";
}
#ifdef INJECT_MALLOC
static void test_failure(long nth){
  const unsigned pixels=65537;const int c=32;Model m(c);auto input=source(size_t(c)*pixels);
  RawTile tile(0,0,0,0,pixels,1,c,32);tile.sampleType=SampleType::FLOATINGPOINT;tile.allocate();tile.dataLength=input.size()*4;
  std::memcpy(tile.data,input.data(),tile.dataLength);Transform t;bool failed=false;fail_at.store(nth);
  try{t.pca(tile,m.ev,m.mean);}catch(const std::bad_alloc&){failed=true;}
  fail_at.store(0);verify(failed,"fault injection did not trigger");
  std::memcpy(tile.data,input.data(),tile.dataLength);t.pca(tile,m.ev,m.mean);
  verify(std::isfinite(static_cast<float*>(tile.data)[0]),"retry failed");std::cout<<"allocation failure "<<nth<<" caught; retry succeeded\n";
}
#endif
int main(){try{test_noop();
#ifdef INJECT_MALLOC
 for(long n:{1L,2L,5L,10L})test_failure(n);
#else
 test_reference(32,65537,true);test_reference(33,65539,false);
#endif
 return 0;}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
