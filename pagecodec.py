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

