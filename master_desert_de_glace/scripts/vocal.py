import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d
db=lambda g:10**(g/20)

def peq(y,sr,f0,gain,Q):
    A=db(gain/2); w0=2*np.pi*f0/sr; al=np.sin(w0)/(2*Q)
    b=np.array([1+al*A,-2*np.cos(w0),1-al*A]); a=np.array([1+al/A,-2*np.cos(w0),1-al/A])
    return signal.lfilter(b/a[0],a/a[0],y,axis=0)
def shelf_hi(y,sr,f0,gain,Q=0.707):
    A=db(gain/2); w0=2*np.pi*f0/sr; al=np.sin(w0)/(2*Q); c=np.cos(w0); s=2*np.sqrt(A)*al
    b=[A*((A+1)+(A-1)*c+s),-2*A*((A-1)+(A+1)*c),A*((A+1)+(A-1)*c-s)]; a=[(A+1)-(A-1)*c+s,2*((A-1)-(A+1)*c),(A+1)-(A-1)*c-s]
    return signal.lfilter(np.array(b)/a[0],np.array(a)/a[0],y,axis=0)
def gr_curve(key,sr,thr,ratio,att,rel,knee=6):
    a1=np.exp(-1/(att*sr)); r1=np.exp(-1/(rel*sr))
    env=np.sqrt(np.maximum(signal.lfilter([1-r1],[1,-r1],key**2),1e-12)); o=20*np.log10(env)-thr
    gr=np.where(o<=-knee/2,0,np.where(o>=knee/2,o*(1-1/ratio),(1-1/ratio)*(o+knee/2)**2/(2*knee)))
    return signal.lfilter([1-a1],[1,-a1],gr)
def active_level(v,sr):
    """niveau RMS de la voix sur ses passages actifs (fenêtres 400 ms à moins de 25 dB du max)"""
    m=v.mean(1) if v.ndim>1 else v; e=np.sqrt(np.maximum(uniform_filter1d(m**2,int(0.4*sr)),1e-14))
    edb=20*np.log10(e); act=edb>edb.max()-25; return 20*np.log10(np.sqrt(np.mean(m[act]**2))), act
def pth(key,sr,act,p):
    e=np.sqrt(np.maximum(uniform_filter1d(key**2,int(0.05*sr)),1e-14)); return 20*np.log10(np.percentile(e[act],p))

def vocal_chain(v,sr,verbose=True):
    v=signal.sosfiltfilt(signal.butter(3,80,'hp',fs=sr,output='sos'),v,axis=0)   # nettoyage grave
    # EQ d'appariement voix -> voix de référence (FIR phase minimale)
    import json, os
    FCv=1000*2**(np.arange(-12,14)/3); d=np.array(json.load(open(os.path.join(os.path.dirname(__file__),'voc_diff.json'))))
    g=np.clip(0.7*d,-5,6); g[FCv<180]=0; g[FCv>14000]=0
    g=np.convolve(np.pad(g,1,mode='edge'),[0.25,0.5,0.25],'valid')
    fr=np.concatenate([[0],FCv[FCv<sr/2],[sr/2]]); gn=np.concatenate([[0],g[FCv<sr/2],[0]])
    fir=signal.firwin2(8191,fr/(sr/2),db(gn)); fm=signal.minimum_phase(fir,method='homomorphic',n_fft=2**18,half=False)
    v=signal.fftconvolve(v,fm[:,None],mode='full')[:len(v)]
    if verbose: print("EQ voix :",' '.join(f"{int(c)}:{x:+.1f}" for c,x in zip(FCv,g) if abs(x)>0.5))
    _,act=active_level(v,sr); key=np.max(np.abs(v),1)
    g1=gr_curve(key,sr,pth(key,sr,act,65),4.0,0.003,0.06); v=v*db(-g1)[:,None]          # contrôle des crêtes
    key=np.max(np.abs(v),1)
    g2=gr_curve(key,sr,pth(key,sr,act,25),3.0,0.015,0.15); v=v*db(-g2)[:,None]          # densité
    # saturation parallèle (harmoniques 200 Hz-4 kHz) : puissance perçue
    bp=signal.sosfiltfilt(signal.butter(2,[200,4000],'bp',fs=sr,output='sos'),v,axis=0)
    a=np.percentile(np.abs(bp),99.5)+1e-9; sat=np.tanh(2.5*bp/a)*a/2.5
    v=v+0.35*(sat-bp*0.4)
    # de-esser 5-9 kHz
    sb=signal.sosfiltfilt(signal.butter(2,[5000,9000],'bp',fs=sr,output='sos'),v,axis=0); k=np.max(np.abs(sb),1)
    gd=gr_curve(k,sr,pth(k,sr,act,90),4.0,0.001,0.05); v=v+sb*(db(-gd)[:,None]-1)
    if verbose: print(f"voix : comp1 GR p95 {np.percentile(g1[act],95):.1f} dB, comp2 p95 {np.percentile(g2[act],95):.1f} dB, de-ess max {gd.max():.1f} dB")
    return v
