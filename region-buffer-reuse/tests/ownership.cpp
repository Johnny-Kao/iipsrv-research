#include "TileManager.h"
#include "TPTImage.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
Logger logfile;
static bool same(const RawTile& a,const RawTile& b){return a.width==b.width&&a.height==b.height&&a.channels==b.channels&&a.bpc==b.bpc&&a.sampleType==b.sampleType&&a.dataLength==b.dataLength&&a.capacity==b.capacity&&a.filename==b.filename&&a.timestamp==b.timestamp&&a.tileNum==b.tileNum&&a.resolution==b.resolution&&a.hSequence==b.hSequence&&a.vSequence==b.vSequence&&a.quality==b.quality&&a.compressionType==b.compressionType&&a.memoryManaged&&b.memoryManaged&&memcmp(a.data,b.data,a.dataLength)==0;}
struct Rect{unsigned x,y,w,h;};
int main(){
 unsigned n=0;
 for(int b:{8,16,32})for(int c:{1,3})for(int f:{1,3}){
  if(f==3&&b!=32)continue;
  std::string path="fixtures/region-"+std::to_string(b)+"-"+std::to_string(c)+"-"+std::to_string(f)+".tif";
  TPTImage img(path);img.Initialise();img.openImage();JPEGCompressor comp(75);
  for(float cap:{0.f,0.01f,0.25f,1.f,16.f}){
   Cache ref(0),cache(cap);TileManager fresh(&ref,&img,&comp,&logfile,0),tm(&cache,&img,&comp,&logfile,0);
   for(auto r:std::vector<Rect>{{0,0,256,256},{12,13,64,64},{200,200,300,300},{0,0,256,512},{512,512,7,5},{0,0,519,517},{255,255,2,2}}){
    RawTile expected=fresh.getRegion(0,0,90,0,r.x,r.y,r.w,r.h);
    RawTile cold=tm.getRegion(0,0,90,0,r.x,r.y,r.w,r.h);assert(same(expected,cold));
    RawTile warm=tm.getRegion(0,0,90,0,r.x,r.y,r.w,r.h);assert(same(expected,warm));
    ((unsigned char*)warm.data)[0]^=255;
    RawTile after=tm.getRegion(0,0,90,0,r.x,r.y,r.w,r.h);assert(same(expected,after));
    for(int i=0;i<9;i++){RawTile t=tm.getTile(0,i,0,90,0,ImageEncoding::RAW);assert(t.valid());}
    assert(same(expected,cold)&&same(expected,after));
    cache.clear();assert(same(expected,cold)&&same(expected,after));
    ++n;
   }
  }
  // Make a stale cache entry, then request exactly the same tile again.
  Cache cache(16);TileManager tm(&cache,&img,&comp,&logfile,0);auto original=tm.getRegion(0,0,90,0,0,0,256,256);auto before=img.timestamp;
  img.timestamp=before+1;auto updated=tm.getRegion(0,0,90,0,0,0,256,256);assert(same(original,updated));
  RawTile* cached=cache.getTile(img.getImagePath(),0,0,0,90,ImageEncoding::RAW,0);assert(cached&&cached->timestamp==img.timestamp&&cached->data!=updated.data);
  auto independent=tm.getTile(0,0,0,90,0,ImageEncoding::RAW);assert(independent.data!=cached->data);((unsigned char*)independent.data)[0]^=255;assert(memcmp(cached->data,updated.data,updated.dataLength)==0);
  img.timestamp=before;
 }
 printf("ownership/mutation/eviction/clear: %u cases PASS; stale timestamp + independent tile copies: 8 PASS\n",n);
}
