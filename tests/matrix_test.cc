#include "Transforms.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <sys/resource.h>
#ifdef _OPENMP
#include <omp.h>
#endif
static uint32_t next(uint32_t& s){ s ^= s<<13; s ^= s>>17; s ^= s<<5; return s; }
static double cpu(const rusage& r){ return r.ru_utime.tv_sec+r.ru_utime.tv_usec/1e6+r.ru_stime.tv_sec+r.ru_stime.tv_usec/1e6; }
int main(int argc,char** argv){
  if(argc!=4) return 2;
  int c=std::stoi(argv[1]); unsigned w=std::stoul(argv[2]); unsigned h=std::stoul(argv[3]);
  const uint64_t pixels=(uint64_t)w*h, n=pixels*c;
  RawTile tile(0,0,0,0,w,h,c,32); tile.sampleType=SampleType::FLOATINGPOINT; tile.allocate(); tile.dataLength=n*sizeof(float);
  float* data=static_cast<float*>(tile.data); uint32_t seed=123456789;
  for(uint64_t i=0;i<n;++i) data[i]=(next(seed)>>8)*(1.0f/16777216.0f);
  std::vector<float> mean(c); std::vector<std::vector<float>> eigen(2);
  eigen[0].resize(c); eigen[1].resize((size_t)c*c);
  for(int i=0;i<c;++i){
    mean[i]=0.4f+(next(seed)>>8)*(0.2f/16777216.0f);
    eigen[0][i]=(i==0 && c>3)?1e-7f:0.002f+0.003f*i;
    for(int j=0;j<c;++j) eigen[1][(size_t)i*c+j]=float(std::sqrt((i==0?1.:2.)/c)*std::cos(3.14159265358979323846*i*(j+0.5)/c));
  }
  std::vector<int> order(c); std::iota(order.begin(),order.end(),0);
  std::sort(order.begin(),order.end(),[&](int a,int b){return eigen[0][a]>eigen[0][b];});
  const size_t samples=std::min<uint64_t>(48,pixels);
  std::vector<uint64_t> indices(samples);
  std::vector<float> refs(samples*c);
  for(size_t k=0;k<samples;++k){
    uint64_t ix=(k<4)?std::min<uint64_t>(pixels-1,k==0?0:k==1?255:k==2?256:pixels-1):(uint64_t(k)*7919)%pixels;
    indices[k]=ix;
    for(int j=0;j<c;++j){
      int q=order[j]; long double z=0;
      for(int i=0;i<c;++i) z+=(long double)eigen[1][(size_t)q*c+i]*((long double)data[ix*c+i]-mean[i]);
      long double lambda=eigen[0][q]; long double y=0.5L;
      if(lambda>static_cast<long double>(1e-6f)) y+=z/(5.5L*std::sqrt(lambda));
      refs[k*c+j]=(float)std::max(0.L,std::min(1.L,y));
    }
  }
  int team=1;
#ifdef _OPENMP
#pragma omp parallel reduction(max:team)
  { team=omp_get_num_threads(); }
#endif
  rusage r0,r1; getrusage(RUSAGE_SELF,&r0);
  auto t0=std::chrono::steady_clock::now(); Transform t; t.pca(tile,eigen,mean);
  auto t1=std::chrono::steady_clock::now(); getrusage(RUSAGE_SELF,&r1);
  uint64_t hash=1469598103934665603ULL, diff=0; double max_error=0, rmse=0;
  for(uint64_t i=0;i<n;++i){ uint32_t bits; std::memcpy(&bits,data+i,4); hash=(hash^bits)*1099511628211ULL; }
  for(size_t k=0;k<samples;++k) for(int j=0;j<c;++j){
    double e=std::abs(double(data[indices[k]*c+j])-refs[k*c+j]);
    if(e!=0) ++diff; max_error=std::max(max_error,e); rmse+=e*e;
  }
  std::cout<<std::setprecision(12)<<std::chrono::duration<double,std::milli>(t1-t0).count()<<","<<(cpu(r1)-cpu(r0))*1000<<","<<r1.ru_maxrss<<","<<hash<<","<<diff<<","<<max_error<<","<<std::sqrt(rmse/(samples*c))<<","<<samples*c<<","<<team<<","<<(r1.ru_minflt-r0.ru_minflt)<<","<<(r1.ru_majflt-r0.ru_majflt)<<"\n";
}
