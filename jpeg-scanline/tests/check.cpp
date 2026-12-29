#include "JPEGImage.h"
#include "Logger.h"
#include <iostream>
#include <cstdint>
#include <algorithm>
Logger logfile;
uint64_t hash(const RawTile &t){ const unsigned char* p=(const unsigned char*)t.data; uint64_t h=1469598103934665603ULL; for(size_t i=0;i<t.dataLength;++i){h^=p[i];h*=1099511628211ULL;}return h; }
void print(const RawTile&t){std::cout << t.width << ',' << t.height << ',' << t.channels << ',' << t.dataLength << ',' << hash(t) << '\n';}
int main(int argc,char** argv){for(int a=1;a<argc;++a){try{JPEGImage im(argv[a]); im.Initialise(); im.openImage(); unsigned int nr=im.getNumResolutions(); std::cout << argv[a] << ',' << nr << '\n'; for(int r=nr-1;r>=0;--r){unsigned w=im.getImageWidth(r),h=im.getImageHeight(r);if(!w||!h)continue;std::cout<<r<<'\n';print(im.getTile(0,90,r,0,0));unsigned x=std::min(3u,w-1),y=std::min(5u,h-1);print(im.getRegion(0,90,r,0,x,y,std::min(127u,w-x),std::min(115u,h-y)));print(im.getRegion(0,90,r,0,w-1,h-1,1,1)); if(im.getNativeResolution(r)>3) print(im.getRegion(0,90,r,0,0,0,w,h));}print(im.getTile(0,90,nr-1,0,0));}catch(const std::exception& e){std::cout<<"EXCEPTION:"<<e.what()<<'\n';}catch(const std::string&e){std::cout<<"EXCEPTION:"<<e<<'\n';}}}
