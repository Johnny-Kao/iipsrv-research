"""Derive independent experiments from the unchanged combined patch."""
import sys, subprocess
from pathlib import Path
tree = Path(sys.argv[1])
variant = sys.argv[2]
patch = Path(__file__).resolve().parent.parent / 'patches/region-buffer-reuse.patch'
source = tree / 'src/TileManager.cc'
block = "\t// Reuse an owned tile when it is exactly the requested region.\n\t// Keep the region metadata, and never transfer a cached buffer.\n\tif( !cached && endx-startx == 1 && endy-starty == 1 && !xoffset && !yoffset &&\n\t    width == owned.width && height == owned.height && owned.data && owned.memoryManaged &&\n\t    owned.compressionType == ImageEncoding::RAW && owned.channels > 0 &&\n\t    owned.bpc == region.bpc && (region.bpc == 8 || region.bpc == 16 || region.bpc == 32) &&\n\t    owned.dataLength == owned.capacity &&\n\t    (uint64_t)owned.dataLength == (uint64_t)width * height * region.channels * (region.bpc/8) ){\n\t  region.data = owned.data;\n\t  region.dataLength = region.capacity = owned.dataLength;\n\t  owned.data = NULL;\n\t  return region;\n\t}\n\n"
owned_only = "\t// Reuse an owned tile when it is exactly the requested region.\n\t// Keep the region metadata, and never transfer a cached buffer.\n\tif( endx-startx == 1 && endy-starty == 1 && !xoffset && !yoffset &&\n\t    width == rawtile.width && height == rawtile.height && rawtile.data && rawtile.memoryManaged &&\n\t    rawtile.compressionType == ImageEncoding::RAW && rawtile.channels > 0 &&\n\t    rawtile.bpc == region.bpc && (region.bpc == 8 || region.bpc == 16 || region.bpc == 32) &&\n\t    rawtile.dataLength == rawtile.capacity &&\n\t    width && height && (uint64_t)width * height <= UINT32_MAX / (uint64_t)region.channels / (region.bpc/8) &&\n\t    (uint64_t)rawtile.dataLength == (uint64_t)width * height * region.channels * (region.bpc/8) ){\n\t  region.data = rawtile.data;\n\t  region.dataLength = region.capacity = rawtile.dataLength;\n\t  rawtile.data = NULL;\n\t  if( loglevel >= 5 ){\n\t    *logfile << \"TileManager getRegion :: Tile data is \" << rawtile.channels << \" channels, \"\n\t             << rawtile.bpc << \" bits per channel\" << endl;\n\t  }\n\t  return region;\n\t}\n\n"
def replace_once(content, before, after):
    assert content.count(before) == 1, repr(before)
    return content.replace(before, after, 1)
if variant in ('A-only', 'A-plus-B'):
    subprocess.run(['git','apply','--check',str(patch)],cwd=tree,check=True)
    subprocess.run(['git','apply',str(patch)],cwd=tree,check=True)
    if variant == 'A-only':
        source.write_text(replace_once(source.read_text(),block,''))
elif variant == 'B-only':
    marker = '\t// Allocate appropriate storage for our output\n'
    source.write_text(replace_once(source.read_text(),marker,owned_only+marker))
else:
    raise ValueError(variant)
