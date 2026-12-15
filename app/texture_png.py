"""Lossless Motion PNGs. Preserve RGBA on decode, including hidden colors."""
import io
import struct
import zlib
from PIL import Image


def _chunk(kind, data):
    return (struct.pack('>I',len(data))+kind+data+
            struct.pack('>I',zlib.crc32(data,zlib.crc32(kind))))


def _unfiltered(rgba):
    # Sparse sprites often compress better without PNG prediction. Stream rows
    # in blocks to avoid allocating a second full raw image.
    compressor=zlib.compressobj(9)
    parts=[]
    stride=rgba.width*4
    for top in range(0,rgba.height,64):
        block=rgba.crop((0,top,rgba.width,min(top+64,rgba.height)))
        rows=memoryview(block.tobytes())
        for i in range(0,len(rows),stride):
            parts.append(compressor.compress(b'\0'))
            parts.append(compressor.compress(rows[i:i+stride]))
    parts.append(compressor.flush())
    header=struct.pack('>IIBBBBB',rgba.width,rgba.height,8,6,0,0,0)
    return (b'\x89PNG\r\n\x1a\n'+_chunk(b'IHDR',header)+
            _chunk(b'IDAT',b''.join(parts))+_chunk(b'IEND',b''))


def encode(rgba):
    alpha=rgba.getchannel('A').histogram()
    opaque=alpha[255]==rgba.width*rgba.height
    image=rgba.convert('RGB') if opaque else rgba
    def png(im,strategy):
        out=io.BytesIO()
        im.save(out,format='PNG',compress_level=9,compress_type=strategy)
        return out.getvalue()
    best=png(image,zlib.Z_FILTERED)
    if alpha[0] > rgba.width*rgba.height//3:
        best=min(best,_unfiltered(rgba),key=len)
    if opaque:
        best=min(best,png(image,zlib.Z_RLE),key=len)
        if image.getcolors(256) is not None:
            palette=image.convert('P',palette=Image.Palette.ADAPTIVE,dither=Image.Dither.NONE)
            if palette.convert('RGB').tobytes()==image.tobytes():
                best=min(best,png(palette,zlib.Z_FILTERED),key=len)
    return best
