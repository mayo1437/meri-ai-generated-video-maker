#!/usr/bin/env python3
"""GeetaTalks sample audio: elder voice + composed score, semantic line timings."""
import json, subprocess, os
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve

SR=48000
LINES=[
 ("मन भागता है… तो क्या तुम हार गए?","Mann bhaagta hai... toh kya tum haar gaye?"),
 ("अर्जुन ने भी यही कहा था — मन चंचल है, इसे रोकना हवा को रोकने जैसा है।","Arjun ne bhi yahi kaha tha — mann chanchal hai, ise rokna hawa ko rokne jaisa hai."),
 ("असंशयं महाबाहो, मनो दुर्निग्रहं चलम्। अभ्यासेन तु कौन्तेय, वैराग्येण च गृह्यते॥","Abhyaas aur vairaagya se hi mann thaharta hai."),
 ("कृष्ण ने मन को दुश्मन नहीं कहा। उन्होंने दो रास्ते दिए — अभ्यास, और वैराग्य।","Krishna ne mann ko dushman nahi kaha. Unhone do raaste diye — abhyaas, aur vairaagya."),
 ("रोज़ थोड़ा लौटो। जो खींचे, उसे धीरे से छोड़ो।","Roz thoda lauto. Jo kheenche, use dheere se chhodo."),
 ("मन एक दिन में नहीं ठहरता। पर हर लौटना, एक जीत है।","Mann ek din mein nahi thaharta. Par har lautna, ek jeet hai."),
]
PAUSES=[0.7,0.9,1.0,0.7,0.9]  # after lines 1..5
START=0.4; TAIL=2.4
rng=np.random.default_rng(635)

def load_mp3(p):
    subprocess.run(['ffmpeg','-y','-v','error','-i',p,'-ar',str(SR),'-ac','1','/tmp/line.wav'],check=True)
    x,_=sf.read('/tmp/line.wav',dtype='float64')
    # trim near-silence edges, keep 60ms pad
    idx=np.where(np.abs(x)>0.004)[0]
    if len(idx): x=x[max(0,idx[0]-int(.06*SR)):idx[-1]+int(.08*SR)]
    return x

voice_lines=[load_mp3(f'audio/voice-{i+1}.mp3') for i in range(6)]
starts=[]; t=START
for i,x in enumerate(voice_lines):
    starts.append(t); t+=len(x)/SR
    if i<5: t+=PAUSES[i]
total=t+TAIL
N=int(total*SR)
voice=np.zeros((N,2)); score=np.zeros((N,2)); foley=np.zeros((N,2))
for s,x in zip(starts,voice_lines):
    i=int(s*SR); voice[i:i+len(x)]+=x[:,None]*[0.98,0.98]

# gentle voice chain: highpass + presence via one-pole shelves approximated in freq domain
def eq(x):
    X=np.fft.rfft(x,axis=0); f=np.fft.rfftfreq(len(x),1/SR)
    g=np.ones_like(f)
    g*= 1/(1+(65/np.maximum(f,1))**4)          # highpass
    g*= 1+0.35*np.exp(-((np.log2(np.maximum(f,20)/160))**2)/0.8)   # chest warmth
    g*= 1+0.18*np.exp(-((np.log2(np.maximum(f,20)/3200))**2)/0.7)  # clarity
    g*= 1-0.25/(1+(9000/np.maximum(f,1))**2)    # tame top, no dull lowpass
    return np.fft.irfft(X*g[:,None],n=len(x),axis=0)
