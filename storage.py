import os, json, sqlite3
from pathlib import Path
from contextlib import contextmanager

TABLE_KEYS = {'users': ('userId',), 'documents': ('userId','documentId'), 'sessions': ('sessionId',)}

class LocalStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.files = self.root / 'objects'; self.files.mkdir(exist_ok=True)
        with self.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS records (kind TEXT, pk TEXT, sk TEXT, data TEXT NOT NULL, PRIMARY KEY(kind,pk,sk))')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.root/'smartscale.db', timeout=15)
        try:
            with c: yield c
        finally: c.close()
    def keys(self, kind, item):
        vals = [item[k] for k in TABLE_KEYS[kind]]
        return vals[0], vals[1] if len(vals)>1 else ''
    def get(self, kind, key):
        with self.db() as c:
            row=c.execute('SELECT data FROM records WHERE kind=? AND pk=? AND sk=?',(kind,*self.keys(kind,key))).fetchone()
        return json.loads(row[0]) if row else None
    def put(self, kind, item, new=False):
        with self.db() as c:
            result=c.execute(('INSERT OR IGNORE' if new else 'INSERT OR REPLACE')+' INTO records VALUES (?,?,?,?)',(kind,*self.keys(kind,item),json.dumps(item)))
            return result.rowcount==1
    def delete(self, kind, key):
        with self.db() as c: c.execute('DELETE FROM records WHERE kind=? AND pk=? AND sk=?',(kind,*self.keys(kind,key)))
    def documents(self, uid):
        with self.db() as c: rows=c.execute('SELECT data FROM records WHERE kind=? AND pk=?',('documents',uid)).fetchall()
        return [json.loads(r[0]) for r in rows]
    def upload(self, key, file, mime):
        target=self.files/key; target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('wb') as out:
            import shutil; shutil.copyfileobj(file,out)
    def remove_file(self,key): (self.files/key).unlink(missing_ok=True)
    def download(self,doc): return self.files/doc['s3Key']
    def media(self): return None
    def notify(self, event): pass

class AWSStore:
    def __init__(self):
        import boto3
        from botocore.config import Config
        self.region=os.getenv('AWS_REGION','us-east-1')
        session=boto3.session.Session(region_name=self.region)
        config=Config(connect_timeout=3,read_timeout=10,retries={'max_attempts':2,'mode':'standard'})
        ddb=session.resource('dynamodb',config=config)
        self.tables={k:ddb.Table(os.getenv(env,default)) for k,env,default in [('users','USERS_TABLE','SmartScaleUsers'),('documents','DOCUMENTS_TABLE','SmartScaleDocuments'),('sessions','SESSIONS_TABLE','SmartScaleSessions')]}
        self.s3=session.client('s3',config=Config(signature_version='s3v4',connect_timeout=3,read_timeout=20,retries={'max_attempts':2,'mode':'standard'}))
        self.bucket=os.environ['FILES_BUCKET']; self.media_bucket=os.getenv('MEDIA_BUCKET'); self.media_key=os.getenv('MEDIA_KEY','images/hero.svg')
        self.topic=os.getenv('SNS_TOPIC_ARN'); self.sns=session.client('sns',config=config)
    def get(self,kind,key): return self.tables[kind].get_item(Key=key,ConsistentRead=True).get('Item')
    def put(self,kind,item,new=False):
        from botocore.exceptions import ClientError
        kw={'Item':item}
        if new: kw.update(ConditionExpression='attribute_not_exists(#pk)',ExpressionAttributeNames={'#pk':TABLE_KEYS[kind][0]})
        try: self.tables[kind].put_item(**kw); return True
        except ClientError as e:
            if e.response['Error']['Code']=='ConditionalCheckFailedException': return False
            raise
    def delete(self,kind,key): self.tables[kind].delete_item(Key=key)
    def documents(self,uid):
        from boto3.dynamodb.conditions import Key
        kw={'KeyConditionExpression':Key('userId').eq(uid),'ConsistentRead':True}; results=[]
        while True:
            page=self.tables['documents'].query(**kw); results.extend(page['Items'])
            if not page.get('LastEvaluatedKey'): return results
            kw['ExclusiveStartKey']=page['LastEvaluatedKey']
    def upload(self,key,file,mime): self.s3.upload_fileobj(file,self.bucket,key,ExtraArgs={'ContentType':mime,'ServerSideEncryption':'AES256'})
    def remove_file(self,key): self.s3.delete_object(Bucket=self.bucket,Key=key)
    def download(self,doc):
        # Attachment-only downloads prevent uploaded HTML or SVG from executing in the app origin.
        from urllib.parse import quote
        return self.s3.generate_presigned_url('get_object',Params={'Bucket':self.bucket,'Key':doc['s3Key'],'ResponseContentDisposition':"attachment; filename*=UTF-8''"+quote(doc['fileName'],safe=''),'ResponseContentType':'application/octet-stream'},ExpiresIn=300)
    def media(self):
        if self.media_bucket:
            return self.s3.generate_presigned_url('get_object',Params={'Bucket':self.media_bucket,'Key':self.media_key},ExpiresIn=300)
        return None
    def notify(self,event):
        if self.topic: self.sns.publish(TopicArn=self.topic,Subject='SmartScale application update',Message=event)
