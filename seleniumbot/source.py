import discord, asyncio, io, os, re, time, sys, json, base64, shutil, subprocess, tempfile, gc, traceback
from discord.ext import commands
from urllib.parse import urlparse
from PIL import Image, ImageDraw, ImageFont
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys

bot=commands.Bot(command_prefix="!",self_bot=False) # i didnt have time to realize such humble mistake...
lock=asyncio.Lock()
prefix='!'
W=1920; H=1200; M=34
bp=os.path.join(os.getenv("PREFIX","/data/data/com.termux/files/usr"),"bin")
chrome=os.getenv("CHROME_PATH") or os.path.join(bp,"chromium-browser")
driverpath=os.getenv("CHROMEDRIVER_PATH") or os.path.join(bp,"chromedriver")
state={"driver":None,"cursor":None,"opened":False,"last":None}
keys={"enter":Keys.ENTER,"tab":Keys.TAB,"escape":Keys.ESCAPE,"esc":Keys.ESCAPE,"backspace":Keys.BACKSPACE,"delete":Keys.DELETE,"space":Keys.SPACE,"up":Keys.ARROW_UP,"down":Keys.ARROW_DOWN,"left":Keys.ARROW_LEFT,"right":Keys.ARROW_RIGHT,"pageup":Keys.PAGE_UP,"pagedown":Keys.PAGE_DOWN,"home":Keys.HOME,"end":Keys.END}

def frame(png,cursor=None):
  iw=W-2*M; ih=H-2*M
  ss=Image.open(io.BytesIO(png)).convert("RGB").resize((iw,ih),Image.LANCZOS)
  canvas=Image.new("RGB",(W,H),(0,0,0))
  canvas.paste(ss,(M,M))
  over=Image.new("RGBA",canvas.size,(0,0,0,0))
  od=ImageDraw.Draw(over)
  cx=M+iw//2; cy=M+ih//2
  od.line([(cx,M),(cx,M+ih-1)],fill=(255,0,90,150),width=1)
  od.line([(M,cy),(M+iw-1,cy)],fill=(255,0,90,150),width=1)
  canvas=Image.alpha_composite(canvas.convert("RGBA"),over).convert("RGB")
  d=ImageDraw.Draw(canvas)
  if cursor!=None:
    px=M+round(cursor[1]/1000*(iw-1))
    py=M+round(cursor[0]/1000*(ih-1))
    shape=[(0,0),(0,17),(4,13),(7,20),(10,19),(7,12),(12,12)]
    pts=[]
    for a,b in shape: pts.append((px+a,py+b))
    d.polygon(pts,fill=(255,255,255),outline=(0,0,0))
    d.ellipse([px-3,py-3,px+3,py+3],fill=(0,0,0),outline=(255,255,255))
  font=ImageFont.load_default(size=12)
  white=(255,255,255); grey=(150,150,150)
  for v in range(0,1001,50):
    big=(v%100==0)
    t=7 if big else 3
    x=M+round(v/1000*(iw-1)); y=M+round(v/1000*(ih-1))
    c=white if big else grey
    d.line([(x,M-t),(x,M-1)],fill=c); d.line([(x,M+ih),(x,M+ih+t-1)],fill=c)
    d.line([(M-t,y),(M-1,y)],fill=c); d.line([(M+iw,y),(M+iw+t-1,y)],fill=c)
    if big:
      lx=min(max(x,14),W-14); ly=min(max(y,7),H-7)
      d.text((lx,10),str(v),fill=white,font=font,anchor="mm"); d.text((lx,H-10),str(v),fill=white,font=font,anchor="mm")
      d.text((M-10,ly),str(v),fill=white,font=font,anchor="rm"); d.text((W-M+10,ly),str(v),fill=white,font=font,anchor="lm")
  out=io.BytesIO()
  canvas.save(out,format="PNG"); out.seek(0)
  return out

def get_driver():
  if state["driver"]!=None: return state["driver"]
  opts=Options()
  for a in ["--headless=new","--no-sandbox","--disable-gpu","--disable-dev-shm-usage","--hide-scrollbars","--window-size=%d,%d"%(W,H)]: opts.add_argument(a)
  opts.page_load_strategy='eager'
  if os.path.exists(chrome): opts.binary_location=chrome
  if os.path.exists(driverpath): driver=webdriver.Chrome(service=Service(driverpath),options=opts)
  else: driver=webdriver.Chrome(options=opts)
  driver.set_page_load_timeout(30); driver.set_window_size(W,H)
  iw,ih=driver.execute_script("return [window.innerWidth, window.innerHeight]")
  driver.set_window_size(W+(W-iw),H+(H-ih))
  state["driver"]=driver
  return driver

def size(driver): return driver.execute_script("return [window.innerWidth, window.innerHeight]")
def mouse(driver,t,x,y,**extra): driver.execute_cdp_cmd("Input.dispatchMouseEvent",{"type":t,"x":x,"y":y,**extra})

def do_goto(url):
  get_driver().get(url)
  state["opened"]=True; state["cursor"]=None; state["last"]=url