voice=eq(voice)
# soft compression
env=np.abs(voice).max(axis=1); k=int(0.08*SR)
env=np.convolve(env,np.ones(k)/k,mode='same')
gain=np.minimum(1.0,(0.32/np.maximum(env,1e-6))**0.35)
voice*=gain[:,None]
# subtle room aura: generated stereo IR, wet low
ir_len=int(1.4*SR); tt=np.arange(ir_len)/SR
ir=np.stack([rng.standard_normal(ir_len)*np.exp(-tt*4.5),rng.standard_normal(ir_len)*np.exp(-tt*4.8)],axis=1)
ir=sosfilt(butter(2,[300,4500],btype='band',fs=SR,output='sos'),ir,axis=0); ir/=np.max(np.abs(ir))
wet=np.stack([fftconvolve(voice[:,0],ir[:,0])[:N],fftconvolve(voice[:,1],ir[:,1])[:N]],axis=1)
voice=voice+wet*0.10

# --- score ---
def add(buf,x,start,amp=1.0,pan=0.0):
    i=int(start*SR); j=min(N,i+len(x))
    if j<=i: return
    l=np.sqrt((1-pan)/2)*np.sqrt(2); r=np.sqrt((1+pan)/2)*np.sqrt(2)
    buf[i:j,0]+=x[:j-i]*amp*l; buf[i:j,1]+=x[:j-i]*amp*r

def pluck(freq,dur=2.2,bright=0.996):
    n=int(dur*SR); x=np.zeros(n); p=int(SR/freq)
    x[:p]=rng.standard_normal(p)*np.hanning(p)
    # Karplus-Strong
    for i in range(p,n):
        x[i]=bright*0.5*(x[i-p]+x[i-p+1 if i-p+1<n else i-p])
    x*=np.exp(-np.arange(n)/SR*1.1)
    return x/(np.max(np.abs(x))+1e-9)

def bansuri(freq,dur):
    tt=np.arange(int(dur*SR))/SR
    vib=1+0.004*np.sin(2*np.pi*5.2*tt)*np.minimum(1,tt*2)
    ph=2*np.pi*freq*np.cumsum(vib)/SR
    x=np.sin(ph)+0.28*np.sin(2*ph)+0.07*np.sin(3*ph)
    breath=sosfilt(butter(2,[1200,5000],btype='band',fs=SR,output='sos'),rng.standard_normal(len(tt)))
    x+=breath*0.05
    env=np.minimum(1,tt/0.18)*np.minimum(1,(dur-tt)/0.35); env=np.clip(env,0,1)**1.5
    return x*env*0.6

def bell(freq,dur=3.5):
    tt=np.arange(int(dur*SR))/SR; x=np.zeros_like(tt)
    for m,a,dec in [(1,1,1.6),(2.02,.55,2.4),(2.74,.32,3.2),(3.76,.18,4.5),(5.4,.08,6)]:
        x+=a*np.sin(2*np.pi*freq*m*tt)*np.exp(-tt*dec)
    return x*0.5

# tanpura drone D: Sa Pa Sa' Pa cycle, plucked, throughout, breathing amplitude
SA=146.83
cycle=[SA,SA*1.5,SA*2,SA*1.5]
ct=0.0; ci=0
while ct<total:
    swell=0.55+0.45*np.sin(np.pi*min(ct/total,1))**0.7
    add(score,pluck(cycle[ci%4],3.0),ct,0.16*swell,pan=-0.25 if ci%2 else 0.25)
    ct+=1.65; ci+=1
# low drone bed
tt=np.arange(N)/SR
drone=(np.sin(2*np.pi*SA/2*tt)+0.5*np.sin(2*np.pi*SA*tt)+0.22*np.sin(2*np.pi*SA*1.5*tt))
drone*= (0.5+0.5*np.sin(2*np.pi*0.05*tt))**2
score+=drone[:,None]*0.028

# bansuri phrases in gaps / under line tails (Yaman colour on D)
phrases=[(starts[0]-0.35,[293.66,370.0,440.0],0.9),
         (starts[2]-1.15,[440.0,554.37,587.33],1.0),   # into shloka
         (starts[3]-0.95,[587.33,493.88,440.0],0.95),
         (starts[5]-1.25,[370.0,440.0,587.33],1.05),
         (total-TAIL+0.15,[587.33,440.0,293.66],1.15)]
