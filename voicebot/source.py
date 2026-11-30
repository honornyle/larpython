import os
import re
import json
import base64
import asyncio
import tempfile
import shutil
import discord 
import aiohttp

groqk="YOUR_GROK_KEY" # groq key
ork="YOUR_OPENROUTER_KEY" # openrouter key
token="YOUR_ACCOUNT_TOKEN" # account token, note IT MUST BE AN ACCOUNT NOT A BOT
groqm="qwen/qwen3.8-27b" # groq model
orm="cognitivecomputations/dolphin-mistral-24b-venice-edition" # openrouter model
watch={1570101916103614594} # YOU HAVE TO INPUT THE CHANNEL ID YOU WANT IT TO CHECK IN
api="https://discord.com/api/v10" # discord api ignore
yt_re=re.compile(r'https?://(?:www\.|music\.)?(?:youtube\.com/watch\?v=|youtu\.be/)[\w-]+') # ignore too
prompt="" # very important, this is if you want the bot to actually search for shit and names and not youtube links, currently it only fetches for links
pipe=asyncio.subprocess.PIPE # ignore too

def parse(t):
 t=t.strip()
 m=re.match(r"^SONG:\s*(.+)$",t,re.I|re.S)
 if t.upper()!="NONE" and m: return m.group(1).strip() or None

async def ask(s,url,key,model,text,extra={}):
 body={"model":model,"messages":[{"role":"system","content":prompt},{"role":"user","content":text}],"max_completion_tokens":500,**extra}
 try:
  async with s.post(url,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},json=body,timeout=aiohttp.ClientTimeout(total=30)) as r:
   if r.status==200:
    d=await r.json()
    return (d["choices"][0]["message"].get("content") or "").strip()
   print(f"{url} failed {r.status}")
 except Exception as e: print(e)

async def songq(s,text):
 c=await ask(s,"https://api.groq.com/openai/v1/chat/completions",groqk,groqm,text,{"reasoning_format":"hidden"})
 if not c and ork: c=await ask(s,"https://openrouter.ai/api/v1/chat/completions",ork,orm,text)
 if c: return parse(c)

def words(t):
 t=re.sub(r'\(.*?\)|\[.*?\]',' ',t.lower())
 return re.sub(r'[^a-z0-9\s]',' ',t).split()

def score(q,title):
 qw=set(words(q))
 tw=words(title)
 if not qw: return 0.0
 hit=len(qw&set(tw))/len(qw)
 if hit<0.5: return 0.0
 sc=hit-0.05*len([w for w in tw if w not in qw])
 for i,w in enumerate(tw):
  if w.isdigit() and w not in qw and i>0 and tw[i-1] in qw: sc-=0.6
 return sc

async def run(cmd,limit):
 p=await asyncio.create_subprocess_exec(*cmd,stdout=pipe,stderr=pipe)
 try: out,err=await asyncio.wait_for(p.communicate(),timeout=limit)
 except asyncio.TimeoutError:
  print(f"timed out {cmd[1]!r}")
  try: p.kill()
  except Exception: pass
  return None
 if p.returncode!=0:
  print(f"{cmd[0]} exit {p.returncode} {cmd[1]!r}: {err.decode(errors='ignore')[-300:]}")
  return None
 return out

async def grab(target,dest,filt=None):
 cmd=["yt-dlp",target,"-f","bestaudio/best","-x","--audio-format","best","-o",dest+".%(ext)s","--no-playlist","--force-overwrites"]
 if filt: cmd+=["--match-filter",filt]
 try:
  if await run(cmd,90) is None: return False
  d,n=os.path.split(dest)
  found=[f for f in os.listdir(d) if f.startswith(n)]
  if not found:
   print(f"no file after download {target!r}")
   return False
  if found[0]!=n: os.replace(os.path.join(d,found[0]),dest)
  return os.path.exists(dest)
 except Exception as e:
  print(e)
  return False

async def pick(target,q,dest,filt):
 out=await run(["yt-dlp",target,"--flat-playlist","--dump-json","--no-playlist","--match-filter",filt],60)
 res=[]
 for l in (out or b"").decode(errors="ignore").splitlines():
  try: i=json.loads(l.strip())
  except Exception: continue
  u=i.get("webpage_url") or i.get("url") or i.get("id")
  if i.get("title") and u: res.append((score(q,i["title"]),i["title"],u))
 if not res:
  print(f"nothing from {target!r}")
  return False
 sc,title,url=max(res,key=lambda x:x[0])
 if sc<=0:
  print(f"no good match from {target!r} ({sc:.2f})")
  return False
 print(f"picked {title!r} ({sc:.2f})")
 return await grab(url,dest)

