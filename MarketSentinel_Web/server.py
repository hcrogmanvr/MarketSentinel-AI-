import os,re,secrets,time,hmac,threading
from collections import deque
from flask import Flask,jsonify,request,session,redirect,render_template_string
from werkzeug.security import check_password_hash
from engine import analyze,backtest
app=Flask(__name__,static_folder='static',static_url_path='')
app.secret_key=os.getenv('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',PERMANENT_SESSION_LIFETIME=3600,MAX_CONTENT_LENGTH=8192)
lock=threading.Lock(); limits={k:deque() for k in ('login','market','ai')}
def allowed(k,n,window):
    with lock:
        q=limits[k]; now=time.monotonic()
        while q and now-q[0]>window:q.popleft()
        if len(q)>=n:return False
        q.append(now);return True
@app.before_request
def protect():
    if request.path=='/health':return
    if not all(os.getenv(k) for k in ('SECRET_KEY','ADMIN_EMAIL','ADMIN_PASSWORD_HASH')):return 'Setup required: configure server environment.',503
    if request.path=='/login':return
    if not session.get('auth'):
        return (jsonify(error='Login required'),401) if request.path.startswith('/api/') else redirect('/login')
    if request.method=='POST' and not hmac.compare_digest(request.headers.get('X-CSRF-Token',''),session.get('csrf','missing')):return jsonify(error='Invalid CSRF token'),403
@app.after_request
def headers(r):
    r.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"});return r
@app.get('/health')
def health():return jsonify(status='ok')
@app.route('/login',methods=['GET','POST'])
def login():
    error=''
    if request.method=='POST':
        if not allowed('login',8,300):return 'Too many attempts. Wait five minutes.',429
        if not hmac.compare_digest(request.form.get('csrf',''),session.get('login_csrf','missing')):return 'Invalid form',403
        if request.form.get('email','').lower()==os.environ['ADMIN_EMAIL'].lower() and check_password_hash(os.environ['ADMIN_PASSWORD_HASH'],request.form.get('password','')):
            session.clear();session.permanent=True;session.update(auth=True,csrf=secrets.token_hex(32));return redirect('/')
        error='Invalid login'
    session['login_csrf']=secrets.token_hex(32)
    return render_template_string('''<meta name="viewport" content="width=device-width,initial-scale=1"><title>MarketSentinel login</title><body style="background:#101827;color:white;font:18px system-ui;max-width:420px;margin:60px auto;padding:20px"><h1>MarketSentinel AI</h1><p>{{error}}</p><form method="post"><input type="hidden" name="csrf" value="{{token}}"><p>Email<br><input name="email" type="email" required autocomplete="username"></p><p>Password<br><input name="password" type="password" required autocomplete="current-password"></p><button>Sign in</button></form></body>''',error=error,token=session['login_csrf'])
@app.get('/')
def home():return app.send_static_file('index.html')
@app.get('/api/session')
def info():return jsonify(csrf=session['csrf'],ai=bool(os.getenv('OPENAI_API_KEY')))
@app.post('/api/logout')
def logout():session.clear();return jsonify(ok=True)
def market(s):
    import yfinance as yf
    c=yf.Ticker(s).history(period='2y',interval='1d',auto_adjust=True)['Close'].dropna()
    a=analyze(c); b=backtest(c); a.update(symbol=s,as_of=str(c.index[-1]),source='Yahoo Finance adjusted daily bars; delayed or incomplete',backtest={k:float(b[k].iloc[-1]-1) for k in b});return a
def symbol():
    s=request.args.get('symbol','BTC-USD').upper()
    if not re.fullmatch(r'[A-Z0-9.^=-]{1,20}',s):raise ValueError()
    return s
@app.get('/api/asset')
def asset():
    if not allowed('market',30,60):return jsonify(error='Rate limit'),429
    try:return jsonify(market(symbol()))
    except Exception:return jsonify(error='Market data unavailable or invalid symbol'),503
@app.post('/api/intelligence')
def intelligence():
    if not os.getenv('OPENAI_API_KEY'):return jsonify(error='API key not configured'),503
    if not allowed('ai',4,3600):return jsonify(error='Hourly AI request limit reached'),429
    try:
        from openai import OpenAI
        a=market(symbol()); client=OpenAI(timeout=25,max_retries=0)
        model=os.getenv('OPENAI_MODEL','gpt-4.1-mini')
        result=client.responses.create(model=model,store=False,max_output_tokens=1800,input=[{'role':'developer','content':'Act as technical, risk and decision research analysts in one response. Use only supplied market data. Identify timestamp and limitations, conditional watch/hold/reduce/buy ideas, invalidation and risk controls. No invented news, live prices or probabilities. Backtest is historical and not validated. No orders, leverage or personalized sizing. Not a financial advisor.'},{'role':'user','content':str(a)}]);return jsonify(report=result.output_text)
    except Exception:return jsonify(error='AI or market data unavailable. Check model permissions, credits and server configuration.'),503
