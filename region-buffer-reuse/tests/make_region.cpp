#include <tiffio.h>
#include <cassert>
#include <vector>
#include <string>
using namespace std;
static void make(const char* path,int depth,int ch,int format){
  TIFF* t=TIFFOpen(path,"w8");assert(t);
  TIFFSetField(t,TIFFTAG_IMAGEWIDTH,519); TIFFSetField(t,TIFFTAG_IMAGELENGTH,517);
  TIFFSetField(t,TIFFTAG_TILEWIDTH,256); TIFFSetField(t,TIFFTAG_TILELENGTH,256);
  TIFFSetField(t,TIFFTAG_SAMPLESPERPIXEL,ch); TIFFSetField(t,TIFFTAG_BITSPERSAMPLE,depth);
  TIFFSetField(t,TIFFTAG_SAMPLEFORMAT,format);
  TIFFSetField(t,TIFFTAG_PLANARCONFIG,PLANARCONFIG_CONTIG); TIFFSetField(t,TIFFTAG_PHOTOMETRIC,ch==1?PHOTOMETRIC_MINISBLACK:PHOTOMETRIC_RGB);
  TIFFSetField(t,TIFFTAG_COMPRESSION,COMPRESSION_NONE);
  auto n=TIFFTileSize(t);vector<unsigned char> data(n);
  for(unsigned k=0;k<TIFFNumberOfTiles(t);k++){
    for(size_t i=0;i<data.size();i++) data[i]=(i*17+i/117+k*19)%251;
    assert(TIFFWriteEncodedTile(t,k,data.data(),n)==n);
  }TIFFClose(t);
}
int main(){
 for(int b:{8,16,32})for(int c:{1,3})for(int f:{1,3}){
  if(f==3&&b!=32)continue;
  string p="fixtures/region-"+to_string(b)+"-"+to_string(c)+"-"+to_string(f)+".tif";
  make(p.c_str(),b,c,f);
 }
}
