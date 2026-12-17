"""Constrained reader for the pinned dataset's flat, required or optional UTF-8 text pages."""
import struct
import zstandard

def header(data,start=0):
    # Parquet page headers use the compact Thrift protocol.
    pos=start
    def varint():
        nonlocal pos
        num=0
        for shift in range(0,70,7):
            b=data[pos];pos+=1
            num|=(b&127)<<shift
            if b<128:return num
        raise ValueError('oversized varint')
    def integer():
        v=varint()
        return (v>>1)^-(v&1)
    def fields(depth=0):
        nonlocal pos
        if depth>5:raise ValueError('unexpected depth')
        out={};key=0
        while pos-start<65536:
            b=data[pos];pos+=1
            if not b:return out
            key=key+(b>>4) if b>>4 else integer()
            tag=b&15
            if tag in (1,2):out[key]=tag==1
            elif tag in (4,5,6):out[key]=integer()
            elif tag==12:out[key]=fields(depth+1)
            elif tag==8:
                size=varint()
                pos+=size
            else:raise ValueError('unsupported field')
        raise ValueError('unexpected header')
    obj=fields()
    return obj,pos


def _codes(buf,count):
    width=buf[0];pos=1;values=[]
    if not 0<=width<=16:raise ValueError('Invalid bit width')
    while len(values)<count:
        n=shift=0
        while True:
            b=buf[pos];pos+=1
            n|=(b&127)<<shift
            if b<128:break
            shift+=7
            if shift>28:raise ValueError('Invalid RLE')
        if n<2 or n>count*2+16:raise ValueError('Invalid run length')
        if n&1:
            for _ in range(n>>1):
                v=int.from_bytes(buf[pos:pos+width],'little');pos+=width
                for k in range(8):values.append((v>>(width*k))&((1<<width)-1))
        else:
            size=(width+7)//8
            values.extend([int.from_bytes(buf[pos:pos+size],'little')]*(n>>1))
            pos+=size
    if pos!=len(buf):raise ValueError('Unexpected code length')
    return values[:count]

def decode(data,count):
    """Decode only checksum-verified, flat V1 full_text pages of this revision."""
    if not 0<count<=1024:raise ValueError('Unexpected count')
    def frame(start):
        obj,p=header(data,start)
        if not 0<obj[2]<=160*1024*1024:raise ValueError('Unexpected frame size')
        end=p+obj[3]
        src=memoryview(data)[p:end]
        if zstandard.frame_content_size(src)>160*1024*1024:raise ValueError('Oversized')
        raw=zstandard.ZstdDecompressor().decompress(src,max_output_size=obj[2])
        if len(raw)!=obj[2]:raise ValueError('Truncated page')
        return obj,end,memoryview(raw)
    def plain(buf,n):
        items=[];pos=0
        for _ in range(n):
            size=struct.unpack_from('<I',buf,pos)[0];pos+=4
            items.append(buf[pos:pos+size]);pos+=size
        if pos!=len(buf):raise ValueError('Invalid value length')
        return items
    h,end,buf=frame(0)
    dictionary=None
    if h[1]==2:
        dictionary=plain(buf,h[7][1])
        h,end,buf=frame(end)
    if end!=len(data) or h[1]!=0 or h[5][1]!=count or h[5].get(5,{}).get(3,0):raise ValueError('Unexpected page')
    payload=buf[4+struct.unpack_from('<I',buf)[0]:]
    if h[5][2]==8 and dictionary:
        return [dictionary[i] for i in _codes(payload,count)]
    if h[5][2]!=0:raise ValueError('Unknown encoding')
    return plain(payload,count)
