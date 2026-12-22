"""Original soundtrack, synthesised here: pad, riser, impact with splash, shimmer. 10 s, 48 kHz stereo."""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile
SR, D, HIT = 48000, 10.0, 68/24
n = int(SR*D); t = np.arange(n)/SR; rng = np.random.default_rng(7)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), x)
def st(x, d=0): return np.stack([x, np.roll(x, d)], 1)
mix = np.zeros((n, 2))
# pad: A minor add9 before the hit, F major 7 after it
def chord(fs, a, b, fade):
    e = np.clip((t-a)/fade, 0, 1)*np.clip((b-t)/fade, 0, 1); out = np.zeros((n, 2))
    for i, f in enumerate(fs):
        for k, d in ((0, -.4), (1, .4)):
            out[:, k] += (np.sin(2*np.pi*(f+d)*t+i) + .3*np.sin(4*np.pi*(f+d)*t)*np.sin(.7*t+i)**2)/(1+.35*i)
    return out*e[:, None]
mix += .055*chord([55, 110, 164.8, 246.9, 261.6], 0, HIT+.6, .9)
mix += .060*chord([43.65, 87.3, 174.6, 261.6, 329.6, 440], HIT-.1, D, 1.2)
# riser into silence just before contact
u = np.clip(t/HIT, 0, 1); r = u**5*(t < HIT-.03)
mix += .20*r[:, None]*np.stack([bp(rng.normal(size=n), 400, 5000), bp(rng.normal(size=n), 400, 5000)], 1)
# impact: falling sub plus a slow, low splash to match slow motion
h = np.clip(t-HIT, 0, None); on = t >= HIT
mix += .75*st(on*np.sin(2*np.pi*(38*h+22*(1-np.exp(-9*h))))*np.exp(-2.2*h))
for lo, hi, g, dec, att in ((90, 500, .9, 1.6, .02), (500, 2500, .32, 1.1, .10), (2500, 9000, .10, .8, .25)):
    e = on*(1-np.exp(-h/att))*np.exp(-dec*h)
    mix += g*.5*e[:, None]*np.stack([bp(rng.normal(size=n), lo, hi), bp(rng.normal(size=n), lo, hi)], 1)
# droplets, then glass chimes on the hero shot
for _ in range(38):
    a = HIT+.7+rng.gamma(2, .8); f = rng.uniform(500, 1700); d = np.clip(t-a, 0, None)
    s = (t >= a)*np.sin(2*np.pi*(f*d+f*2.5*d*d))*np.exp(-38*d)*rng.uniform(.01, .05); p = rng.uniform(.2, .8)
    mix += np.stack([s*(1-p), s*p], 1)
for a, f in ((6.25, 1318.5), (6.6, 1760), (7.0, 2093), (7.9, 2637)):
    d = np.clip(t-a, 0, None)
    mix += .035*st((t >= a)*(np.sin(2*np.pi*f*d)+.4*np.sin(2*np.pi*f*2.76*d)*np.exp(-5*d))*np.exp(-1.8*d), 400)
# reverb, fades, level
m = int(2.6*SR); ir = rng.normal(size=(m, 2))*np.exp(-3.0*np.arange(m)/SR)[:, None]; ir /= np.sqrt((ir**2).sum(0))
mix = mix + .32*np.stack([fftconvolve(mix[:, k], ir[:, k])[:n] for k in (0, 1)], 1)
mix *= (np.clip(t/.4, 0, 1)*np.clip((D-t)/1.0, 0, 1))[:, None]
mix = np.tanh(1.3*mix/np.abs(mix).max()); mix *= .89/np.abs(mix).max()
wavfile.write("sound.wav", SR, (mix*32767).astype(np.int16))
for a in range(10): print(a, "s", round(20*np.log10(np.sqrt((mix[a*SR:(a+1)*SR]**2).mean())+1e-9), 1), "dB")
