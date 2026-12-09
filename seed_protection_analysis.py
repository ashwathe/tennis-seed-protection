# Usage: python seed_protection_analysis.py <path to tennis-sackmann-archive>
# Needs numpy, pandas, scipy. Writes results.json to the current folder. Runs in about 5 minutes.
import pandas as pd, numpy as np, glob, sys, json
from scipy.optimize import minimize
root=sys.argv[1]
SLAMS=['Australian Open','Roland Garros','Wimbledon','US Open']
GROUPS=['1-2','3-4','5-8','9-16','17-32','33+']
def grp(s): return 0 if s<=2 else 1 if s<=4 else 2 if s<=8 else 3 if s<=16 else 4 if s<=32 else 5
RO={'R128':0,'R64':1,'R32':2,'R16':3,'QF':4,'SF':5,'F':6}
def load(t):
    fs=sorted(glob.glob(f'{root}/{t}/{t}_matches_[12]*.csv'))
    d=pd.concat([pd.read_csv(f,low_memory=False) for f in fs],ignore_index=True)
    d['year']=d.tourney_date//10000
    return d.sort_values(['tourney_date','tourney_id','match_num'],kind='stable').reset_index(drop=True)
def elo(d):
    """pre-tournament overall and surface Elo, K = 250/(n+5)^0.4"""
    R,S,n,ns={}, {}, {}, {}
    out=np.zeros((len(d),4))
    cols=d[['winner_id','loser_id','surface','score']].to_numpy(object)
    for _,idx in d.groupby(['tourney_date','tourney_id'],sort=True).indices.items():
        for i in idx:
            w,l,s,_sc=cols[i]
            out[i]=[R.get(w,1500),R.get(l,1500),S.get((w,s),1500),S.get((l,s),1500)]
        for i in idx:
            w,l,s,sc=cols[i]
            if 'W/O' in str(sc): continue
            for D,N,a,b in ((R,n,w,l),(S,ns,(w,s),(l,s))):
                ra,rb=D.get(a,1500),D.get(b,1500)
                e=1/(1+10**((rb-ra)/400))
                D[a]=ra+250/(N.get(a,0)+5)**.4*(1-e)
                D[b]=rb-250/(N.get(b,0)+5)**.4*(1-e)
                N[a]=N.get(a,0)+1; N[b]=N.get(b,0)+1
    for j,c in enumerate(['we','le','wse','lse']): d[c]=out[:,j]
def fit(X,y):
    f=lambda b:(np.sum(np.logaddexp(0,X@b)-y*(X@b)), X.T@(1/(1+np.exp(-X@b))-y))
    return minimize(f,np.zeros(X.shape[1]),jac=True,method='BFGS').x
def draws(order,fmt,M,rng):
    """order: player indices sorted by ranking. returns M x 128 bracket"""
    out=np.empty((M,128),int)
    nseed={'none':0,'16':16,'32':32}[fmt]
    for m in range(M):
        br=np.full(128,-1)
        if nseed:
            br[0]=order[0]; br[127]=order[1]
            for lo,hi,size in ((2,4,32),(4,8,16),(8,16,8),(16,32,4)):
                if lo>=nseed: break
                # one open section of this size each; keep the end nearest the section edge
                starts=[k for k in range(0,128,size) if (br[k:k+size]<0).all()]
                assert len(starts)==hi-lo
                for p,k in zip(order[lo:hi],rng.permutation(starts)): br[k]=p
        free=np.where(br<0)[0]
        br[free]=rng.permutation(order[nseed:])
        out[m]=br
    return out
def solve(P,br):
    """exact reach probabilities for each bracket; returns M x 8 x 128 (by position)"""
    M=len(br); Q=P[br[:,:,None],br[:,None,:]]
    v=np.ones((M,128)); res=[v]
    for r in range(7):
        h=2**r; b=v.reshape(M,-1,2,h); new=np.empty_like(b)
        for k in range(b.shape[1]):
            a=slice(2*h*k,2*h*k+h); c=slice(2*h*k+h,2*h*k+2*h)
            new[:,k,0]=b[:,k,0]*np.einsum('mij,mj->mi',Q[:,a,c],b[:,k,1])
            new[:,k,1]=b[:,k,1]*np.einsum('mij,mj->mi',Q[:,c,a],b[:,k,0])
        v=new.reshape(M,128); res.append(v)
    return np.stack(res,1)

