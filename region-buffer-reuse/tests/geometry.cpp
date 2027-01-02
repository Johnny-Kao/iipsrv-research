#include "TileManager.h"
#include "TPTImage.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>
#include <climits>
#include <stdexcept>
Logger logfile;
using namespace std;
struct Rect {unsigned x,y,w,h;};
struct Grid: IIPImage {
 unsigned w,h,tw,th; int mode=0; vector<unsigned> trace;
 Grid(unsigned w,unsigned h,unsigned tw,unsigned th):IIPImage("synthetic-grid"),w(w),h(h),tw(tw),th(th){numResolutions=1;image_widths={w};image_heights={h};tile_widths={tw};tile_heights={th};timestamp=1;}
 static unsigned char value(uint64_t x,uint64_t y,int c){return (x*29+y*43+c*71+(x^y))%251;}
 RawTile getTile(int seq,int ang,unsigned res,int layers,unsigned n,ImageEncoding e) override {
  trace.push_back(n);unsigned nx=1+(w-1)/tw,tx=(n%nx)*tw,ty=(n/nx)*th;
  if(tx>=w||ty>=h)throw file_error("missing tile");
  unsigned ww=std::min(tw,w-tx),hh=std::min(th,h-ty); if(mode==1&&n==1)ww=1;
  RawTile t(n,res,seq,ang,ww,hh,mode==2&&n==1?1:3,8);t.filename=getImagePath();t.timestamp=timestamp;t.allocate();t.dataLength=t.capacity;
  for(unsigned y=0;y<hh;y++)for(unsigned x=0;x<ww;x++)for(int c=0;c<t.channels;c++)((unsigned char*)t.data)[(y*ww+x)*t.channels+c]=value(tx+x,ty+y,c);
  if(mode==3&&n==1)t.dataLength=3;
  if(mode==4&&n==1)throw file_error("decode error");
  return t;
 }
};
bool verify(Grid&g,Rect r){Cache cache(0);Compressor comp(75);TileManager tm(&cache,&g,&comp,&logfile,0);g.trace.clear();auto t=tm.getRegion(0,0,90,0,r.x,r.y,r.w,r.h);if(!t.valid()||t.channels!=3||t.bpc!=8||t.dataLength!=(uint64_t)r.w*r.h*3||t.capacity!=t.dataLength)return false;vector<unsigned> expected;unsigned nx=1+(g.w-1)/g.tw;for(unsigned y=r.y/g.th;y<=(r.y+r.h-1)/g.th;y++)for(unsigned x=r.x/g.tw;x<=(r.x+r.w-1)/g.tw;x++)expected.push_back(y*nx+x);if(g.trace!=expected)return false;for(unsigned y=0;y<r.h;y++)for(unsigned x=0;x<r.w;x++)for(int c=0;c<3;c++)if(((unsigned char*)t.data)[(y*r.w+x)*3+c]!=Grid::value((uint64_t)r.x+x,(uint64_t)r.y+y,c))return false;return true;}
int main(int argc,char**argv){
 bool candidate=argc>1;mt19937 rng(731);int total=0,pass=0;for(auto d:vector<Rect>{{519,517,96,64},{256,257,256,256},{17,15,64,32},{1,1,16,16},{1031,1009,48,80}}){Grid g(d.x,d.y,d.w,d.h);for(int k=0;k<300;k++){unsigned x=rng()%g.w,y=rng()%g.h;Rect r{x,y,(unsigned)(1+rng()%(g.w-x)),(unsigned)(1+rng()%(g.h-y))};pass+=verify(g,r);total++;}}
 printf("oracle random %d/%d\n",pass,total);assert(pass==total);
 Grid big(33554440,3,256,2);int lp=0;for(unsigned x:{16777215u,16777216u,16777471u,33554175u,33554176u})for(unsigned w:{1u,2u,17u}){bool p=verify(big,{x,0,w,2});lp+=p;printf("large x=%u w=%u oracle=%d\n",x,w,p);}printf("large %d/15\n",lp);if(candidate)assert(lp==15);
 if(candidate){Grid g(519,517,96,64);Cache cache(0);Compressor comp(75);TileManager tm(&cache,&g,&comp,&logfile,0);int n=0;for(auto r:vector<Rect>{{0,0,0,1},{0,0,1,0},{519,0,1,1},{0,517,1,1},{518,516,2,1},{UINT_MAX,0,2,1},{1,1,UINT_MAX,1}}){try{tm.getRegion(0,0,90,0,r.x,r.y,r.w,r.h);}catch(const file_error&){n++;}}for(int mode:{1,2,3,4}){g.mode=mode;try{tm.getRegion(0,0,90,0,95,0,5,10);}catch(const file_error&){n++;}}printf("invalid input/tile expected exception %d/11\n",n);assert(n==11);
 Grid huge(UINT_MAX,UINT_MAX,256,256);try{verify(huge,{0,0,UINT_MAX,UINT_MAX});assert(false);}catch(const file_error&){puts("tile index overflow rejected");}Grid alloc(100000,100000,256,256);try{verify(alloc,{0,0,100000,100000});assert(false);}catch(const file_error&){puts("region size overflow rejected");}
 }
}
