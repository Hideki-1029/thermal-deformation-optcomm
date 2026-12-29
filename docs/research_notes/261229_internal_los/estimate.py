"""Run with Python, numpy, pandas and matplotlib. All inputs read-only."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

out = Path(__file__).resolve().parent
base = out.parents[2] / "results/femap_deformation"
src = base / "comparisons/pca_thermal_los/generated_bus"
nodes = pd.read_csv(src / "nodes.csv")
temps = pd.read_csv(src / "temperatures.csv")
rows, traces = [], []


def mounts(panel, xs, ys):
    n = nodes[nodes.submodel == "PANEL_"+panel]
    def point(x,y):
        w = (1-abs(n.x_m-x)/.1475).clip(lower=0)*(1-abs(n.y_m-y)/.15).clip(lower=0)
        assert np.isclose(w.sum(),1)
        return data[n.submodel+":"+n.node_id.astype(str)].values @ w.values
    return np.array([point(x,y) for y in ys for x in xs])


def lag(x,tau):
    # Piecewise constant input over each interval, output at its start
    z = x[0]
    for i in range(30):
        series = []
        for u,h in zip(x,dt):
            series.append(z)
            z = u+(z-u)*np.exp(-h/tau)
    assert abs(z-series[0]) < 1e-6
    return np.array(series)


def stats(x):
    return np.mean(x), np.ptp(x)/2, np.ptp(x), np.std(x)


for case in [4,5,9]:
    full = temps[temps.case==case]
    los = pd.read_csv(base/"generated"/full.case_id.iloc[0]/"los_angles.csv")
    assert len(full)==len(los)==301 and np.allclose(full.time_s,los.time_s)
    data = full.iloc[200:300]
    dt = np.diff(full.time_s.values[200:])
    t = data.time_s.values
    bus = los.far_field_los_angle_y_urad.values[200:300]
    bx = los.far_field_los_angle_x_urad.values[200:300]
    fig, axes = plt.subplots(2,2,figsize=(11,6),sharex=True)
    for mode,col in zip(["steady","switch"], axes.T):
        p = np.full(100,10.) if mode=="steady" else np.where(np.arange(100)<20,10.,2.)
        tr = dict(case=case,mode=mode,time_s=t,P_W=p,bus_y=bus,bus_x=bx)
        for name,panel,xs,ys,q,g,c in [
            ("L","MZ",[.245,.335],[.26,.35],p,.50,1929.6),
            ("S","PZ",[.275,.315],[.29,.32],np.full(100,1.5),.27,482.4)]:
            points = mounts(panel,xs,ys)
            for j,v in enumerate(points):
                tr[name+str(j)] = v
            mean = points.mean(0)
            diff = points[2:].mean(0)-points[:2].mean(0)
            tr[name+"base"],tr[name+"diff"] = mean,diff
            tr[name+"temp"] = lag(mean+q/g,c/g)
        for design,r,b,k,s in [("high",.025,.05,.1,.05),("mid",.15,.2,1.,.4),("low",.6,.5,5.,2.)]:
            dl = lag(b*tr["Ldiff"]+r*p,240)
            ds = lag(b*tr["Sdiff"]+r*1.5,120)
            l,s0 = tr["Ltemp"]-23.9,tr["Stemp"]-23.9
            rx = 2*23.76*20/40*dl+k*l
            st = 23.76*20/30*ds+s*s0
            txdiff = 23.76*10/60*dl+.5*k*l
            vals = dict(STT=st,bus=bus,RX=rx,TX_RX=txdiff,TX=rx+txdiff,
                        residual=rx-st,reverse=rx+st,gradient=dl,STTgradient=ds,
                        RXtilt=23.76*dl,RXshift=k*l,bus_x=bx)
            for key,v in vals.items():
                rows.append([case,mode,design,key,*stats(v)])
                tr[design+"_"+key]=v
            if design=="mid":
                for ax in col:
                    for key in ["bus","RX","STT","TX_RX"]:
                        v = vals[key]
                        ax.plot((t-t[0])/60,v-v.mean(),label=key)
                    ax.grid(alpha=.25)
                lim=max(np.ptp(rx),np.ptp(st),np.ptp(txdiff))*1.05
                col[1].set_ylim(-lim,lim)
                col[0].set_title(mode+" / mid (bus fixed)")
                col[1].set_xlabel("Minutes from orbit 3 start")
        traces.append(pd.DataFrame(tr))
    axes[0,0].legend(ncol=2,fontsize=8)
    axes[0,0].set_ylabel("AC [urad]")
    axes[1,0].set_ylabel("AC detail [urad]")
    fig.tight_layout()
    fig.savefig(out/f"case{case:02}.png",dpi=140)
    plt.close(fig)

a = pd.DataFrame(rows,columns="case mode design term DC amp pp rms".split())
a.to_csv(out/"stats.csv",index=False)
d = pd.concat(traces)
d.to_csv(out/"trace.csv",index=False)
print(a.query("case==4 and term in ['STT','bus','RX','TX_RX','residual','reverse','gradient','RXshift','bus_x']").round(3).to_string(index=False))
print(a.query("design=='mid' and term in ['bus','RX','bus_x'] and case!=4").round(3))
print(d.query("case==4 and mode=='steady'")[["Lbase","Ldiff","Ltemp","Sbase","Sdiff","Stemp"]].agg(["min","mean","max"]).round(3))

# PAT window and independent structural comparison
checks = []
for case in [4,5,9]:
    sub = d[(d.case==case)&(d["mode"]=="switch")]
    for design in ["high","mid","low"]:
        v = sub[design+"_residual"].values
        checks.append([case,design,v[:20].mean()-v[0],v[19]-v[0]])
pd.DataFrame(checks,columns=["case","design","on_mean_minus_start","last_on_minus_start"]).to_csv(out/"window.csv",index=False)
other = next((base/"internal_zy_c1").glob("27_*/los_angles.csv"))
print("C1 case27", stats(pd.read_csv(other).far_field_los_angle_y_urad.values[200:300]))