OUT={}
for tour in ['atp','wta']:
    d=load(tour); elo(d)
    g=d[(d.tourney_level=='G')&d.tourney_name.str.lower().isin([s.lower() for s in SLAMS])&d['round'].isin(RO)].copy()
    g['slam']=g.tourney_name.replace({'Us Open':'US Open'})
    o=OUT[tour]={}
    # ---- historical, by actual seed
    rows=[]
    for (y,s),e in g[(g.year>=2002)].groupby(['year','slam']):
        pl={}
        for r in e.itertuples():
            for pid,seed,won in ((r.winner_id,r.winner_seed,1),(r.loser_id,r.loser_seed,0)):
                sd=pd.to_numeric(seed,errors='coerce'); reach=RO[r.round]+won
                p=pl.setdefault(pid,[99,0]); 
                if sd==sd: p[0]=sd
                p[1]=max(p[1],reach)
        rows+=[(y,s,grp(sd),rc) for sd,rc in pl.values()]
    h=pd.DataFrame(rows,columns=['y','s','g','reach'])
    o['n_events']=int(h.groupby(['y','s']).ngroups)
    o['hist']={GROUPS[k]:{'n':len(x),**{nm:round(100*(x.reach>=lv).mean(),2) for nm,lv in (('R32',2),('R16',3),('QF',4),('SF',5),('F',6),('W',7))},'titles':int((x.reach==7).sum())} for k,x in h.groupby('g')}
    # ---- model
    m=g[~g.score.astype(str).str.contains('W/O')&(g.year>=2002)].copy()
    rng=np.random.default_rng(7)
    flip=rng.random(len(m))<.5; sg=np.where(flip,-1,1); y=(~flip).astype(float)
    wr=m.winner_rank.fillna(1500); lr=m.loser_rank.fillna(1500)
    F=np.c_[np.log(lr)-np.log(wr),(m['we']-m['le'])/400,(m.wse-m.lse)/400]*sg[:,None]
    tr=(m.year<=2018).values; te=~tr
    o['n_train'],o['n_test']=int(tr.sum()),int(te.sum())
    o['models']={}; betas={}
    for name,c in (('Rank only',[0]),('Rank + Elo',[0,1]),('Rank + Elo + surface Elo',[0,1,2])):
        b=fit(F[tr][:,c],y[tr]); p=1/(1+np.exp(-F[te][:,c]@b)); betas[name]=(c,b)
        o['models'][name]={'logloss':round(float(-np.mean(y[te]*np.log(p)+(1-y[te])*np.log(1-p))),4),'brier':round(float(np.mean((p-y[te])**2)),4),'acc':round(float(100*np.mean((p>.5)==y[te])),1),'beta':[round(float(v),3) for v in b]}
        if len(c)==3:
            fav=np.maximum(p,1-p); hit=np.where(p>.5,y[te],1-y[te]); bins=np.clip(((fav-.5)*10).astype(int),0,4)
            o['calib']=[{'pred':round(float(100*fav[bins==k].mean()),1),'obs':round(float(100*hit[bins==k].mean()),1),'n':int((bins==k).sum())} for k in range(5)]
    # ---- simulation, out-of-sample slams 2019+
    for name in ('Rank + Elo + surface Elo','Rank only'):
        c,b=betas[name]; ev=[]; rng=np.random.default_rng(1)
        M=10000 if len(c)==3 else 2000
        for (yr,s),e in g[g.year>=2019].groupby(['year','slam']):
            pl={}
            for r in e.itertuples():
                pl[r.winner_id]=(r.winner_rank,r.we,r.wse); pl[r.loser_id]=(r.loser_rank,r._asdict()['le'],r.lse)
            A=np.array([pl[k] for k in pl],float); assert len(A)==128
            A[:,0]=np.where(np.isnan(A[:,0]),1500,A[:,0])
            Z=np.c_[-np.log(A[:,0]),A[:,1]/400,A[:,2]/400][:,c]
            z=Z@b; P=1/(1+np.exp(-(z[:,None]-z[None,:])))
            order=np.argsort(A[:,0],kind='stable'); rank_of=np.empty(128,int); rank_of[order]=np.arange(128)
            res={}
            for fmt in ('32','16','none'):
                acc=np.zeros((8,128))
                for _ in range(M//500):
                    br=draws(order,fmt,500,rng); V=solve(P,br)
                    for lv in range(8):
                        acc[lv]+=np.bincount(br.ravel(),weights=V[:,lv].ravel(),minlength=128)
                acc/=M; assert abs(acc[7].sum()-1)<1e-9
                res[fmt]=acc[:,order]   # by ranking position
            ev.append(res)
        key='sim' if len(c)==3 else 'sim_rankonly'
        S={f:np.stack([e[f] for e in ev]) for f in ('32','16','none')}   # events x 8 x 128
        o['n_sim_events']=len(ev)
        slots=[range(0,2),range(2,4),range(4,8),range(8,16),range(16,32),range(32,128)]
        boot=np.random.default_rng(3).integers(0,len(ev),(5000,len(ev)))
        o[key]={}
        for k,sl in enumerate(slots):
            q={}
            for lvname,lv in (('W',7),('QF',4),('R16',3),('R32',2)):
                per={f:100*S[f][:,lv][:,list(sl)].mean(1) for f in S}
                q[lvname]={f:round(float(v.mean()),3) for f,v in per.items()}
                for a,bb in (('32','none'),('32','16'),('16','none')):
                    diff=per[a]-per[bb]; bs=diff[boot].mean(1)
                    q[lvname][f'{a}-{bb}']=[round(float(diff.mean()),3),round(float(np.percentile(bs,2.5)),3),round(float(np.percentile(bs,97.5)),3)]
            o[key][GROUPS[k]]=q
        print(tour,key,'done',flush=True)
    # natural experiment: players ranked 17-32 among entrants reaching R32, by era
    def era(a,b_):
        v=[]
        for _,e in g[(g.year>=a)&(g.year<=b_)].groupby(['year','slam']):
            rk={};rc={}
            for r in e.itertuples():
                for pid,k,won in ((r.winner_id,r.winner_rank,1),(r.loser_id,r.loser_rank,0)):
                    rk[pid]=k if k==k else 1500; rc[pid]=max(rc.get(pid,0),RO[r.round]+won)
            order=sorted(rk,key=rk.get)
            v+=[rc[p]>=2 for p in order[16:32]]
        return {'n':len(v),'R32':round(100*float(np.mean(v)),1)}
    o['era']={'1990-2000':era(1990,2000),'2002-2026':era(2002,2026)}
json.dump(OUT,open('results.json','w'),indent=1)
for t,o in OUT.items():
    print('=====',t,{k:v for k,v in o.items() if not k.startswith('sim')and k!='hist'})
    print(pd.DataFrame(o['hist']).T)
    for key in ('sim','sim_rankonly'):
        print(key)
        for g_,q in o[key].items(): print(g_,'W',q['W'],'\n     R32',q['R32'],'\n     R16',q['R16'])
