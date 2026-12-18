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
 path=Path(db).resolve()
 mount=os.getenv('RAILWAY_VOLUME_MOUNT_PATH')
 railway=bool(os.getenv('RAILWAY_PROJECT_ID') or os.getenv('RAILWAY_SERVICE_ID') or mount)
 expected=os.getenv('NOTIVA_DATABASE_ID','').strip()
 if railway and (not mount or not Path(mount).is_dir() or not path.is_relative_to(Path(mount).resolve())):
  raise RuntimeError('Database outside Railway volume. Preserve existing files and verify NOTIVA_DB and the original mount before deploying.')
 if not path.exists():
  if railway or expected or folder(db).exists() or os.getenv('NOTIVA_REQUIRE_EXISTING')=='1':
   raise RuntimeError('Existing database missing. Reconnect the original volume or restore a verified backup.')
  return
 if not path.is_file() or not path.stat().st_size:raise RuntimeError('Empty or invalid database. Check storage before starting.')
 with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as c:
  tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  if not {'users','orders','ledger','settings','sessions','deposits'}<=tables:raise RuntimeError('Incomplete Notiva database')
  if c.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise RuntimeError('Database integrity check failed')
  if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():raise RuntimeError('Existing admin missing. Check database.')
  if expected and ('identity60' not in tables or not c.execute('SELECT 1 FROM identity60 WHERE token=?',(expected,)).fetchone()):
   raise RuntimeError('Unexpected database ID. Verify the original Railway volume.')
  if 'identity60' not in tables:backup(db,True)
  elif latest(db)<time.time()-86400:backup(db)
def periodic(db):
 while True:
  time.sleep(3600)
  try:
   if latest(db)<time.time()-86400:backup(db)
  except Exception:print('Database backup failed. Check volume space.',flush=True)