for st,notes,step in phrases:
    for k,f in enumerate(notes):
        add(score,bansuri(f,step*1.7),max(0,st+k*step*0.62),0.20,pan=0.12)
# plucked answers after key words
for st,f in [(starts[3]+4.6,440),(starts[3]+5.6,587.33),(starts[4]+0.2,370),(starts[5]+3.4,440),(total-1.6,293.66)]:
    add(score,pluck(f,2.6),st,0.20,pan=-0.15)
# bells: shloka reveal + ending
add(score,bell(587.33),starts[2]-0.55,0.35)
add(score,bell(293.66,4.5),total-TAIL+0.05,0.4)

# ambience: wind/waves early, calming; knife scrapes at transitions
noise=rng.standard_normal(N)
wind=sosfilt(butter(2,[180,900],btype='band',fs=SR,output='sos'),noise)
wind/=np.max(np.abs(wind))
calm=np.clip(1.15-tt/(total*0.85),0.12,1)**1.6
swell=0.6+0.4*np.sin(2*np.pi*0.11*tt+1.3*np.sin(2*np.pi*0.023*tt))
foley[:,0]+=wind*calm*swell*0.055; foley[:,1]+=np.roll(wind,1731)*calm*swell*0.055
def scrape(start,dur=0.7,amp=0.10):
    n=int(dur*SR); x=rng.standard_normal(n)
    x=sosfilt(butter(2,[700,3800],btype='band',fs=SR,output='sos'),x)
    env=np.sin(np.pi*np.arange(n)/n)**1.5
    # descending sweep feel via amplitude-modulated chirp mixed in
    x=x*env; x/=np.max(np.abs(x))+1e-9
    add(foley,x,start,amp,pan=-0.3); add(foley,x*0.8,start+0.05,amp*0.8,pan=0.3)
for s in starts[1:]: scrape(s-0.45,0.65,0.034)
scrape(total-TAIL-0.2,1.0,0.04)

# duck score+foley under voice (sidechain envelope, ~8-10 dB)
venv=np.abs(voice).max(axis=1); k=int(0.25*SR)
venv=np.convolve(venv,np.ones(k)/k,mode='same')
duck=1-0.62*np.clip(venv/0.16,0,1)
score*=duck[:,None]; foley*=(0.45+0.55*duck)[:,None]
# near-silence before shloka and final line (score only, keep breath of room)
for centre in [starts[2]-0.75,starts[5]-0.65]:
    i0,i1=int((centre-0.28)*SR),int((centre+0.28)*SR)
    ramp=np.ones(N); seg=np.sin(np.pi*np.arange(i1-i0)/(i1-i0))
    ramp[i0:i1]=1-0.88*seg; score*=ramp[:,None]

mix=voice*0.92+score+foley
# fade in/out
fi=int(0.25*SR); fo=int(1.6*SR)
mix[:fi]*=np.linspace(0,1,fi)[:,None]; mix[-fo:]*=(np.linspace(1,0,fo)**1.4)[:,None]
peak=np.max(np.abs(mix)); mix*=0.89/max(peak,0.89)
os.makedirs('audio',exist_ok=True)
sf.write('audio/mix_premaster.wav',mix,SR,subtype='PCM_24')
sf.write('audio/voice.wav',voice,SR,subtype='PCM_24')
timeline={"shloka":"6.35","chapter":6,"voice":"hi-IN-MadhurNeural pitch=-8Hz rate=-6%",
 "total_s":round(total,3),
 "lines":[{"i":i+1,"start":round(starts[i],3),"end":round(starts[i]+len(voice_lines[i])/SR,3),
           "devanagari":LINES[i][0],"caption":LINES[i][1]} for i in range(6)]}
json.dump(timeline,open('audio/timeline.json','w'),ensure_ascii=False,indent=2)
print(json.dumps(timeline,ensure_ascii=False,indent=2))
