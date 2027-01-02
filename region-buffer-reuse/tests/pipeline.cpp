#include "TileManager.h"
#include "TPTImage.h"
#include <chrono>
#include <cstdio>
#include <cassert>
#include <vector>
#include <ctime>
#include <sys/resource.h>
#include <cstdlib>
#include <new>
Logger logfile;
using namespace std;
using Clock=chrono::steady_clock;
static bool track=false;static unsigned long long alloc_count=0,alloc_bytes=0;
void* operator new[](size_t n){if(track){++alloc_count;alloc_bytes+=n;}void*p=malloc(n?n:1);if(!p)throw bad_alloc();return p;}
void operator delete[](void*p) noexcept {free(p);}
static double cpu(){timespec ts;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&ts);return ts.tv_sec*1000.+ts.tv_nsec/1e6;}
static uint64_t digest(const RawTile&t){uint64_t h=1469598103934665603ull;for(unsigned i=0;i<t.dataLength;i++){h^=((const unsigned char*)t.data)[i];h*=1099511628211ull;}return h;}
struct R{unsigned x,y,w,h;};
int main(int argc,char**argv){int rep=argc>1?atoi(argv[1]):0;printf("codec,cache,case,rep,wall_us,cpu_us,alloc_count,alloc_bytes,hash,cache_n,cache_mb,sample\n");TPTImage img("fixtures/region-8-3-1.tif");img.Initialise();img.openImage();
 vector<vector<R>> sets={{{0,0,256,256}},{{12,13,64,64}},{{12,13,200,210}},{{200,200,300,300}},{{0,0,512,512}},{{0,0,256,512}},{{512,512,7,5}},{{0,0,519,517}}};vector<R> moving;for(unsigned i=0;i<12;i++)moving.push_back({i*13,i*17,300,300});sets.push_back(moving);
 for(int codec:{0,1})for(int cache:{0,1,16})for(unsigned k=0;k<sets.size();k++){
  JPEGCompressor jpeg(75);WebPCompressor webp(75);Compressor*comp=codec?static_cast<Compressor*>(&webp):static_cast<Compressor*>(&jpeg);Cache tc(cache);TileManager tm(&tc,&img,comp,&logfile,0);uint64_t hash=0,sample=0;
  // Warm up exactly the same requests and hash complete encoded outputs. Count only allocations in getRegion, not encoder or harness.
  for(auto a:sets[k]){RawTile warm=tm.getRegion(0,0,90,0,a.x,a.y,a.w,a.h);}
  alloc_count=alloc_bytes=0;for(auto a:sets[k]){track=true;RawTile t=tm.getRegion(0,0,90,0,a.x,a.y,a.w,a.h);track=false;comp->Compress(t);assert(t.compressionType==comp->getImageEncoding()&&t.dataLength);hash=hash*1099511628211ull+digest(t);}
  int runs=(k==7||k==4?8:k==8?2:20);auto st=Clock::now();double cp=cpu();for(int i=0;i<runs;i++)for(auto a:sets[k]){RawTile t=tm.getRegion(0,0,90,0,a.x,a.y,a.w,a.h);comp->Compress(t);sample+=((unsigned char*)t.data)[i%t.dataLength];}
  double ct=(cpu()-cp)*1000/(runs*sets[k].size());double us=chrono::duration<double,micro>(Clock::now()-st).count()/(runs*sets[k].size());printf("%d,%d,%u,%d,%.2f,%.2f,%llu,%llu,%llu,%u,%.8f,%llu\n",codec,cache,k,rep,us,ct,alloc_count,alloc_bytes,(unsigned long long)hash,tc.getNumElements(),tc.getMemorySize(),(unsigned long long)sample);fflush(stdout);
 }
 // Prove stale entries are not returned, LRU evictions still work, returned public tile owns independent data.
 JPEGCompressor comp(75);Cache tc(1);TileManager tm(&tc,&img,&comp,&logfile,0);auto original=tm.getTile(0,0,0,90,0,ImageEncoding::RAW);auto d=digest(original);auto old=img.timestamp;img.timestamp=old+1;
 auto r=tm.getRegion(0,0,90,0,0,0,256,256);assert(digest(r)==d);auto cached=tc.getTile(img.getImagePath(),0,0,0,90,ImageEncoding::RAW,0);assert(cached&&cached->timestamp==old+1);auto independent=tm.getTile(0,0,0,90,0,ImageEncoding::RAW);assert(independent.data!=cached->data);((unsigned char*)independent.data)[0]^=255;assert(digest(*cached)==d);for(unsigned i=1;i<9;i++)tm.getTile(0,i,0,90,0,ImageEncoding::RAW);assert(digest(original)==d);img.timestamp=old;
}
