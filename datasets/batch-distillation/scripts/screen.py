import os, glob, sys, collections
import pandas as pd, numpy as np
R=sys.argv[1]
def secs(s):
    t=pd.to_timedelta(s.astype(str)); return t.dt.total_seconds()
rows=[]
for f in sorted(glob.glob(f"{R}/01_Timeseries_Sensors/Operation/*/*/*.csv")):
    rel=os.path.relpath(f,f"{R}/01_Timeseries_Sensors/Operation"); mix,op,fn=rel.split(os.sep); ex=fn[:-4]
    s=pd.read_csv(f); t=secs(s.Time); 
    if (t.diff()<0).any(): t=t+ (t.diff()<0).cumsum()*86400
    a=pd.read_csv(f"{R}/02_Timeseries_Actuators/Operation/{rel}")
    lab=pd.read_csv(f"{R}/00_Timeseries_Label_Anomaly_Metadata/Operation/{rel}")
    st=pd.read_csv(f"{R}/06_Tabular_Plant_Information/{mix}/{op}/{ex}/settings.csv",skipinitialspace=True)
    sd=dict(zip(st.Property.str.strip(),st.Value.astype(str).str.strip()))
    oplog=f"{R}/07_Tabular_Operation_Logs/{mix}/{op}/{fn}"; ol=pd.read_csv(oplog) if os.path.exists(oplog) else None
    gc=f"{R}/10_GC_Composition/tabular/{rel}"; g=pd.read_csv(gc) if os.path.exists(gc) else None
    nm=f"{R}/08_NMR_Composition/tabular/{rel}"; n=pd.read_csv(nm) if os.path.exists(nm) else None
    # actuator change events within ts
    act=a.drop(columns="Time"); disc=[c for c in act if c.startswith(("H","AV","TV","P3"))]
    nchg=int((act[disc].diff().abs()>1e-9).sum().sum())
    rows.append(dict(mix=mix.replace("batch_dist_",""),op=op[-3:],exp=ex,normal=ex.startswith("train"),
        dur_min=round((t.iloc[-1]-t.iloc[0])/60,1),n=len(s),dt_med=t.diff().median(),dt_max=t.diff().max(),
        anom_frac=round(lab.iloc[:,1].mean(),3),
        p=sd.get("operating_point_pressure"),rr=sd.get("operating_point_reflux_ratio_set"),q=sd.get("operating_point_heating_power_H701"),
        oplog_n=None if ol is None else len(ol),act_changes=nchg,
        gc_S=None if g is None else int((g.Type=="S").sum()),gc_K=None if g is None else int((g.Type=="K").sum()),
        nmr_n=None if n is None else len(n)))
d=pd.DataFrame(rows); pd.set_option("display.width",250); pd.set_option("display.max_rows",200)
d.to_csv("bd/screen_summary.csv",index=False)
print(d.groupby("mix").agg(runs=("exp","size"),normal=("normal","sum"),ops=("op","nunique"),dur_med=("dur_min","median"),
      oplog=("oplog_n",lambda x:x.notna().sum()),gc=("gc_K",lambda x:x.notna().sum()),nmr=("nmr_n",lambda x:x.notna().sum())))
print("total runs",len(d),"normal",d.normal.sum())
print(d[["dur_min","n","dt_med","dt_max","anom_frac","oplog_n","act_changes","gc_S","gc_K","nmr_n"]].describe().round(1))
print("settings combos:"); print(d.groupby(["mix","p","rr","q"]).size().to_string())
