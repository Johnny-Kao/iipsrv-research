#include "JPEGImage.h"
#include "Logger.h"
#include <iostream>
#include <cstdint>
#include <algorithm>
#include <cstdlib>
Logger logfile;
uint64_t hash(const RawTile&t){const unsigned char*p=(const unsigned char*)t.data;uint64_t h=1469598103934665603ULL;for(size_t i=0;i<t.dataLength;++i){h^=p[i];h*=1099511628211ULL;}return h;}
int main(int argc,char**argv){for(int a=1;a<argc;++a){try{JPEGImage im(argv[a]);im.Initialise();im.openImage();auto nr=im.getNumResolutions();bool native=std::getenv("IIP_NATIVE_CONTROL")!=nullptr; for(unsigned r=0;r<nr;++r){if(native ? im.getNativeResolution(r)>3 : im.getNativeResolution(r)<=3) continue;unsigned w=im.getImageWidth(r),h=im.getImageHeight(r);if(!w||!h)continue;auto t=im.getRegion(0,90,r,0,0,0,w,h);std::cout<<r<<','<<t.dataLength<<','<<hash(t)<<'\n';auto z=im.getRegion(0,90,r,0,w-1,h-1,1,1);std::cout<<r<<','<<z.dataLength<<','<<hash(z)<<'\n'; if(native) break;}}catch(const std::exception&e){std::cout<<"exception:"<<e.what()<<'\n';}catch(const std::string&e){std::cout<<"exception:"<<e<<'\n';}}}
