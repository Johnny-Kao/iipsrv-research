#include <tiffio.h>
#include <vector>
#include <string>
#include <cassert>
#include <cstdio>
#include <algorithm>
int main(){for(int codec:{COMPRESSION_NONE,COMPRESSION_JPEG,COMPRESSION_WEBP,COMPRESSION_ADOBE_DEFLATE}){
  std::string p="fixtures/fixture-"+std::to_string(codec)+".tif";TIFF*t=TIFFOpen(p.c_str(),"w8");assert(t);
  for(unsigned lev=0;lev<5;lev++){
    unsigned w=4099>>lev,h=3077>>lev,tw=256,th=256;
    TIFFSetField(t,TIFFTAG_IMAGEWIDTH,w);TIFFSetField(t,TIFFTAG_IMAGELENGTH,h);TIFFSetField(t,TIFFTAG_TILEWIDTH,tw);TIFFSetField(t,TIFFTAG_TILELENGTH,th);
    TIFFSetField(t,TIFFTAG_SAMPLESPERPIXEL,3);TIFFSetField(t,TIFFTAG_BITSPERSAMPLE,8);TIFFSetField(t,TIFFTAG_SAMPLEFORMAT,SAMPLEFORMAT_UINT);TIFFSetField(t,TIFFTAG_PLANARCONFIG,PLANARCONFIG_CONTIG);TIFFSetField(t,TIFFTAG_PHOTOMETRIC,PHOTOMETRIC_RGB);TIFFSetField(t,TIFFTAG_COMPRESSION,codec);if(lev)TIFFSetField(t,TIFFTAG_SUBFILETYPE,FILETYPE_REDUCEDIMAGE);
    if(codec==COMPRESSION_JPEG)TIFFSetField(t,TIFFTAG_JPEGQUALITY,85);if(codec==COMPRESSION_WEBP)TIFFSetField(t,TIFFTAG_WEBP_LEVEL,80);
    std::vector<unsigned char> a(tw*th*3);for(unsigned y=0;y<h;y+=th)for(unsigned x=0;x<w;x+=tw){for(unsigned j=0;j<th;j++)for(unsigned i=0;i<tw;i++)for(unsigned c=0;c<3;c++){unsigned xx=std::min(w-1,x+i),yy=std::min(h-1,y+j);a[(j*tw+i)*3+c]=(xx/9+yy/13+c*71+(xx*yy%29)*2+(xx/73^yy/51)*7+lev*19)%256;} assert(TIFFWriteTile(t,a.data(),x,y,0,0)>0);}
    assert(TIFFWriteDirectory(t));
  }TIFFClose(t);fprintf(stderr,"made %s\n",p.c_str());
}}