async def dl(q,dest):
 q=q.replace('"',"'").strip()[:200]
 f="duration < 600 & duration > 60"
 for site in ("yt","sc","yv"):
  if await pick(f"{site}search5:{q}",q,dest,f): return True
  print(f"{site} nothing")
 return False

async def to_ogg(src,dest):
 if not shutil.which("ffmpeg"): return False
 p=await asyncio.create_subprocess_exec("ffmpeg","-y","-i",src,"-c:a","libopus","-ac","1","-ar","48000","-b:a","32k",dest,stdout=pipe,stderr=pipe)
 await p.communicate()
 return p.returncode==0 and os.path.exists(dest)

async def length(path):
 try:
  p=await asyncio.create_subprocess_exec("ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",path,stdout=pipe,stderr=pipe)
  out,_=await p.communicate()
  if p.returncode==0: return float(out.decode().strip())
 except Exception: pass

async def wave(path):
 raw=path+".raw.pcm"
 try:
  p=await asyncio.create_subprocess_exec("ffmpeg","-y","-i",path,"-f","u8","-ac","1","-ar","8000",raw,stdout=pipe,stderr=pipe)
  await p.communicate()
  if p.returncode!=0 or not os.path.exists(raw): return None
  data=open(raw,"rb").read()
  os.remove(raw)
  if not data: return None
  a=[abs(b-128) for b in data]
  size=max(1,len(a)//100)
  bk=[max(a[i:i+size]) for i in range(0,len(a),size)][:100]
  top=max(bk) or 1
  return base64.b64encode(bytes(min(255,int(v/top*255)) for v in bk)).decode()
 except Exception:
  try: os.remove(raw)
  except Exception: pass

async def send_vm(s,cid,path,dur,wf):
 name="voice-message.ogg"
 h={"Authorization":token,"Content-Type":"application/json"}
 t=aiohttp.ClientTimeout(total=30)
 try:
  async with s.post(f"{api}/channels/{cid}/attachments",headers=h,json={"files":[{"filename":name,"file_size":os.path.getsize(path),"id":"0"}]},timeout=t) as r:
   if r.status!=200:
    print(f"reserve failed {r.status} {await r.text()}")
    return False
   info=(await r.json()).get("attachments",[None])[0]
  if not info:
   print("no attachment info back")
   return False
  async with s.put(info["upload_url"],data=open(path,"rb").read(),headers={"Content-Type":"audio/ogg"},timeout=t) as r:
   if r.status not in (200,201,204):
    print(f"upload failed {r.status}")
    return False
  body={"content":"","flags":8192,"attachments":[{"id":"0","filename":name,"uploaded_filename":info["upload_filename"],"duration_secs":dur,"waveform":wf}]}
  async with s.post(f"{api}/channels/{cid}/messages",headers=h,json=body,timeout=t) as r:
   if r.status not in (200,201):
    print(f"send failed {r.status} {await r.text()}")
    return False
   return True
 except Exception as e:
  print(e)
  return False

class sbot(discord.Client):
 session=None

 async def on_ready(self):
  if self.session is None: self.session=aiohttp.ClientSession()
  print(f"Logged in as {self.user} ({self.user.id})")
  for c in watch:
   print(f"watching {c}" if self.get_channel(c) else f"cant find channel {c}, wont work there")

 async def push(self,cid,fetch,label):
  with tempfile.TemporaryDirectory() as tmp:
   raw=os.path.join(tmp,"yt_audio")
   ogg=os.path.join(tmp,"preview.ogg")
   if not await fetch(raw): return print(f"download failed {label!r}")
   if not await to_ogg(raw,ogg): return print(f"convert failed {label!r}")
   dur=await length(ogg) or 30.0
   wf=await wave(ogg) or base64.b64encode(bytes([128]*20)).decode()
   if not await send_vm(self.session,cid,ogg,dur,wf): print(f"send failed {label!r}")

 async def on_message(self,message):
  try:
   if message.author.id==self.user.id or getattr(message.author,"bot",False): return
   if message.channel.id not in watch or not (message.content or "").strip(): return
   if self.session is None: self.session=aiohttp.ClientSession()
   m=yt_re.search(message.content)
   if m:
    url=m.group(0)
    return await self.push(message.channel.id,lambda d:grab(url,d,"duration < 600"),url)
   q=await songq(self.session,message.content)
   if q: await self.push(message.channel.id,lambda d:dl(q,d),q)
  except Exception as e: print(e)

 async def close(self):
  if self.session:
   try: await self.session.close()
   except Exception: pass
  await super().close()

if not groqk: raise SystemExit("API KEY IS MISSING. input a valid api key and try again.")
if not shutil.which("ffmpeg"): raise SystemExit("ffmpeg is NOT FOUND ON PATH, input a valid path to ffmpeg and try again.")
sbot(chunk_guilds_at_startup=False).run(token)
