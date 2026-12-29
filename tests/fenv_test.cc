#include <cfenv>
#include <cerrno>
#include <iostream>
#include <limits>
#include "Transforms.h"
int main(){
  Transform t;
  for(float g: {0.5f,2.f}){
    for(float v: {-0.f,1e-30f,1e30f,std::numeric_limits<float>::denorm_min(),std::numeric_limits<float>::max(),std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
      RawTile tile(0,0,0,0,1,1,1,32);tile.sampleType=SampleType::FLOATINGPOINT;tile.allocate();tile.dataLength=tile.capacity;*(float*)tile.data=v;
      errno=0;std::feclearexcept(FE_ALL_EXCEPT);t.gamma(tile,g);const int err=errno;const int flags=std::fetestexcept(FE_ALL_EXCEPT);
      std::cout<<g<<","<<v<<","<<*(float*)tile.data<<","<<err<<","<<flags<<"\n";
    }
  }
}
