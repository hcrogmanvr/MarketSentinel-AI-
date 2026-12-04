import numpy as np
import pandas as pd

def analyze(close):
    close = pd.Series(close).dropna().astype(float)
    if len(close)<80 or (close<=0).any(): raise ValueError('Need 80 positive closing prices')
    r=np.log(close).diff().dropna(); p=float(close.iloc[-1]); vol=float(r.tail(60).std()); drift=float(r.tail(60).mean())*0.25
    fast=float(close.tail(20).mean()); slow=float(close.tail(50).mean())
    delta=close.diff(); gain=delta.clip(lower=0).tail(14).mean(); loss=-delta.clip(upper=0).tail(14).mean(); rsi=100*gain/(gain+loss) if gain+loss else 50
    rng=np.random.default_rng(42); scenarios={}
    for h in (1,7,30):
        paths=p*np.exp(rng.normal(drift,vol,(10000,h)).sum(axis=1)); scenarios[h]=np.quantile(paths,[.1,.5,.9]).tolist()
    signal='Review reduction' if p<slow and fast<slow else 'Watch for entry' if p>fast>slow else 'Hold / watch'
    return dict(price=p,ma20=fast,ma50=slow,rsi=float(rsi),vol=vol,signal=signal,scenarios=scenarios,drawdown=float(p/close.max()-1))

def backtest(close):
    c=pd.Series(close).dropna(); ret=c.pct_change().fillna(0); pos=(c.rolling(20).mean()>c.rolling(50).mean()).astype(float).shift(1).fillna(0); net=pos*ret-pos.diff().abs().fillna(0)*.001
    return pd.DataFrame({'Trend strategy':(1+net).cumprod(),'Buy and hold':(1+ret).cumprod()})
