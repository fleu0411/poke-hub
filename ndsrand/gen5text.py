import struct
def parse(d):
    nsec,nent,secsize,unk,secoff=struct.unpack_from('<HHIII',d,0)
    base=secoff
    out=[]
    for i in range(nent):
        off,cnt,_=struct.unpack_from('<IHH',d,base+4+8*i)
        enc=list(struct.unpack_from('<%dH'%cnt,d,base+off))
        if not enc: out.append(''); continue
        key=enc[-1]^0xFFFF
        dec=[0]*cnt
        for j in range(cnt-1,-1,-1):
            dec[j]=enc[j]^key
            key=((key>>3)|(key<<13))&0xffff
        s=''
        for c in dec:
            if c==0xFFFF: break
            if c==0xFFFE: s+='\\n'; continue
            if c<0x20 or c>0xF000: s+='{%x}'%c; continue
            s+=chr(c)
        out.append(s)
    return out
