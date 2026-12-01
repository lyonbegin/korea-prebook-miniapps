import argparse,collections,json,pathlib,re,struct,zipfile
terms={'navigation':'home navigation navbar tabbar dashboard menu','search':'search watchlist favorites favourites','market':'quote quotes ticker market marketdata price','chart':'chart charts candlestick indicator indicators kline ohlc','screening':'screener screening scanner moneyflow capitalflow fundflow','strategy':'idea ideas strategy strategies backtest backtesting signal signals','agents':'robot robots agent agents bot bots leaderboard ranking','copy':'copytrade copytrading copytrader follower followers following autocopy socialtrading','orders':'order orders orderbook execution trade trading buy sell fills position positions','portfolio':'portfolio holdings allocation performance drawdown risk balance pnl returns','dividend':'dividend dividends yield payout income','fundamentals':'valuation fundamentals financials earnings revenue cashflow fairvalue','news':'news calendar economic events announcement','simulation':'papertrading papertrade virtualportfolio simulation simulator demoaccount','alerts':'alert alerts notification notifications pricealert'}
idx=collections.defaultdict(set)
for k,v in terms.items():
 for w in v.split():idx[w].add(k)
camel=re.compile(r'([a-z0-9])([A-Z])'); words=re.compile(r'[a-z0-9]+')
def scan(paths):
 totals=collections.Counter();result={k:{'matches':collections.Counter(),'examples':collections.defaultdict(list)} for k in terms};errors=[]
 def match(kind,s):
  if not s or len(s)>160:return
  w=words.findall(camel.sub(r'\1 \2',s).lower());hits=set()
  for i,t in enumerate(w):
   hits.update(idx.get(t,()))
   if i+1<len(w):hits.update(idx.get(t+w[i+1],()))
  for k in hits:
   r=result[k];r['matches'][kind]+=1
   if kind!='string' and len(r['examples'][kind])<8 and s not in r['examples'][kind]:r['examples'][kind].append(s)
 for path in paths:
  with zipfile.ZipFile(path) as z:
   for n in z.namelist():
    if re.fullmatch(r'classes\d*\.dex',n):
     try:
      b=z.read(n)
      if not b.startswith(b'dex\n'):raise ValueError('not DEX')
      u=lambda o:struct.unpack_from('<I',b,o)[0]
      ns,so,nt,to,nc,co=[u(x) for x in (56,60,64,68,96,100)]
      if any(o+c*w>len(b) for c,o,w in [(ns,so,4),(nt,to,4),(nc,co,32)]):raise ValueError('DEX bounds')
      def s(i):
       p=u(so+4*i)
       while b[p]&128:p+=1
       p+=1
       return b[p:b.index(0,p)].decode('utf8','replace')
      totals['dex']+=1;totals['strings']+=ns;totals['classes']+=nc
      for i in range(ns):match('string',s(i))
      for i in range(nc):
       c=s(u(to+4*u(co+32*i)))
       if not c.startswith(('Landroid/','Landroidx/','Ljava/','Lkotlin/','Lkotlinx/','Lcom/google/','Lokhttp3/','Lcom/facebook/')):match('class',c.rsplit('/',1)[-1].rstrip(';'))
     except Exception as e:errors.append([str(path),n,str(e)])
    elif n.startswith(('res/','assets/')):totals['resource_paths']+=1;match('resource_path',n)
 return {'totals':dict(totals),'modules':result,'errors':errors,'interpretation':'Lexical candidates only; dependency and repeated string matches possible; runtime validation required.'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('paths',nargs='+');a=p.parse_args();r=scan(a.paths);pathlib.Path(a.output).write_text(json.dumps(r,ensure_ascii=False,indent=2));print(r['totals']);raise SystemExit(bool(r['errors']) or not r['totals'].get('dex'))
