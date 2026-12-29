// SPDX-License-Identifier: GPL-3.0-or-later
// Generated valid TIFFs; compare native tile output against independent sample values.
#include <tiffio.h>
#include "TPTImage.h"
#include "Logger.h"
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

Logger logfile;
static unsigned selections=0;
extern "C" int __real_TIFFSetDirectory(TIFF*, tdir_t);
extern "C" int __real_TIFFSetSubDirectory(TIFF*, toff_t);
extern "C" int __wrap_TIFFSetDirectory(TIFF* t, tdir_t d) {
  ++selections; return __real_TIFFSetDirectory(t,d);
}
extern "C" int __wrap_TIFFSetSubDirectory(TIFF* t, toff_t d) {
  ++selections; return __real_TIFFSetSubDirectory(t,d);
}
static void require(bool ok, const char* text) {
  if (!ok) throw std::runtime_error(text);
}
static unsigned sample(unsigned plane,unsigned level,unsigned x,unsigned y,unsigned c,unsigned bits) {
  unsigned v = 17 + 61*plane + 47*level + 3*x + 11*y + 23*c;
  return bits==8 ? v%256 : (v*71+5)%65536;
}
template<class T> static void write_level(TIFF* t,unsigned p,unsigned l,bool sub,bool tagged) {
  unsigned dim=512u>>l, tile=64, bits=sizeof(T)*8;
  require(TIFFSetField(t,TIFFTAG_IMAGEWIDTH,dim),"width");
  require(TIFFSetField(t,TIFFTAG_IMAGELENGTH,dim),"height");
  require(TIFFSetField(t,TIFFTAG_TILEWIDTH,tile),"tile width");
  require(TIFFSetField(t,TIFFTAG_TILELENGTH,tile),"tile height");
  require(TIFFSetField(t,TIFFTAG_SAMPLESPERPIXEL,3),"channels");
  require(TIFFSetField(t,TIFFTAG_BITSPERSAMPLE,bits),"bits");
  require(TIFFSetField(t,TIFFTAG_PLANARCONFIG,PLANARCONFIG_CONTIG),"planar");
  require(TIFFSetField(t,TIFFTAG_PHOTOMETRIC,PHOTOMETRIC_RGB),"photometric");
  require(TIFFSetField(t,TIFFTAG_COMPRESSION,COMPRESSION_LZW),"compression");
  require(TIFFSetField(t,TIFFTAG_SUBFILETYPE,l?FILETYPE_REDUCEDIMAGE:(tagged?FILETYPE_PAGE:0)),"type");
  require(TIFFSetField(t,TIFFTAG_XRESOLUTION,72.0),"x res");
  require(TIFFSetField(t,TIFFTAG_YRESOLUTION,72.0),"y res");
  require(TIFFSetField(t,TIFFTAG_RESOLUTIONUNIT,RESUNIT_INCH),"res unit");
  toff_t offsets[2]={0,0};
  if (sub && l==0) require(TIFFSetField(t,TIFFTAG_SUBIFD,2,offsets),"subifd");
  std::vector<T> pixels(tile*tile*3);
  for (unsigned y=0;y<dim;y+=tile) for (unsigned x=0;x<dim;x+=tile) {
    for(unsigned j=0;j<tile;j++) for(unsigned i=0;i<tile;i++) for(unsigned c=0;c<3;c++)
      pixels[(j*tile+i)*3+c]=static_cast<T>(sample(p,l,x+i,y+j,c,bits));
    require(TIFFWriteEncodedTile(t,TIFFComputeTile(t,x,y,0,0),pixels.data(),pixels.size()*sizeof(T))>=0,"write tile");
  }
  require(TIFFWriteDirectory(t),"write directory");
}
static void generate(const std::string& path,bool big,bool sub,bool tagged,unsigned start,unsigned planes,unsigned bits) {
  TIFF* t=TIFFOpen(path.c_str(),big?"w8":"w");
  require(t!=nullptr,"open writer");
  for(unsigned p=start;p<start+planes;p++) for(unsigned l=0;l<3;l++) {
    if(bits==8) write_level<uint8_t>(t,p,l,sub,tagged);
    else write_level<uint16_t>(t,p,l,sub,tagged);
  }
  TIFFClose(t);
}
static bool check(TPTImage& im,unsigned p,unsigned level,unsigned tile,unsigned bits) {
  try {
    auto t=im.getTile(p,90,2-level,-1,tile);
    unsigned n=(512u>>level)/64, x=(tile%n)*64, y=(tile/n)*64;
    if(t.width!=64 || t.height!=64 || t.channels!=3 || t.bpc!=bits ||
       t.dataLength!=64*64*3*(bits/8) || !t.data || !t.memoryManaged) return false;
    for(unsigned j=0;j<64;j++) for(unsigned i=0;i<64;i++) for(unsigned c=0;c<3;c++) {
      unsigned at=(j*64+i)*3+c;
      unsigned got=bits==8?static_cast<uint8_t*>(t.data)[at]:static_cast<uint16_t*>(t.data)[at];
      if(got!=sample(p,level,x+i,y+j,c,bits)) return false;
    }
    return true;
  } catch(const std::exception&) { return false; }
}
struct Result { unsigned checks=0, errors=0; };
static Result inspect(const std::string& path,unsigned planes,unsigned bits,bool sequence) {
  TPTImage im(path);
  if(sequence) im.setFileNamePattern("_");
  im.Initialise(); im.openImage();
  require(im.getNumResolutions()==3,"expected three resolutions");
  Result r;
  auto run=[&](TPTImage& image,unsigned p,unsigned l,unsigned tile) {
    ++r.checks; if(!check(image,p,l,tile,bits)) ++r.errors;
  };
  for(unsigned copy=0;copy<2;copy++) {
    TPTImage fresh(im);
    if(copy) fresh.openImage();
    TPTImage& image=copy?fresh:im;
    for(unsigned a=0;a<planes;a++) for(unsigned b=0;b<planes;b++)
      for(unsigned from=0;from<3;from++) for(unsigned to=0;to<3;to++) {
        unsigned n=(512u>>to)/64;
        run(image,a,from,0);
        run(image,b,to,n*n-1);
        run(image,b,to,0);
      }
    run(image,0,1,0);
    selections=0;
    for(unsigned n=0;n<8;n++) run(image,0,1,n);
    std::cout<<path<<" copy="<<copy<<" same-level selections="<<selections<<"\n";
    ++r.checks; if(selections!=0) ++r.errors;
  }
  std::cout<<path<<" checks="<<r.checks<<" errors="<<r.errors<<"\n";
  return r;
}
int main() {
  try {
    unsigned controls=0, tested=0, control_errors=0, sub_errors=0;
    for(unsigned bits:{8u,16u}) for(bool big:{false,true}) {
      std::string suffix=std::to_string(bits)+(big?"-big.tif":"-classic.tif");
      std::string normal="normal-"+suffix, sub="sub-"+suffix, stack="stack-"+suffix;
      generate(normal,big,false,false,0,1,bits);
      auto c=inspect(normal,1,bits,false);
      controls+=c.checks; control_errors+=c.errors;
      generate(sub,big,true,false,0,1,bits);
      auto a=inspect(sub,1,bits,false); tested+=a.checks; sub_errors+=a.errors;
      generate(stack,big,true,true,0,2,bits);
      auto b=inspect(stack,2,bits,false); tested+=b.checks; sub_errors+=b.errors;
    }
    generate("untagged.tif",false,true,false,0,2,8);
    auto u=inspect("untagged.tif",2,8,false); tested+=u.checks; sub_errors+=u.errors;
    generate("seq_000_090.tif",false,true,false,0,1,8);
    generate("seq_001_090.tif",false,true,false,1,1,8);
    auto s=inspect("seq",2,8,true); tested+=s.checks; sub_errors+=s.errors;
    std::cout<<"CONTROL checks="<<controls<<" errors="<<control_errors<<"\n"
             <<"SUBIFD checks="<<tested<<" errors="<<sub_errors<<"\n";
    return control_errors?2:sub_errors?1:0;
  } catch(const std::exception& e) {
    std::cerr<<"HARNESS ERROR: "<<e.what()<<"\n"; return 2;
  }
}
