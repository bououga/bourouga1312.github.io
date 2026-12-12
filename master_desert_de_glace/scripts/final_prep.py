import numpy as np, soundfile as sf, json
from scipy import signal
from scipy.ndimage import uniform_filter1d, gaussian_filter1d
from essai_voix import *
from vocal import active_level
def ltas_n(a,sr,lo=200,hi=3000):
    mm=a.mean(1); nn=8192; f,t,Z=signal.stft(mm,sr,nperseg=nn,noverlap=nn//2); P=np.abs(Z)**2; e=10*np.log10(P.sum(0)+1e-20); P=P[:,e>e.max()-20].mean(1)
    L=np.array([10*np.log10(P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in FC]); off=L[(FC>=lo)&(FC<=hi)].mean(); return L-off,off
def bdb(L,lo,hi): s=(FC>=lo)&(FC<=hi); return 10*np.log10(np.sum(10**(L[s]/10)))
def octave_up(y,sr,src_band,out_band):
    b=signal.sosfiltfilt(signal.butter(4,src_band,'bp',fs=sr,output='sos'),y,axis=0)
    o=np.abs(b); o=o-uniform_filter1d(o,int(0.005*sr),axis=0)
    return signal.sosfiltfilt(signal.butter(4,(out_band[0],min(out_band[1],sr/2*0.98)),'bp',fs=sr,output='sos'),o,axis=0)
def enhance_inst(inst,sr,Lref,strength=0.55,cap=7.5):
    for src_b,out_b in [((1200,3000),(2500,6000)),((3500,8000),(7000,14000)),((8000,11000),(14000,19500))]:
        Ln,off=ltas_n(inst,sr); g=octave_up(inst,sr,src_b,out_b); raw_g=ltas_n(g,sr,200,3000)  # g normalisé avec son propre offset ; on recale via off
        Lg=raw_g[0]+raw_g[1]-off
        lo,hi=out_b; cur=bdb(Ln,lo,hi); tgt=bdb(Lref,lo,hi); want=cur+min(strength*(tgt-cur),cap)
        k=np.sqrt(max(10**(want/10)-10**(cur/10),0)/10**(bdb(Lg,lo,hi)/10)); inst=inst+k*g
        print(f"instru {lo}-{hi} Hz : {cur:.1f} -> {want:.1f} dB (réf {tgt:.1f}, écart {tgt-cur:.1f})")
    return inst
def ratio_profile(voc,ins,sr):
    mv=voc.mean(1); mi=ins.mean(1); nn=4096; f,t,Zv=signal.stft(mv,sr,nperseg=nn,noverlap=nn//2); _,_,Zi=signal.stft(mi,sr,nperseg=nn,noverlap=nn//2)
    Pv=np.abs(Zv)**2; Pi=np.abs(Zi)**2; e=10*np.log10(Pv.sum(0)+1e-20); act=e>e.max()-25; Pv=Pv[:,act].mean(1); Pi=Pi[:,act].mean(1)
    return np.array([10*np.log10((Pv[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20)/(Pi[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20)) for c in FC])
def prep(sr_expected=44100):
    v,sr=sf.read(W+'sep2/htdemucs/src/vocals.wav'); x,_=sf.read(W+'src.wav'); n=min(len(v),len(x)); v=v[:n]; x=x[:n]; inst=x-v
    rv,_=sf.read(W+'sep2/htdemucs/ref/vocals.wav'); rn,_=sf.read(W+'sep2/htdemucs/ref/no_vocals.wav'); m_=min(len(rv),len(rn)); rv=rv[:m_]; rn=rn[:m_]
    Lref,_=ltas_n(rn,sr); rr=ratio_profile(rv,rn,sr); r2=ratio_profile(v,inst,sr)
    inst_e=enhance_inst(inst.copy(),sr,Lref,strength=0.55,cap=7.5)
    # voix : correction du micro d'ordi (jusqu'à 3,5 kHz seulement), TLM 103 léger, de-esser
    d=np.array(json.load(open(W+'voc_diff.json'))); g=np.clip(0.35*d,-2.5,2.5); g[FC<180]=0; g[FC>3500]=0
    vc=eq_apply(v,sr,g); vt,gt=tlm103(vc,sr,0.3); v5=deess(vt,sr,3.0)
    # moulage : on rapproche le rapport voix/instru de celui de la référence, à 40 %, par des coupes seulement (max -3 dB)
    r_now=ratio_profile(v5,inst_e,sr); sm=lambda a: gaussian_filter1d(a,1.5,mode='nearest')
    cut=np.clip(0.4*(sm(rr)-sm(r_now)),-3.0,0.0); cut[FC<800]=0; cut[FC>16000]=cut[(FC<=16000)&(FC>12000)].mean()
    v5=eq_apply(v5,sr,cut); r5=ratio_profile(v5,inst_e,sr); print("coupes voix appliquées (dB) :",' '.join(f"{int(c)}:{x:+.1f}" for c,x in zip(FC,cut) if abs(x)>0.3))
    s_=(FC>=250)&(FC<=6300); h_=(FC>=5000)&(FC<=12500)
    for nm,r in [('v2',r2),('v5',r5),('référence',rr)]: print(f"rapport voix/instru {nm:9s}: 250 Hz-6,3 kHz {r[s_].mean():+5.1f} dB | 5-12,5 kHz {r[h_].mean():+5.1f} dB")
    return inst_e+v5, sr
if __name__=='__main__':
    mix,sr=prep(); pk=np.max(np.abs(mix)); print("pic %.2f dBFS"%(20*np.log10(pk))); sf.write(W+'pre_v5g.wav',mix.astype(np.float32),sr,subtype='FLOAT')
