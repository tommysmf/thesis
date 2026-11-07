import os, threading, queue, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rzip import open_zip
keep=('00_','01_','02_','04_','05_','06_','07_','08_','10_')
z0=open_zip()
todo=[i for i in z0.infolist() if not i.is_dir() and i.filename.endswith(('.csv','.yaml'))
      and (i.filename.count('/')==1 or i.filename.split('/')[1].startswith(keep))]
print(len(todo), round(sum(i.compress_size for i in todo)/1e6),'MB compressed', flush=True)
q=queue.Queue(); [q.put(i) for i in todo]
def work():
    z=open_zip()
    while True:
        try: i=q.get_nowait()
        except queue.Empty: return
        out=os.path.join('bd',i.filename)
        if os.path.exists(out) and os.path.getsize(out)==i.file_size: continue
        os.makedirs(os.path.dirname(out),exist_ok=True)
        for t in range(6):
            try:
                with z.open(i) as src, open(out,'wb') as dst: dst.write(src.read()); break
            except Exception as e: import time; time.sleep(20*(t+1))
ts=[threading.Thread(target=work) for _ in range(3)]; [t.start() for t in ts]; [t.join() for t in ts]
print('done')
