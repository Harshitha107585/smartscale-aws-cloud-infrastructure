import os, re, time, uuid, hashlib, hmac, secrets, json, socket, logging
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from storage import LocalStore, AWSStore

ROOT=Path(__file__).resolve().parent
MODE=os.getenv('APP_MODE','local').lower()
if MODE not in ('local','aws'): raise RuntimeError('APP_MODE must be local or aws')
STORE=AWSStore() if MODE=='aws' else LocalStore(os.getenv('LOCAL_DATA_DIR',str(ROOT/'data')))
SECURE=MODE=='aws' or os.getenv('SECURE_COOKIES')=='1'
MAX_FILE=20*1024*1024; SESSION_SECONDS=8*3600
ALLOWED={'.pdf':'application/pdf','.txt':'text/plain','.csv':'text/csv','.docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.mp4':'video/mp4','.webm':'video/webm'}
LOG=logging.getLogger('smartscale'); LOG.setLevel(logging.INFO)
if not LOG.handlers:
    handler=logging.StreamHandler(); handler.setFormatter(logging.Formatter('%(message)s')); LOG.addHandler(handler)
LOG.propagate=False
app=FastAPI(title='SmartScale',docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
templates=Jinja2Templates(directory=ROOT/'templates')

def event(name,**fields): LOG.info(json.dumps({'event':name,'timestamp':datetime.now(timezone.utc).isoformat(),**fields}))
def timestamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def password_hash(pw,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(pw.encode(),salt=bytes.fromhex(salt),n=2**14,r=8,p=1).hex()
def verify(pw,stored):
    try: return hmac.compare_digest(password_hash(pw,stored.split(':')[0]),stored)
    except (ValueError,TypeError): return False
DUMMY=password_hash('not-a-real-password')
def token(): return secrets.token_urlsafe(32)
def cookie(response,name,value,age): response.set_cookie(name,value,max_age=age,httponly=True,secure=SECURE,samesite='lax',path='/')
def user_session(request):
    raw=request.cookies.get('ss_session','')
    if not raw or len(raw)>100: return None,None
    s=STORE.get('sessions',{'sessionId':digest(raw)})
    if not s or int(s['expiresAt'])<=time.time(): return None,None
    u=STORE.get('users',{'userId':s['userId']})
    return (u,s) if u else (None,None)
def csrf_check(request,value,session=None):
    expected=session['csrf'] if session else request.cookies.get('ss_csrf','')
    if not expected or not value or not hmac.compare_digest(expected,value): raise HTTPException(403,'Invalid form token. Reload the page and try again.')
def redirect(path): return RedirectResponse(path,status_code=303)
def render(request,page,**ctx):
    csrf=ctx.pop('csrf',None) or request.cookies.get('ss_csrf') or token()
    response=templates.TemplateResponse(request=request,name=page,context={'mode':MODE,'csrf':csrf,'user':None,'message':None,'error':None,**ctx})
    if not request.cookies.get('ss_csrf'): cookie(response,'ss_csrf',csrf,SESSION_SECONDS)
    return response

def notify(name):
    try: STORE.notify(name)
    except Exception: event('NOTIFICATION_FAILURE')

@app.middleware('http')
async def telemetry(request,call_next):
    start=time.monotonic()
    try: response=await call_next(request)
    except Exception:
        event('APPLICATION_ERROR'); return JSONResponse({'error':'Service temporarily unavailable'},status_code=503)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' https://*.amazonaws.com; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    if not request.url.path.startswith('/static/'):
        response.headers['Cache-Control']='no-store'
    if request.url.path!='/health' and not request.url.path.startswith('/static/'):
        event('HTTP_REQUEST',status=response.status_code,durationMs=round((time.monotonic()-start)*1000,1))
    return response

@app.get('/health')
def health(): return {'status':'ok','application':'SmartScale'}
@app.get('/',response_class=HTMLResponse)
def home(request:Request):
    u,s=user_session(request)
    return render(request,'home.html',user=u,hero=STORE.media() or '/static/hero.svg')
@app.get('/register',response_class=HTMLResponse)
def register_page(request:Request): return render(request,'auth.html',register=True)
@app.post('/register')
def register(request:Request,name:str=Form(...),email:str=Form(...),password:str=Form(...),csrf:str=Form(...)):
    csrf_check(request,csrf); email=email.strip().lower(); name=name.strip()
    if not (1<=len(name)<=80 and len(email)<=254 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) and 12<=len(password)<=128):
        return render(request,'auth.html',register=True,error='Enter a name, valid email and a password of 12–128 characters.')
    uid=digest(email)
    if not STORE.put('users',{'userId':uid,'email':email,'name':name,'passwordHash':password_hash(password),'createdAt':timestamp()},new=True):
        return render(request,'auth.html',register=True,error='Account could not be created. Try signing in.')
    event('REGISTRATION_SUCCESS'); return redirect('/login?created=1')
@app.get('/login',response_class=HTMLResponse)
def login_page(request:Request,created:int=0): return render(request,'auth.html',register=False,message='Account created. Sign in to continue.' if created else None)
@app.post('/login')
def login(request:Request,email:str=Form(...),password:str=Form(...),csrf:str=Form(...)):
    csrf_check(request,csrf); u=STORE.get('users',{'userId':digest(email.strip().lower())}) if len(email)<=254 else None
    valid=verify(password,u['passwordHash'] if u else DUMMY) if len(password)<=128 else False
    if not u or not valid:
        event('LOGIN_FAILURE'); return render(request,'auth.html',register=False,error='Email or password is incorrect.')
    old=request.cookies.get('ss_session')
    if old: STORE.delete('sessions',{'sessionId':digest(old)})
    raw=token(); STORE.put('sessions',{'sessionId':digest(raw),'userId':u['userId'],'csrf':token(),'expiresAt':int(time.time())+SESSION_SECONDS},new=True)
    response=redirect('/dashboard'); cookie(response,'ss_session',raw,SESSION_SECONDS); event('LOGIN_SUCCESS'); return response
@app.post('/logout')
def logout(request:Request,csrf:str=Form(...)):
    u,s=user_session(request)
    if s: csrf_check(request,csrf,s); STORE.delete('sessions',{'sessionId':s['sessionId']})
    response=redirect('/'); response.delete_cookie('ss_session',path='/'); return response

def dashboard_context(request, u,s, error=None,message=None):
    docs=sorted(STORE.documents(u['userId']),key=lambda d:d['createdAt'],reverse=True)
    return render(request,'dashboard.html',user=u,csrf=s['csrf'],docs=docs,storage=sum(int(d['size']) for d in docs),server=socket.gethostname(),error=error,message=message)
@app.get('/dashboard',response_class=HTMLResponse)
def dashboard(request:Request,notice:str=''):
    u,s=user_session(request)
    if not u: return redirect('/login')
    return dashboard_context(request,u,s,message={'uploaded':'File uploaded successfully.','deleted':'File removed.'}.get(notice))
@app.post('/upload')
def upload(request:Request,csrf:str=Form(...),file:UploadFile=File(...)):
    u,s=user_session(request)
    if not u: return redirect('/login')
    csrf_check(request,csrf,s)
    name=Path((file.filename or '').replace('\\','/')).name; ext=Path(name).suffix.lower()
    size=file.size if file.size is not None else file.file.seek(0,2); file.file.seek(0)
    if not name or len(name)>180 or ext not in ALLOWED or not 0<size<=MAX_FILE:
        event('UPLOAD_FAILURE'); return dashboard_context(request,u,s,error='Choose a supported document, image or video up to 20 MB.')
    docid=uuid.uuid4().hex; key=f"users/{u['userId']}/{docid}{ext}"
    doc={'userId':u['userId'],'documentId':docid,'fileName':name,'s3Key':key,'fileType':ALLOWED[ext],'size':int(size),'createdAt':timestamp()}
    try:
        STORE.upload(key,file.file,ALLOWED[ext]); STORE.put('documents',doc,new=True)
    except Exception:
        # A timeout on metadata write can be ambiguous; don't delete a potentially referenced object.
        event('UPLOAD_FAILURE'); raise
    event('FILE_UPLOAD'); notify('A file upload completed successfully.'); return redirect('/dashboard?notice=uploaded')
@app.get('/download/{docid}')
def download(request:Request,docid:str):
    u,s=user_session(request)
    if not u: return redirect('/login')
    doc=STORE.get('documents',{'userId':u['userId'],'documentId':docid})
    if not doc: raise HTTPException(404,'File not found')
    destination=STORE.download(doc); event('FILE_DOWNLOAD_REQUEST')
    return RedirectResponse(destination,status_code=303) if isinstance(destination,str) else FileResponse(destination,filename=doc['fileName'],media_type='application/octet-stream')
@app.post('/delete/{docid}')
def delete(request:Request,docid:str,csrf:str=Form(...)):
    u,s=user_session(request)
    if not u: return redirect('/login')
    csrf_check(request,csrf,s); key={'userId':u['userId'],'documentId':docid}; doc=STORE.get('documents',key)
    if not doc: raise HTTPException(404,'File not found')
    STORE.remove_file(doc['s3Key']); STORE.delete('documents',key); event('FILE_DELETE'); return redirect('/dashboard?notice=deleted')
