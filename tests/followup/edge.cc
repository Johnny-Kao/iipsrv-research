#include <algorithm>
#include <cmath>
#include <chrono>
#include <iostream>
#include <vector>
#include <cstring>
#include <limits>
#include <iomanip>
#include <fstream>
#include <string>
#include <sys/resource.h>
#include "Transforms.h"
static uint32_t bits(float f){uint32_t n; std::memcpy(&n,&f,4); return n;}
static float number(uint32_t n){float f; std::memcpy(&f,&n,4); return f;}
static double cpu(const rusage& r){return r.ru_utime.tv_sec+r.ru_stime.tv_sec+(r.ru_utime.tv_usec+r.ru_stime.tv_usec)*1e-6;}
static bool equivalent(float a,float b){return bits(a)==bits(b)||(std::isnan(a)&&std::isnan(b));}
static uint64_t quant(float v, double maxval){const double x=v;return (uint64_t)((x>0?(x<1?x:1):0)*maxval+0.5);}
static float ref(float v,float g){const long double x=v<0.f?0.f:v;if(g==2.f)return (float)(x*x);if(g==0.5f)return x==0?0.f:(float)std::sqrt(x);return g==1.f?v:std::pow(v<0.f?0.f:v,g);}
static int correctness(){
  const size_t n=1048576;std::vector<float> src(n+2),buf(n+2);uint32_t seed=1234567;Transform t;
  const std::vector<uint32_t> edges={0,0x80000000u,1,0x80000001u,0x007fffffu,0x00800000u,0x7f7fffffu,0xff7fffffu,0x7f800000u,0xff800000u,0x7fc00000u,0xffc12345u,0x7f800001u,0x3f800000u,0x3f7fffffu,0x3f800001u,0x20000000u,0x1a000000u,0x5f800000u};
  for(size_t i=0;i<n;i++){seed=seed*1664525u+1013904223u;src[i+1]=i<edges.size()?number(edges[i]):i<n/2?number(seed):((seed>>8)&0xffffff)/16777215.f;}
  src.front()=123.75f;src.back()=-13.5f;
  const std::vector<float> gs={0.5f,2.f,1.f,0.f,-0.f,-2.f,-0.5f,0.45f,2.2f,number(0x3effffffu),number(0x3f000001u),number(0x3fffffffu),number(0x40000001u),std::numeric_limits<float>::infinity(),-std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()};
  for(float g:gs){buf=src;RawTile in(0,0,0,0,1024,1024,1,32);in.sampleType=SampleType::FLOATINGPOINT;in.data=buf.data()+1;in.capacity=in.dataLength=n*4;in.memoryManaged=false;const auto ptr=in.data; t.gamma(in,g);
    uint64_t hash=1469598103934665603ULL;size_t err=0;size_t q8=0;size_t q16=0;size_t q32=0;uint32_t maxulp=0;
    for(size_t i=1;i<=n;i++){float a=buf[i];float b=ref(src[i],g);if(!equivalent(a,b)){++err;if(std::isfinite(a)&&std::isfinite(b)&&a>=0&&b>=0)maxulp=std::max(maxulp,bits(a)>bits(b)?bits(a)-bits(b):bits(b)-bits(a));}q8+=quant(a,255)!=quant(b,255);q16+=quant(a,65535)!=quant(b,65535);q32+=quant(a,4294967295.0)!=quant(b,4294967295.0);hash=(hash^bits(a))*1099511628211ULL;}
    if(in.data!=ptr||in.memoryManaged||in.capacity!=n*4||in.dataLength!=n*4||in.width!=1024||in.height!=1024||in.channels!=1||in.bpc!=32||in.sampleType!=SampleType::FLOATINGPOINT||bits(buf.front())!=bits(src.front())||bits(buf.back())!=bits(src.back()))return 2;
    std::cout<<std::hex<<bits(g)<<std::dec<<","<<hash<<","<<err<<","<<q8<<","<<q16<<","<<q32<<","<<maxulp<<"\n";
  }
  RawTile invalid;t.gamma(invalid,.5f);t.gamma(invalid,2.f);return 0;
}
static long hwm(){std::ifstream f("/proc/self/status");std::string key;while(f>>key){if(key=="VmHWM:"){long n;f>>n;return n;}std::string line;std::getline(f,line);}return -1;}
static int bench(int w,int h,int c,float g,int reps,int pattern){
  const size_t n=(size_t)w*h*c;std::vector<float> src(n);uint32_t seed=2345123;for(auto& v:src){seed=seed*1664525u+1013904223u;v=((seed>>8)&0xffffff)/16777215.f;}
  if(pattern==1)std::fill(src.begin(),src.end(),0.f);
  if(pattern==2)std::fill(src.begin(),src.end(),-0.25f);
  if(pattern==3)for(size_t i=0;i<n;i++)if(i%10)src[i]=0.f;
  if(pattern==4)std::fill(src.begin(),src.end(),1.f);
  RawTile in(0,0,0,0,w,h,c,32);in.sampleType=SampleType::FLOATINGPOINT;in.allocate();in.dataLength=in.capacity;Transform t;std::memcpy(in.data,src.data(),n*4);t.gamma(in,g);double wall=0,ct=0;rusage a,b;uint64_t hash=0;
  for(int i=0;i<reps;i++){std::memcpy(in.data,src.data(),n*4);getrusage(RUSAGE_SELF,&a);auto start=std::chrono::steady_clock::now();t.gamma(in,g);auto end=std::chrono::steady_clock::now();getrusage(RUSAGE_SELF,&b);wall+=std::chrono::duration<double,std::milli>(end-start).count();ct+=1000*(cpu(b)-cpu(a));hash+=bits(((float*)in.data)[(i*104729ULL)%n]);}
  std::cout<<std::setprecision(10)<<wall/reps<<","<<ct/reps<<","<<hwm()<<","<<hash<<"\n";return 0;
}
int main(int argc,char**argv){if(argc==1)return correctness();return bench(atoi(argv[1]),atoi(argv[2]),atoi(argv[3]),strtof(argv[4],nullptr),atoi(argv[5]),argc>6?atoi(argv[6]):0);}
