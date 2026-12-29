#include "JPEGImage.h"
#include "Logger.h"
#include <new>
#include <iostream>
#include <cassert>
Logger logfile;
static bool fail_next=false;
void* operator new[](std::size_t n,const std::nothrow_t&) noexcept {if(fail_next){fail_next=false;return nullptr;} try{return ::operator new[](n);}catch(...){return nullptr;}}
int main(int argc,char**argv){JPEGImage im(argv[1]);im.Initialise();im.openImage();auto w=im.getImageWidth(0),h=im.getImageHeight(0);fail_next=true;bool caught=false;try{im.getRegion(0,90,0,0,0,0,w,h);}catch(const std::string&e){caught=e=="JPEGImage :: Unable to allocate memory for tile";std::cout<<e<<'\n';}if(!caught||fail_next)return 1;auto tile=im.getRegion(0,90,0,0,0,0,w,h);if(tile.dataLength!=w*h*im.getNumChannels())return 2;std::cout<<"allocation failure and retry PASS\n";}
