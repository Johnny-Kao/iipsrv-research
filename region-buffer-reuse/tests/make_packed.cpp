#include <tiffio.h>
#include <cassert>
#include <vector>
#include <string>
int main(){for(unsigned b:{1,2,4,6,10,12,14}){
 std::string p="fixtures/packed-"+std::to_string(b)+".tif"; TIFF*t=TIFFOpen(p.c_str(),"w");assert(t);
 unsigned w=131,h=99,tw=64,th=32;
 TIFFSetField(t,TIFFTAG_IMAGEWIDTH,w);TIFFSetField(t,TIFFTAG_IMAGELENGTH,h);TIFFSetField(t,TIFFTAG_TILEWIDTH,tw);TIFFSetField(t,TIFFTAG_TILELENGTH,th);TIFFSetField(t,TIFFTAG_SAMPLESPERPIXEL,1);TIFFSetField(t,TIFFTAG_BITSPERSAMPLE,b);TIFFSetField(t,TIFFTAG_SAMPLEFORMAT,SAMPLEFORMAT_UINT);TIFFSetField(t,TIFFTAG_PHOTOMETRIC,PHOTOMETRIC_MINISBLACK);TIFFSetField(t,TIFFTAG_PLANARCONFIG,PLANARCONFIG_CONTIG);TIFFSetField(t,TIFFTAG_COMPRESSION,COMPRESSION_NONE);
 std::vector<unsigned char> bytes(TIFFTileSize(t));for(unsigned y=0;y<h;y+=th)for(unsigned x=0;x<w;x+=tw){for(unsigned i=0;i<bytes.size();i++)bytes[i]=(i*13+x*3+y*7)%256;assert(TIFFWriteTile(t,bytes.data(),x,y,0,0)>0);}TIFFClose(t);
}}
