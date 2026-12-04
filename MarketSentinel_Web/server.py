from flask import Flask, jsonify, request
from engine import analyze
import yfinance as yf
import re
app=Flask(__name__,static_folder='static',static_url_path='')
@app.get('/')
def home(): return app.send_static_file('index.html')
@app.get('/api/asset')
def asset():
    s=request.args.get('symbol','BTC-USD').upper()
    if not re.fullmatch(r'[A-Z0-9.^=-]{1,20}',s): return jsonify(error='Invalid symbol'),400
    try:
        c=yf.Ticker(s).history(period='1y',interval='1d',auto_adjust=False)['Close'].dropna()
        a=analyze(c); a.update(symbol=s,as_of=str(c.index[-1]),source='Yahoo Finance daily bars; may be delayed or incomplete')
        return jsonify(a)
    except Exception: return jsonify(error='Market data unavailable; no signal generated'),503