def do_click(yv,xv):
  driver=get_driver()
  w,h=size(driver)
  px=round(xv/1000*(w-1)); py=round(yv/1000*(h-1))
  state["cursor"]=(yv,xv)
  mouse(driver,"mouseMoved",px,py)
  mouse(driver,"mousePressed",px,py,button="left",clickCount=1); mouse(driver,"mouseReleased",px,py,button="left",clickCount=1)

def do_scroll(delta):
  driver=get_driver(); w,h=size(driver)
  mouse(driver,"mouseWheel",w//2,h//2,deltaX=0,deltaY=delta)

def do_type(text): ActionChains(get_driver()).send_keys(text).perform()
def do_key(name): ActionChains(get_driver()).send_keys(keys.get(name.lower(),name)).perform()

def do_nav(kind):
  driver=get_driver()
  if kind=="back": driver.back()
  elif kind=="forward": driver.forward()
  else: driver.refresh()

def grab_png(): return get_driver().get_screenshot_as_png()

def grab_gif(seconds): # how the actual fuck did i understand this
  driver=get_driver(); w,h=size(driver)
  target=8; gap=1.0/target
  frames=[]; stamps=[]
  begin=time.time()
  while time.time()-begin<seconds:
    start=time.time()
    r=driver.execute_cdp_cmd("Page.captureScreenshot",{"format":"jpeg","quality":50,"optimizeForSpeed":True})
    frames.append(base64.b64decode(r["data"])); stamps.append(time.time()-begin)
    wait=gap-(time.time()-start)
    if wait>0: time.sleep(wait)
  elapsed=time.time()-begin
  fps=max(1,round(len(frames)/elapsed,2))
  print(f"recorded {len(frames)} frames in {elapsed:.1f}s ({fps} fps)")
  if shutil.which("ffmpeg"):
    raw=b"".join(frames)
    for width in (640,480,320):
      tmp=tempfile.NamedTemporaryFile(suffix=".gif",delete=False); tmp.close()
      try:
        vf=f"scale={width}:-1:flags=bilinear,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle"
        cmd=["ffmpeg","-y","-loglevel","error","-f","image2pipe","-framerate",str(fps),"-c:v","mjpeg","-i","-","-vf",vf,"-loop","0","-threads","2",tmp.name]
        p=subprocess.run(cmd,input=raw,capture_output=True,timeout=120)
        sz=os.path.getsize(tmp.name)
        if p.returncode==0 and 0<sz<9500000:
          f=open(tmp.name,"rb"); buf=f.read(); f.close()
          out=io.BytesIO(buf); out.seek(0)
          os.remove(tmp.name)
          return out,"clip.gif"
        print(f"gif at {width}px: rc={p.returncode} size={sz}",p.stderr.decode(errors="ignore")[-200:])
      except Exception as e: print("ffmpeg error:",e)
      if os.path.exists(tmp.name):
        try: os.remove(tmp.name)
        except Exception: pass
  imgs=[]
  for f in frames: imgs.append(Image.open(io.BytesIO(f)).convert("RGB").resize((960,600),Image.LANCZOS))
  durs=[]
  for i in range(len(stamps)-1): durs.append(max(20,int((stamps[i+1]-stamps[i])*1000)))
  durs.append(int(1000/fps))
  out=io.BytesIO()
  imgs[0].save(out,format="GIF",save_all=True,append_images=imgs[1:],duration=durs,loop=0); out.seek(0)
  return out,"clip.gif"

async def send_shot(channel):
  await asyncio.sleep(0.8)
  png=await asyncio.to_thread(grab_png); img=await asyncio.to_thread(frame,png,state["cursor"])
  await channel.send(file=discord.File(img,filename="ss.png"))
  img.close()

@bot.event
async def on_ready():
  print(f"successfully started as {bot.user} ({bot.user.id})")
  print("chrome =",chrome); print("chromedriver =",driverpath)
  if not os.path.exists(chrome): print("CHROME not found")
  if not os.path.exists(driverpath): print("CHROMEDRIVER not found")

async def run_cmd(ctx,cmd,arg):
  if cmd!="ss" and not state["opened"]:
    print(f"rejected {cmd}: no page open, use !ss [url] first"); await ctx.channel.send("no page open, use !ss [url] first"); return
  if cmd=="ss":
    if not arg:
      print(f"rejected {cmd}: usage: !ss [url], example: !ss example.com"); await ctx.channel.send("usage: !ss [url], example: !ss example.com"); return
    if re.search(r"\s",arg) or "<" in arg or ">" in arg:
      print(f"rejected {cmd}: that doesn't look like a url, usage: !ss example.com"); await ctx.channel.send("that doesn't look like a url, usage: !ss example.com"); return
    url=arg if re.match(r"^https?://",arg,re.I) else "https://"+arg
    host=urlparse(url).hostname
    if not host or ("." not in host and host!="localhost"):
      print(f"rejected {cmd}: that doesn't look like a url, usage: !ss example.com"); await ctx.channel.send("that doesn't look like a url, usage: !ss example.com"); return
  elif cmd=="click":
    nums=re.findall(r"-?\d+(?:\.\d+)?",arg)
    if len(nums)!=2 or re.sub(r"-?\d+(?:\.\d+)?","",arg).strip():
      print(f"rejected {cmd}: usage: !click [top-bottom] [left-right], example: !click 240 300"); await ctx.channel.send("usage: !click [top-bottom] [left-right], example: !click 240 300"); return
    yv=float(nums[0]); xv=float(nums[1])
    if not (0<=yv<=1000 and 0<=xv<=1000):
      print(f"rejected {cmd}: click values must be between 0 and 1000"); await ctx.channel.send("click values must be between 0 and 1000"); return
  elif cmd=="scroll":
    word=arg.lower().split()
    if not word or word[0] not in ("up","down") or len(word)>2 or (len(word)==2 and not word[1].isdigit()):
      print(f"rejected {cmd}: usage: !scroll up/down [pixels], example: !scroll down 800"); await ctx.channel.send("usage: !scroll up/down [pixels], example: !scroll down 800"); return
    amount=int(word[1]) if len(word)==2 else 600
    if word[0]=="up": amount=-amount
  elif cmd=="type":
    if not arg:
      print(f"rejected {cmd}: usage: !type [text]"); await ctx.channel.send("usage: !type [text]"); return
  elif cmd=="key":
    if not arg or " " in arg or (arg.lower() not in keys and len(arg)!=1):
      msg="usage: !key [name], names: "+", ".join(sorted(keys))+" or one character"
      print(f"rejected {cmd}: {msg}"); await ctx.channel.send(msg); return
  elif cmd=="record":
    if arg and not arg.isdigit():
      print(f"rejected {cmd}: usage: !record [seconds 1-15]"); await ctx.channel.send("usage: !record [seconds 1-15]"); return
  async with lock:
    try:
      await asyncio.to_thread(get_driver)
      if cmd=="ss": await asyncio.to_thread(do_goto,url)
      elif cmd=="click": await asyncio.to_thread(do_click,yv,xv)
      elif cmd=="scroll": await asyncio.to_thread(do_scroll,amount)
      elif cmd=="type": await asyncio.to_thread(do_type,arg)
      elif cmd=="key": await asyncio.to_thread(do_key,arg)
      elif cmd in ("back","forward","reload"): await asyncio.to_thread(do_nav,cmd)
      if cmd=="record":
        secs=max(1,min(15,int(arg) if arg else 8))
        clip,name=await asyncio.to_thread(grab_gif,secs)
        await ctx.channel.send(file=discord.File(clip,filename=name))
        clip.close(); del clip; gc.collect()
      else: await send_shot(ctx.channel)
    except Exception as e:
      traceback.print_exc(); print(e)
      await ctx.channel.send("Error, check console")

@bot.event
async def on_command(ctx): print(f"saw message from {ctx.author} ({ctx.author.id}): {ctx.message.content[:80]!r}")

@bot.event
async def on_command_error(ctx,error):
  if isinstance(error,commands.CommandNotFound):
    print(f"unknown command {ctx.message.content[:40]!r}"); return
  traceback.print_exception(type(error),error,error.__traceback__); print(error)
  await ctx.channel.send("Error, check console")

@bot.command(name="ss",help="open a website and screenshot it",usage="[url]")
async def shot_cmd(ctx,*,arg=""): await run_cmd(ctx,"ss",arg)
@bot.command(name="view",help="screenshot current page")
async def view_cmd(ctx,*,arg=""): await run_cmd(ctx,"view",arg)
@bot.command(name="click",help="click at a point on ruler (0-1000 each)",usage="[top-bottom] [left-right]")
async def click_cmd(ctx,*,arg=""): await run_cmd(ctx,"click",arg)
@bot.command(name="scroll",help="scroll page",usage="up/down [pixels]")
async def scroll_cmd(ctx,*,arg=""): await run_cmd(ctx,"scroll",arg)
@bot.command(name="type",help="type text into focused field",usage="[text]")
async def type_cmd(ctx,*,arg=""): await run_cmd(ctx,"type",arg)
@bot.command(name="key",help="press a key",usage="[name]")
async def key_cmd(ctx,*,arg=""): await run_cmd(ctx,"key",arg)
@bot.command(name="back",help="go back one page")
async def back_cmd(ctx,*,arg=""): await run_cmd(ctx,"back",arg)
@bot.command(name="forward",help="go forward one page")
async def forward_cmd(ctx,*,arg=""): await run_cmd(ctx,"forward",arg)
@bot.command(name="reload",help="reload page")
async def reload_cmd(ctx,*,arg=""): await run_cmd(ctx,"reload",arg)
@bot.command(name="record",help="send short clip as a gif",usage="[seconds]")
async def record_cmd(ctx,*,arg=""): await run_cmd(ctx,"record",arg) # absolute spaghetti

token="token"
bot.run(token)
