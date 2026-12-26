"""Where the games and the toolkit folders are. Read from config.json next to this folder (see config.example.json);
an environment variable of the same name in capitals (WGRD_RD, WGRD_EE, ...) wins."""
import json,os
HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); _f=os.path.join(HERE,'config.json'); _c=json.load(open(_f,encoding='utf-8')) if os.path.exists(_f) else {}
def get(k):
    v=os.environ.get('WGRD_'+k.upper()) or _c.get(k)
    if not v: raise SystemExit('"%s" is not set: copy config.example.json to config.json and fill in your folders'%k)
    return os.path.expanduser(v)
def rd(): return get('rd')            # the installed Wargame: Red Dragon, only read
def ee(): return get('ee')            # the installed Wargame: European Escalation, only read
def alb(): return get('alb')          # the installed Wargame: AirLand Battle, only read
def import_folder(): return get('import_folder') # a copy of the AirLand folder inside the toolkit workspace; the converted map is placed there
def work(*p): d=get('work'); os.makedirs(d,exist_ok=True); return os.path.join(d,*p) # our own files
