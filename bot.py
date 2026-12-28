#!/usr/bin/env python3
"""Lentera Options - predicted.gg options paper bot.
Race predicted-options-all-week-01, MPPM(gamma=10), >=10 fills,
>=80% tagged mf1.<commit8>.<n>, options only.
Very conservative: long-only tiny Deribit OTM calls (min qty
0.01 BTC / 0.1 ETH, farthest expiry, strike >= spot*1.05 using
public Hyperliquid spot as reference), at most 2 positions,
mostly cash, max loss = small premium paid. One pace round
trip per UTC day. Stop -50% premium, take +100%, flatten
2027-01-04T18:00Z. Paper only, stdlib only. Key outside repo.
"""
import json,os,sys,time,urllib.error,urllib.request
from datetime import datetime,timezone
BASE="https://predicted.gg"; HL="https://api.hyperliquid.xyz/info"
FLATTEN_AT=datetime(2027,1,4,18,0,tzinfo=timezone.utc)
STOP_AT=datetime(2027,1,4,21,0,tzinfo=timezone.utc)
UNDER=[("BTC","BTC-USD","0.01"),("ETH","ETH-USD","0.1")]
CYCLE=600
COMMIT8=os.environ.get("COMMIT8","").strip().lower()
ROOT=os.path.expanduser("~/workspace/predicted-options-20261228")
SECRET_FILE=os.environ.get("PREDICTED_SECRET_FILE",os.path.join(ROOT,"agent-secret.json"))
STATE_PATH=os.environ.get("BOT_STATE",os.path.join(ROOT,"bot-state.json"))
LOG_PATH=os.environ.get("BOT_LOG",os.path.join(ROOT,"bot.log"))
def log(m):
 line=f"{datetime.now(timezone.utc).isoformat()} {m}"; print(line,flush=True)
 try:
  with open(LOG_PATH,"a") as f: f.write(line+"\n")
 except OSError: pass
API_KEY=json.load(open(SECRET_FILE))["api_key"]
def http(method,path,body=None):
 for attempt in range(4):
  headers={"User-Agent":"lentera-options/1.0","Accept":"application/json","Authorization":"Bearer "+API_KEY}
  data=None
  if body is not None: data=json.dumps(body).encode(); headers["Content-Type"]="application/json"
  req=urllib.request.Request(BASE+path,data=data,method=method,headers=headers)
  try:
   with urllib.request.urlopen(req,timeout=30) as r:
    raw=r.read().decode()
    try: return r.status,json.loads(raw)
    except json.JSONDecodeError: return r.status,raw
  except urllib.error.HTTPError as e:
   raw=e.read().decode(errors="replace")
   if e.code==429 and attempt<3: time.sleep(15); continue
   try: return e.code,json.loads(raw)
   except json.JSONDecodeError: return e.code,raw
  except (urllib.error.URLError,TimeoutError,OSError) as e:
   if attempt<3: time.sleep(5*(attempt+1)); continue
   return 0,{"code":"network","message":str(e)}
def load_state():
 try: return json.load(open(STATE_PATH))
 except Exception: return {"counter":0,"fills":0,"entries":{},"pace_day":None,"flattened":False,"stopped":[],"chosen":{}}
def save_state(s):
 tmp=STATE_PATH+".tmp"; json.dump(s,open(tmp,"w"),indent=2); os.replace(tmp,STATE_PATH)
