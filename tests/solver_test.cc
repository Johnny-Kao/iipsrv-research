#include "Transforms.h"
#include <cmath>
#include <cstring>
#include <iostream>
#include <chrono>
int main(){Transform t;for(int c:{3,8,32,64,128,260}){
 std::vector<float> cov(size_t(c)*c);
 for(int i=0;i<c;++i) for(int j=0;j<c;++j) cov[size_t(i)*c+j]=(i==j?2.f+float(i)/c:0.03f/(1+std::abs(i-j)));
 uint64_t hash=1469598103934665603ULL;auto start=std::chrono::steady_clock::now();
 auto out=t.eigenvectors(cov);auto end=std::chrono::steady_clock::now();
 for(auto& v:out)for(float f:v){uint32_t x;std::memcpy(&x,&f,4);hash=(hash^x)*1099511628211ULL;}
 std::cout<<c<<","<<hash<<","<<std::chrono::duration<double,std::milli>(end-start).count()<<"\n";
}}
