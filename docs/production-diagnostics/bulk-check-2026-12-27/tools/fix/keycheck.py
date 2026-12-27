# 送る前の検査: 足した行に .env / .env.local の値かメールアドレスが在れば 1 で終わる(値は画面に出さない)
import subprocess,re,io,os,sys
vals={}
for f in('.env','.env.local'):
    if not os.path.exists(f): continue
    for l in io.open(f,encoding='utf-8',errors='replace'):
        m=re.match(r'\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$',l)
        if m:
            v=m[2].strip('"\''); 
            if len(v)>=8 and not v.lower().startswith(('http://','https://')) and v.lower() not in('true','false','production','development'): vals[m[1]]=v
d=subprocess.run(['git','diff','--cached','--unified=0','--no-color'],capture_output=True).stdout.decode('utf-8','replace')
add=[l[1:] for l in d.split('\n') if l.startswith('+') and not l.startswith('+++')]; T='\n'.join(add)
bad=[k for k,v in vals.items() if v in T]; mails=set(re.findall(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}',T))-{'noreply@anthropic.com'}
me=len(re.findall(r'(本人のアドレスの頭)',T)); print('調べた値',len(vals),'足した行',len(add),'当たった鍵',bad,'ほかのメールの形',len(mails),'本人のアドレス',me)
if mails: print('  形だけ:',[re.sub(r'^(.).*@','\\1…@',m) for m in list(mails)[:8]])
sys.exit(1 if bad or mails or me else 0)
