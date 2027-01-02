#include "TileManager.h"
#include "TPTImage.h"
#include <chrono>
#include <cstdio>
#include <cassert>
#include <vector>
#include <algorithm>
#include <ctime>
#include <sys/resource.h>
Logger logfile;
using namespace std;
using Clock=chrono::steady_clock;
static double cpu(){timespec ts;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&ts);return ts.tv_sec*1000.+ts.tv_nsec/1e6;}
static uint64_t digest(const RawTile&t){uint64_t h=1469598103934665603ull;for(unsigned i=0;i<t.dataLength;i++){h^=((const unsigned char*)t.data)[i];h*=1099511628211ull;}return h;}
struct R{unsigned x,y,w,h;};
int main(int argc,char**argv){
 int rep=argc>1?atoi(argv[1]):0;printf("bpc,ch,fmt,cache,workload,rep,ns,cpu_ns,rss_kib,hash,cache_n,cache_mb,sample\n");
 for(int b:{8,16,32})for(int c:{1,3})for(int f:{1,3}){
  if(f==3&&b!=32)continue;string p="fixtures/region-"+to_string(b)+"-"+to_string(c)+"-"+to_string(f)+".tif";TPTImage img(p);img.Initialise();img.openImage();JPEGCompressor comp(75);
  vector<vector<R>> sets={{{0,0,256,256}},{{12,13,64,64}},{{12,13,200,210}},{{200,200,300,300}},{{0,0,512,512}},{{0,0,256,512}},{{512,512,7,5}},{{0,0,519,517}}};
  vector<R> moving;for(unsigned i=0;i<12;i++)moving.push_back({i*13,i*17,300,300});sets.push_back(moving);
  for(int cache:{0,1,16})for(unsigned k=0;k<sets.size();k++){
   Cache tc(cache);TileManager tm(&tc,&img,&comp,&logfile,0);uint64_t hash=0,sample=0;
   for(auto a:sets[k]){RawTile t=tm.getRegion(0,0,90,0,a.x,a.y,a.w,a.h);assert(t.width==a.w&&t.height==a.h&&t.channels==(unsigned)c&&t.bpc==(unsigned)b&&t.filename.empty()&&t.timestamp==0&&t.tileNum==0&&t.hSequence==0&&t.vSequence==90&&t.memoryManaged&&t.compressionType==ImageEncoding::RAW&&t.quality==0&&t.capacity==t.dataLength&&t.dataLength==(uint64_t)a.w*a.h*c*b/8);uint64_t d=digest(t);hash=hash*1099511628211ull+d;((unsigned char*)t.data)[0]^=255;RawTile t2=tm.getRegion(0,0,90,0,a.x,a.y,a.w,a.h);assert(digest(t2)==d);}
   int runs=(k==7||k==4?12:k==8?3:60);auto st=Clock::now();double cp=cpu();
   for(int i=0;i<runs;i++)for(auto a:sets[k]){RawTile t=tm.getRegion(0,0,90,0,a.x,a.y,a.w,a.h);sample+=((unsigned char*)t.data)[i%t.dataLength];}
   double ct=(cpu()-cp)*1e6/(runs*sets[k].size());double ns=chrono::duration<double,nano>(Clock::now()-st).count()/(runs*sets[k].size());struct rusage u;getrusage(RUSAGE_SELF,&u);
   printf("%d,%d,%d,%d,%u,%d,%.0f,%.0f,%ld,%llu,%u,%.8f,%llu\n",b,c,f,cache,k,rep,ns,ct,u.ru_maxrss,(unsigned long long)hash,tc.getNumElements(),tc.getMemorySize(),(unsigned long long)sample);fflush(stdout);
  }
 }
}
