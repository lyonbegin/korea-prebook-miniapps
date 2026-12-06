"""Read-only DEX metadata/call-group audit. Never exports private code or strings."""
import collections, hashlib, io, json, pathlib, re, struct, sys, zipfile
U16=lambda b,o:struct.unpack_from('<H',b,o)[0]
U32=lambda b,o:struct.unpack_from('<I',b,o)[0]
def uleb(b,o):
    r=0
    for i in range(5):
        x=b[o];o+=1;r|=(x&127)<<(7*i)
        if x<128:return r,o
    raise ValueError('invalid uleb')
WIDTH=[1]*256
for k in [2,5,8,0x13,0x15,0x16,0x19,0x1a,0x1c,0x1f,0x20,0x22,0x23,0x29,0xfe,0xff]:WIDTH[k]=2
for k in [3,6,9,0x14,0x17,0x1b,0x24,0x25,0x26,0x2a,0x2b,0x2c,0xfc,0xfd]:WIDTH[k]=3
WIDTH[0x18]=5
for a,z,w in [(0x2d,0x3d,2),(0x44,0x6d,2),(0x6e,0x72,3),(0x74,0x78,3),(0x90,0xaf,2),(0xd0,0xe2,2),(0xfa,0xfb,4)]:
    for k in range(a,z+1):WIDTH[k]=w
def group(s):
    s=s.lstrip('L').replace('/','.')
    if s.startswith('com.airbnb.android.feat.'):return '.'.join(s.split('.')[:5])
    if s.startswith('com.airbnb.'):return '.'.join(s.split('.')[:4])
    return '.'.join(s.split('.')[:3])
def scan(b,counts,edges,groups):
    if b[:4]!=b'dex\n':raise ValueError('not a DEX')
    ns,so,nt,to,np,po,nf,fo,nm,mo,nc,co=struct.unpack_from('<12I',b,56)
    strings=[]
    for i in range(ns):
        o=U32(b,so+4*i);_,o=uleb(b,o);strings.append(b[o:b.index(0,o)].decode('utf-8','replace'))
    types=[strings[U32(b,to+4*i)] for i in range(nt)]
    owners=[group(types[U16(b,mo+8*i)]) for i in range(nm)]
    counts.update({'dex':1,'classes':nc,'method_refs':nm,'field_refs':nf})
    for i in range(nc):
        o=co+32*i;g=group(types[U32(b,o)]);groups[g]+=1;p=U32(b,o+24)
        if not p:continue
        sizes=[]
        for j in range(4):v,p=uleb(b,p);sizes.append(v)
        for j in range(sizes[0]+sizes[1]):
            _,p=uleb(b,p);_,p=uleb(b,p)
        for j in range(sizes[2]+sizes[3]):
            _,p=uleb(b,p);_,p=uleb(b,p);code,p=uleb(b,p);counts['defined_methods']+=1
            if not code:continue
            counts['code_methods']+=1
            n=U32(b,code+12);off=code+16;ins=memoryview(b)[off:off+n*2].cast('H');q=0
            while q<n:
                word=ins[q];op=word&255
                if word==0x100:
                    w=4+2*ins[q+1]
                elif word==0x200:
                    w=2+4*ins[q+1]
                elif word==0x300:
                    w=4+(ins[q+1]*(ins[q+2]|ins[q+3]<<16)+1)//2
                else:w=WIDTH[op]
                if q+w>n:counts['invalid_code_items']+=1;break
                if 0x6e<=op<=0x72 or 0x74<=op<=0x78 or op in (0xfa,0xfb):
                    m=ins[q+1]
                    if m<nm:
                        counts['invoke_sites']+=1
                        if g!=owners[m]:edges[g,owners[m]]+=1
                    else:counts['invalid_method_index']+=1
                elif op in (0xfc,0xfd):counts['dynamic_invoke_sites']+=1
                q+=w
def main():
    seen=set();out=[]
    for p in sorted(pathlib.Path(sys.argv[1]).iterdir()):
        if p.suffix not in ('.apk','.xapk'):continue
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        if h in seen:continue
        seen.add(h);c=collections.Counter();e=collections.Counter();g=collections.Counter()
        with zipfile.ZipFile(p) as z:
            if p.suffix=='.xapk':
                names=[n for n in z.namelist() if n.endswith('.apk')]
                # scan all split archives; ABI resources contain no DEX
                sources=[(n,zipfile.ZipFile(io.BytesIO(z.read(n)))) for n in names]
            else:sources=[(p.name,z)]
            for name,a in sources:
                for n in a.namelist():
                    if re.fullmatch(r'classes\d*\.dex',n):scan(a.read(n),c,e,g)
                if a is not z:a.close()
        item={'file':p.name,'sha256':h,'counts':dict(c),'groups':g.most_common(80),'cross_group_calls':[(a,b,n) for (a,b),n in e.most_common(100)]}
        out.append(item);print(p.name,dict(c),flush=True)
        pathlib.Path(sys.argv[2]).write_text(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
