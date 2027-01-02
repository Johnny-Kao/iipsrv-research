"""Apply the original region optimization with narrow contract hardening."""
import sys, subprocess
from pathlib import Path
tree = Path(sys.argv[1])
patch = Path(__file__).resolve().parent.parent / "patches/region-buffer-reuse.patch"
subprocess.run(["git","apply","--check",str(patch)],cwd=tree,check=True)
subprocess.run(["git","apply",str(patch)],cwd=tree,check=True)
def edit(path, replacements):
    p=tree/path
    s=p.read_text()
    for a,b in replacements:
        assert s.count(a)==1, (path,a)
        s=s.replace(a,b,1)
    p.write_text(s)

edit("src/TileManager.cc", [
    ("    (uint64_t)owned.dataLength == (uint64_t)width * height * region.channels * (region.bpc/8) ){",
     "    width && height && (uint64_t)width * height <= (UINT32_MAX - (region.bpc/8 - 1)) / (uint64_t)region.channels / (region.bpc/8) &&\n\t    (uint64_t)owned.dataLength == (uint64_t)width * height * region.channels * (region.bpc/8) ){"),
    ("\t  owned.data = NULL;\n\t  return region;",
     "\t  owned.data = NULL;\n\t  if( loglevel >= 5 ){\n\t    *logfile << \"TileManager getRegion :: Tile data is \" << rawtile.channels << \" channels, \"\n\t             << rawtile.bpc << \" bits per channel\" << endl;\n\t  }\n\t  return region;")
])
edit("src/Main.cc", [
    ("#include <csignal>","#include <csignal>\n#ifndef WIN32\n#include <atomic>\n#endif"),
    ("void IIPReloadCache( int signal )\n{\n  if( ic ) ic->clear();",
     """#ifndef WIN32
// The flag is acknowledged by the request thread, and cleared by the reload handler.
// atomic_flag is lock-free; the handler only records a pending request.
static std::atomic_flag cacheReloadAcknowledged = ATOMIC_FLAG_INIT;

void IIPReloadCache( int )
{
  cacheReloadAcknowledged.clear( std::memory_order_relaxed );
}

static void applyPendingCacheReload()
{
  if( cacheReloadAcknowledged.test_and_set( std::memory_order_relaxed ) ) return;

  if( ic ) ic->clear();"""),
    ("""    // No strsignal on Windows
#ifdef WIN32
    int sigstr = signal;
#else
    const char *sigstr = strsignal( signal );
#endif
    logfile << "Caught " << sigstr << " signal. Emptying internal caches" << endl << endl;
  }
}""",
     """    logfile << "Caught " << strsignal( SIGHUP ) << " signal. Emptying internal caches" << endl << endl;
  }
}
#endif"""),
    ("  signal( SIGHUP, IIPReloadCache );","  cacheReloadAcknowledged.test_and_set( std::memory_order_relaxed );\n  signal( SIGHUP, IIPReloadCache );"),
    ("    // Time each request\n", "    // Apply requested cache maintenance before processing the next image.\n#ifndef WIN32\n    applyPendingCacheReload();\n#endif\n\n    // Time each request\n"),
    ("    ///////// End of FCGI_ACCEPT while loop or while loop in debug mode //////////",
     "#ifndef WIN32\n    applyPendingCacheReload();\n#endif\n\n    ///////// End of FCGI_ACCEPT while loop or while loop in debug mode //////////")
])
