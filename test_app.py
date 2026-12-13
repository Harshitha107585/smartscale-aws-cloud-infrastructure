import os, tempfile, re, unittest
from pathlib import Path
from fastapi.testclient import TestClient
TMP=tempfile.TemporaryDirectory()
os.environ['APP_MODE']='local'; os.environ['LOCAL_DATA_DIR']=TMP.name
from main import app

class AppTests(unittest.TestCase):
    def client(self): return TestClient(app,follow_redirects=False)
    def csrf(self,c,path):
        r=c.get(path); self.assertEqual(r.status_code,200)
        return re.search(r'name="csrf" value="([^"]+)"',r.text).group(1)
    def account(self,c,email):
        pw='SyntheticPass123!'
        r=c.post('/register',data={'name':'Demo User','email':email,'password':pw,'csrf':self.csrf(c,'/register')}); self.assertEqual(r.status_code,303)
        r=c.post('/login',data={'email':email,'password':pw,'csrf':self.csrf(c,'/login')}); self.assertEqual(r.status_code,303)
        return self.csrf(c,'/dashboard')
    def test_workflow_and_isolation(self):
        c=self.client(); self.assertEqual(c.get('/health').status_code,200); self.assertEqual(c.get('/').status_code,200)
        self.assertEqual(c.get('/dashboard').status_code,303)
        csrf=self.account(c,'alice@example.test')
        self.assertEqual(c.post('/upload',data={'csrf':'wrong'},files={'file':('sample.txt',b'hello')}).status_code,403)
        r=c.post('/upload',data={'csrf':csrf},files={'file':('sample.txt',b'hello smartscale')}); self.assertEqual(r.status_code,303)
        html=c.get('/dashboard').text; self.assertIn('sample.txt',html); doc=re.search(r'/download/([a-f0-9]+)',html).group(1)
        r=c.get('/download/'+doc); self.assertEqual(r.content,b'hello smartscale'); self.assertIn('attachment',r.headers['content-disposition'])
        b=self.client(); bcsrf=self.account(b,'bob@example.test'); self.assertEqual(b.get('/download/'+doc).status_code,404); self.assertEqual(b.post('/delete/'+doc,data={'csrf':bcsrf}).status_code,404)
        self.assertEqual(c.post('/delete/'+doc,data={'csrf':csrf}).status_code,303); self.assertEqual(c.get('/download/'+doc).status_code,404)
        self.assertEqual(c.post('/logout',data={'csrf':csrf}).status_code,303); self.assertEqual(c.get('/dashboard').status_code,303)
    def test_invalid_login_and_extension(self):
        c=self.client(); csrf=self.csrf(c,'/login'); r=c.post('/login',data={'email':'unknown@example.test','password':'wrong','csrf':csrf}); self.assertIn('incorrect',r.text)
        csrf=self.account(c,'eve@example.test'); r=c.post('/upload',data={'csrf':csrf},files={'file':('bad.html',b'<script>')}); self.assertIn('supported document',r.text)
    def test_duplicate_registration(self):
        c=self.client(); self.account(c,'dup@example.test'); r=c.post('/register',data={'name':'Other','email':'DUP@example.test','password':'SyntheticPass456!','csrf':self.csrf(c,'/register')}); self.assertIn('could not be created',r.text)
