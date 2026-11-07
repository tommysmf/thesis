import io, sys, zipfile, urllib.request
URL="https://zenodo.org/api/records/17395544/files/Batch_Distillation_Plant_M-202210.zip/content"
class HTTPFile(io.RawIOBase):
    def __init__(s,url):
        s.url=url; s.pos=0
        r=urllib.request.urlopen(urllib.request.Request(url,method="HEAD")); 
        s.url=r.url; s.size=int(r.headers["Content-Length"])
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.pos
    def seek(s,o,w=0):
        s.pos = o if w==0 else s.pos+o if w==1 else s.size+o; return s.pos
    def read(s,n=-1):
        if n<0: n=s.size-s.pos
        if n==0 or s.pos>=s.size: return b""
        end=min(s.pos+n,s.size)-1
        r=urllib.request.urlopen(urllib.request.Request(s.url,headers={"Range":f"bytes={s.pos}-{end}"}))
        b=r.read(); s.pos+=len(b); return b
    def readinto(s,b):
        d=s.read(len(b)); b[:len(d)]=d; return len(d)
def open_zip():
    return zipfile.ZipFile(io.BufferedReader(HTTPFile(URL),buffer_size=1<<20))
if __name__=="__main__":
    z=open_zip(); infos=z.infolist()
    with open("bd/listing.tsv","w",encoding="utf-8") as f:
        for i in infos: f.write(f"{i.filename}\t{i.file_size}\n")
    print(len(infos),"entries")
