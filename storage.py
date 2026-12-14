from pathlib import Path
import sqlite3, os, time, threading
guard=threading.Lock()
def folder(db):
 return Path(str(db)+'.snapshots')
def latest(db):
 return max((p.stat().st_mtime for p in folder(db).glob('*.sqlite3')),default=0)
def backup(db,upgrade=False):
 with guard:
  path=Path(db)
  if not path.is_file() or not path.stat().st_size:raise RuntimeError('Missing database')
  directory=folder(db)
  directory.mkdir(mode=0o700,exist_ok=True)
  prefix='upgrade' if upgrade else 'daily'
  dest=directory/(prefix+'-'+str(time.time_ns())+'.sqlite3')
  temp=dest.with_suffix('.tmp')
  src=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
  out=sqlite3.connect(temp)
  try:
   src.backup(out)
   if out.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise RuntimeError('Backup validation failed')
  finally:src.close();out.close()
  temp.chmod(0o600);temp.replace(dest)
  for old in sorted(directory.glob(prefix+'-*.sqlite3'),reverse=True)[7:]:old.unlink()
def prepare(db):
 path=Path(db)
 if path.is_file() and path.stat().st_size:
  with sqlite3.connect(path) as c:
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():raise RuntimeError('Wrong database')
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='fp_config'").fetchone():backup(db,True)
   elif latest(db)<time.time()-86400:backup(db)
 elif folder(db).exists() or os.getenv('NOTIVA_REQUIRE_EXISTING')=='1' or (os.getenv('RAILWAY_PROJECT_ID') and os.getenv('NOTIVA_ALLOW_NEW')!='1'):
  raise RuntimeError('Existing database missing. Check volume and NOTIVA_DB before starting.')
def periodic(db):
 while True:
  time.sleep(3600)
  try:
   if latest(db)<time.time()-86400:backup(db)
  except Exception:print('Database backup failed. Check volume space.',flush=True)