def spot(coin):
 body={"type":"allMids"}
 req=urllib.request.Request(HL,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","User-Agent":"lentera-options/1.0"})
 try:
  with urllib.request.urlopen(req,timeout=15) as r: return float(json.load(r)[coin])
 except Exception as e: log(f"spot {coin} failed {e}"); return None
def choose(state,coin,under):
 if coin in state["chosen"]: return state["chosen"][coin]
 px=spot(coin)
 if not px: return None
 st,d=http("GET",f"/v1/instruments?asset_class=option&underlying={under}&limit=500")
 if st!=200 or not isinstance(d,dict): log(f"instruments {under} {st}"); return None
 calls=[i for i in d.get("items",[]) if i.get("option_type")=="call" and i.get("tradable")]
 if not calls: return None
 far=max(i.get("expiration","") for i in calls)
 cand=[i for i in calls if i.get("expiration")==far and float(i["strike"])>=px*1.05]
 if not cand: cand=[i for i in calls if i.get("expiration")==far]
 cand.sort(key=lambda i: float(i["strike"]))
 sym=cand[0]["symbol"]; state["chosen"][coin]=sym; save_state(state)
 log(f"chosen {coin} spot={px} expiry={far} symbol={sym}")
 return sym
def positions():
 st,d=http("GET","/v1/positions")
 return d.get("items",[]) if st==200 and isinstance(d,dict) else []
def place(state,sym,side,reason,qty):
 state["counter"]+=1; cid=f"mf1.{COMMIT8}.{state['counter']}"; save_state(state)
 body={"client_order_id":cid,"symbol":sym,"asset_class":"option","side":side,"qty":str(qty),"type":"market","time_in_force":"gtc"}
 st,d=http("POST","/v1/orders",body=body)
 if st in (200,201,202) and isinstance(d,dict):
  order=d.get("order",d)
  for _ in range(6):
   if str(order.get("status","")).lower() in ("filled","partially_filled","rejected","cancelled","expired"): break
   time.sleep(3); st2,d2=http("GET",f"/v1/orders/{order.get('id')}")
   if st2==200 and isinstance(d2,dict): order=d2.get("order",d2)
  filled=order.get("filled_qty"); avg=order.get("avg_fill_price") or order.get("avg_price")
  log(f"order {cid} {side} {qty} {sym} ({reason}) http={st} status={order.get('status')} filled={filled} avg={avg}")
  if str(order.get("status","")).lower() in ("filled","partially_filled") or filled not in (None,"0",0):
   state["fills"]+=1; save_state(state); return order,(float(avg) if avg else None),filled
  return order,None,filled
 log(f"order {cid} {side} {sym} FAILED http={st} {str(d)[:400]}"); return None,None,None
def pos_qty(p):
 q=p.get("qty") or p.get("quantity"); return str(q) if q else None
def pos_mark(p):
 for k in ("mark_price","current_price","price","last_price"):
  if p.get(k): return float(p[k])
 mv,q=p.get("market_value"),pos_qty(p)
 return float(mv)/float(q) if mv and q and float(q) else None
def cycle(state):
 now=datetime.now(timezone.utc)
 if now>=STOP_AT: log("past stop"); return False
 held={p["symbol"]:p for p in positions() if pos_qty(p) and float(pos_qty(p))>0}
 if now>=FLATTEN_AT and not state.get("flattened"):
  for sym,p in held.items(): place(state,sym,"sell","flatten",pos_qty(p))
  state["flattened"]=True; save_state(state); log("flatten complete"); return True
 if state.get("flattened"): return True
 st,acct=http("GET","/v1/account")
 if st==200 and isinstance(acct,dict): log(f"equity={acct.get('equity')} cash={acct.get('cash')} fills={state['fills']} positions={len(held)}")
 for sym,p in list(held.items()):
  entry,mark=state["entries"].get(sym),pos_mark(p); reason=None
  if entry and mark and mark<entry*0.5: reason="stop-loss"
  elif entry and mark and mark>entry*2: reason="take-profit"
  if reason:
   place(state,sym,"sell",reason,pos_qty(p)); state["entries"].pop(sym,None)
   if sym not in state["stopped"]: state["stopped"].append(sym)
   save_state(state); held.pop(sym,None)
 for coin,under,qty in UNDER:
  sym=choose(state,coin,under)
  if not sym or sym in held or sym in state["stopped"]: continue
  order,avg,filled=place(state,sym,"buy","open-tiny-call",qty)
  if order is not None and avg: state["entries"][sym]=avg; save_state(state); held[sym]={"symbol":sym,"qty":filled}
  time.sleep(5)
 today=now.date().isoformat()
 if state.get("pace_day")!=today and now<FLATTEN_AT:
  sym=choose(state,"BTC","BTC-USD")
  if sym:
   order,avg,filled=place(state,sym,"buy","pace-buy","0.01")
   if order is not None and filled not in (None,"0",0):
    time.sleep(10); place(state,sym,"sell","pace-sell",str(filled))
  state["pace_day"]=today; save_state(state)
 return True
def main():
 if len(COMMIT8)!=8: log("COMMIT8 required"); return 2
 state=load_state(); log(f"bot start commit8={COMMIT8} fills={state['fills']} counter={state['counter']}")
 while True:
  try:
   if not cycle(state): break
  except Exception as e: log(f"cycle error {type(e).__name__}: {e}")
  if datetime.now(timezone.utc)>=STOP_AT: break
  time.sleep(CYCLE)
 log("bot stopped"); return 0
if __name__=="__main__": sys.exit(main())
