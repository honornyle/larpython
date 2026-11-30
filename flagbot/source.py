import discord, asyncio, difflib, random, traceback, json, os, re
from discord.ext import commands
import time as tm

rng = random.Random()

token = "token"
ownerid = 1085494937514160198

bdir = os.path.dirname(os.path.abspath(__file__))
fpath = os.path.join(bdir, "flag.json"); spath = os.path.join(bdir, "scores.json")
tpath = os.path.join(bdir, 'teams.json')

bot = commands.Bot(command_prefix="!")

with open(fpath, "r", encoding="utf-8") as f: flags = json.load(f)
totflags = len(flags)
games = {}

def err(w, e):
  print(f"[error] {w} {e}"); traceback.print_exc()

def getscores():
  if not os.path.exists(spath): return {}
  try:
    with open(spath, "r", encoding="utf-8") as f: return json.load(f)
  except Exception as e:
    err("loadscores", e); return {}

def savescores(s):
  try:
    with open(spath, "w", encoding="utf-8") as f: json.dump(s, f, indent=2)
  except Exception as e: err("savescores", e)

def fixteam(td):
  td.setdefault("members", []); td.setdefault("flagspertable", 260); td.setdefault("tablesperchair", 5)
  td.setdefault("owner", None); td.setdefault("isapply", False)
  td.setdefault("banned", []); td.setdefault("pendingreqs", [])
  return td

def getteams():
  if not os.path.exists(tpath):
    ex = {"team alpha": {"members": [123456789012345678, 234567890123456789]}, "team beta": {"members": [345678901234567890]}}
    for td in ex.values(): fixteam(td)
    saveteams(ex); return ex
  try:
    with open(tpath, "r", encoding="utf-8") as f: t = json.load(f)
    for td in t.values(): fixteam(td)
    return t
  except Exception as e:
    err("loadteams", e)
    return {}

def saveteams(t):
  try:
    with open(tpath, "w", encoding="utf-8") as f: json.dump(t, f, indent=2)
  except Exception as e: err("saveteams", e)

getteams()

def has(lst, uid): return str(uid) in [str(x) for x in lst]

def findteam(teams, name): return next((k for k in teams if k.lower() == name.lower()), None)

def uteams(teams, uid):
  m = []
  for tn, td in teams.items():
    if has(td.get("members", []), uid): m.append(tn)
  return m

def ownedteam(teams, uid):
  for tn, td in teams.items():
    o = td.get("owner")
    if o != None and str(o) == str(uid): return tn
  return None

def uentry(scores, uid, gid):
  e = scores.setdefault(str(uid), {})
  e.setdefault("flagsguessed", 0); e.setdefault("roundsplayed", 0); e.setdefault("failedguesses", 0)
  e.setdefault("guildstats", {}); e.setdefault("team", None); e.setdefault("totalguesstime", 0.0)
  e["guildstats"].setdefault(str(gid), {"flagsguessed": 0, "roundsplayed": 0})
  return e

prefixes = ["the republic of the", "the democratic republic of the", "the kingdom of the", "the federal republic of the", "the united republic of the", "republic of the", "democratic republic of the", "kingdom of the", "federal republic of the", "islamic republic of the", "people's republic of the", "democratic people's republic of", "democratic socialist republic of", "plurinational state of", "bolivarian republic of", "oriental republic of", "co-operative republic of", "independent state of", "grand duchy of", "principality of", "sultanate of", "hashemite kingdom of", "commonwealth of the", "commonwealth of", "federative republic of", "islamic republic of", "people's republic of", "democratic republic of", "socialist republic of", "arab republic of", "united republic of", "republic of", "kingdom of", "federal republic of", "state of", "united mexican states", "united states of", "united kingdom of", "territory of", "collectivity of", "bailiwick of", "special administrative region of"]
prefixes.sort(key=len, reverse=True)

aliases = {"united states of america": ["united states", "america"], "united mexican states": ["mexico"], "democratic people's republic of korea": ["north korea"], "republic of korea": ["south korea"],
  "united kingdom of great britain and northern ireland": ["uk", "united kingdom", "britain"], "russian federation": ["russia"],
  "islamic republic of iran": ["iran"], "syrian arab republic": ["syria"], "lao people's democratic republic": ["laos"], "hellenic republic": ["greece"], "swiss confederation": ["switzerland"]}

def cleanname(txt):
  r = txt
  if r.endswith(" special administrative region of china"): r = r[:-len(" special administrative region of china")].strip()
  for p in prefixes:
    if r.startswith(p + " "):
      r = r[len(p):].strip(); break
  return r.strip()

def closeenough(g, t):
  if not g or not t: return False
  if g == t: return True
  if len(g) >= 5 and (g in t or t in g): return True
  if len(t) <= 3: return False
  return difflib.SequenceMatcher(None, g, t).ratio() >= 0.82

def checkguess(g, ans):
  g = g.strip().lower(); ans = ans.strip().lower()
  if not g: return False
  if closeenough(g, ans): return True
  for al in aliases.get(ans, []):
    if closeenough(g, al): return True
  sh = cleanname(ans).split(" and ")[0].split(",")[0].strip()
  if sh and sh != ans and closeenough(g, sh): return True
  return False

def nearany(g):
  gn = g.strip().lower()
  if not gn: return False
  for c in flags.values():
    if checkguess(gn, c): return True
  return False

def comptables(fg, fpt=260):
  d = min(fpt, totflags)
  return (fg // d) if d > 0 else 0

def compacc(e):
  rp = e.get("roundsplayed", 0)
  return (e.get("flagsguessed", 0) / rp * 100) if rp > 0 else 0.0

def compwps(e):
  tt = e.get("totalguesstime", 0.0); fg = e.get("flagsguessed", 0)
  return (fg / tt) if (tt > 0 and fg > 0) else 0.0

def flagdisp(fg): return f"{fg}" if fg >= totflags else f"{fg}/{totflags}"

def ttotals(scores, td, gid):
  tf = 0; tfail = 0; tr = 0
  for uid in td.get("members", []):
    e = uentry(scores, uid, gid)
    tf += e.get("flagsguessed", 0); tfail += e.get("failedguesses", 0); tr += e.get("roundsplayed", 0)
  tbl = comptables(tf, td.get("flagspertable", 260)); chairs = tbl // td.get("tablesperchair", 5)
  acc = (tf / tr * 100) if tr > 0 else 0.0
  return {"flags": tf, "failed": tfail, "rounds": tr, "tables": tbl, "chairs": chairs, "accuracy": acc}

def grank(scores, uid):
  rk = sorted(scores.items(), key=lambda kv: (-kv[1].get("flagsguessed", 0), -kv[1].get("roundsplayed", 0), kv[0]))
  for i, (k, _) in enumerate(rk, start=1):
    if k == str(uid): return i
  return None

def srank(scores, uid, gid):
  g = str(gid); ent = []
  for k, v in scores.items():
    gs = v.get("guildstats", {}).get(g)
    if gs != None: ent.append((k, gs.get("flagsguessed", 0), gs.get("roundsplayed", 0)))
  ent.sort(key=lambda kv: (-kv[1], -kv[2], kv[0]))
  for i, (k, _, _) in enumerate(ent, start=1):
    if k == str(uid): return i
  return None

def flush(game, gid):
  pf = game.get("pendingfailed"); pr = game.get("pendingrounds")
  if not pf and not pr: return
  scores = getscores()
  if pf:
    for uid, c in pf.items(): uentry(scores, uid, gid)["failedguesses"] += c
  if pr:
    for uid in pr:
      e = uentry(scores, uid, gid); e["roundsplayed"] += 1; e["guildstats"][str(gid)]["roundsplayed"] += 1
  savescores(scores); game["pendingfailed"] = {}; game["pendingrounds"] = set()

async def runround(ch, game):
  try:
    while True:
      gid = ch.guild.id if ch.guild else ch.id
      flush(game, gid)
      game["round"] += 1
      if game["round"] > game["totrounds"] or game["qidx"] >= len(game["flagqueue"]):
        games.pop(ch.id, None)
        parts = game.get("participants", {})
        if not parts: await ch.send("game has ended no one guessed any flags")
        else:
          rk = sorted(parts.items(), key=lambda kv: kv[1], reverse=True)
          await ch.send("\n".join(["game has ended participants"] + [f"<@{uid}> {fl}" for uid, fl in rk]))
        return
      emo, ctry = game["flagqueue"][game["qidx"]]; game["qidx"] += 1
      game["curans"] = ctry; game["curemo"] = emo
      game["waiting"] = True; game["tried"] = set(); game["doneev"] = asyncio.Event()
      await ch.send(f"⏰{game['time']} round {game['round']}\nwhat is this flag called {emo}")
      rs = tm.monotonic(); game["rstart"] = rs
      solved = True
      try: await asyncio.wait_for(game["doneev"].wait(), timeout=max((rs + game["time"]) - tm.monotonic(), 0.0))
      except asyncio.TimeoutError: solved = False
      if ch.id not in games: return
      if solved:
        await asyncio.sleep(3)
        if ch.id not in games: return
        continue
      game["waiting"] = False
      await ch.send("nobody got it correct moving on to the next round in 5 seconds")
      await asyncio.sleep(5)
      if ch.id not in games: return
  except Exception as e:
    err("runround", e); games.pop(ch.id, None)

@bot.command(name="gtf")
async def gtf(ctx, time: str = None, rounds: str = None):
  if time == None or rounds == None:
    await ctx.send("usage !gtf time rounds"); return
  try: secs = int(time); tr = int(rounds)
  except ValueError:
    await ctx.send("time and rounds have to be numbers bud"); return
  if ctx.channel.id in games:
    await ctx.send("a game is already running in this fuckass channel"); return
  fq = list(flags.items()); rng.shuffle(fq)
  game = {"round": 0, "totrounds": tr, "time": secs, "curans": None, "waiting": False, "tried": set(), "flagqueue": fq, "qidx": 0, "participants": {}}
  games[ctx.channel.id] = game
  await runround(ctx.channel, game)

@bot.command(name="inv")
async def inv(ctx, member: str = None):
  if member != None:
    if not member.isdigit():
      await ctx.send("that doesnt FUCKING look like a correct user or mention"); return
    tid = int(member)
  else: tid = ctx.author.id
  scores = getscores(); gid = ctx.guild.id if ctx.guild else ctx.channel.id
  e = uentry(scores, tid, gid)
  gp = srank(scores, tid, gid); gl = grank(scores, tid)
  teams = getteams(); mt = uteams(teams, tid)
  msg = (f"guild position {gp if gp else 'none'}\nglobal {gl if gl else 'none'}\naccuracy {compacc(e):.1f}%\nflags {flagdisp(e.get('flagsguessed', 0))}\ntables {comptables(e.get('flagsguessed', 0))}\nfailed guesses {e.get('failedguesses', 0)}\nwps {compwps(e):.2f}\nteam {', '.join(mt) if mt else 'none'}")
  for tn in mt:
    tot = ttotals(scores, teams[tn], gid)
    msg += f"\n{tn} team flags {flagdisp(tot['flags'])}\n{tn} team tables {tot['tables']}"
  savescores(scores); await ctx.send(msg)

@bot.command(name="team")
async def teamcmd(ctx, *, teamname: str = None):
  teams = getteams()
  if teamname == None:
    await ctx.send("usage !team teamname"); return
  tk = findteam(teams, teamname)
  if tk == None:
    await ctx.send("team not found"); return
  gid = ctx.guild.id if ctx.guild else ctx.channel.id; scores = getscores()
  tot = ttotals(scores, teams[tk], gid)
  gtot = []; stot = []
  for k, v in teams.items():
    ml = v.get("members", [])
    gtot.append((k, sum(uentry(scores, uid, gid).get("flagsguessed", 0) for uid in ml)))
    stot.append((k, sum(uentry(scores, uid, gid).get("guildstats", {}).get(str(gid), {}).get("flagsguessed", 0) for uid in ml)))
  gtot.sort(key=lambda kv: kv[1], reverse=True); stot.sort(key=lambda kv: kv[1], reverse=True)
  gpos = next((i + 1 for i, (k, _) in enumerate(gtot) if k == tk), None)
  spos = next((i + 1 for i, (k, _) in enumerate(stot) if k == tk), None)
  savescores(scores)
  await ctx.send(f"guild position {spos if spos else 'none'}\nglobal {gpos if gpos else 'none'}\nflags {flagdisp(tot['flags'])}\ntables {tot['tables']}\nchairs {tot['chairs']}\naccuracy {tot['accuracy']:.1f}%\nfailed guesses {tot['failed']}")

@bot.command(name="tm")
async def tmcmd(ctx, *, teamname: str = None):
  teams = getteams()
  if teamname == None:
    await ctx.send("usage !tm team"); return
  tk = next((k for k in teams if k.lower() == teamname.lower()), None)
  if tk == None:
    await ctx.send("team not found"); return
  mems = teams[tk].get("members", [])
  if not mems:
    await ctx.send("team members none"); return
  await ctx.send("team members " + " ".join(f"<@{uid}>" for uid in mems))

@bot.command(name="cancel")
async def cancel(ctx):
  game = games.pop(ctx.channel.id, None)
  if game == None:
    await ctx.send("no game is running in this FUCKING channel"); return
  ev = game.get("doneev")
  if ev != None: ev.set()
  await ctx.send("game cancelled")

@bot.command(name="teamc")
async def teamc(ctx, *, args: str = None):
  if ctx.author.id != ownerid:
    await ctx.send("you are not FUCKING allowed to use this command"); return
  if args == None:
    await ctx.send("usage !teamc name assign"); return
  parts = args.rsplit(None, 1)
  if len(parts) != 2:
    await ctx.send("usage !teamc name assign"); return
  name, owner = parts[0].strip().lower(), parts[1].strip()
  m = re.search(r"\d+", owner)
  if not m:
    await ctx.send("i couldnt find a valid id dude sorry"); return
  oid = int(m.group()); teams = getteams()
  if findteam(teams, name):
    await ctx.send("a team with that name already exists"); return
  teams[name] = fixteam({"members": [oid], "owner": oid})
  saveteams(teams); await ctx.send(f"assigned <@{oid}> to {name}")

@bot.command(name="teamset")
async def teamset(ctx, isapply: str = None):
  teams = getteams(); ot = ownedteam(teams, ctx.author.id)
  if ot == None:
    await ctx.send("you do NOT own a team"); return
  if isapply == None or isapply.strip().lower() not in ("true", "false"):
    await ctx.send("usage !teamset isapply\nisapply is true or false"); return
  val = isapply.strip().lower()
  teams[ot]["isapply"] = (val == "true")
  saveteams(teams); await ctx.send(f"{ot} isapply set to {val}")

@bot.command(name="join")
async def join(ctx, *, teamname: str = None):
  if teamname == None:
    await ctx.send("usage !join teamname"); return
  teams = getteams()
  tk = findteam(teams, teamname)
  if tk == None:
    await ctx.send("team not found"); return
  td = teams[tk]; uid = ctx.author.id
  if td.get("isapply", False):
    await ctx.send(f"{tk} requires approval to join so use !joinreq {tk}"); return
  if has(td.get("banned", []), uid):
    await ctx.send("you are BANNED from this team"); return
  if has(td.get("members", []), uid):
    await ctx.send("you are already in this team"); return
  td["members"].append(uid)
  saveteams(teams); await ctx.send(f"joined {tk}")

@bot.command(name="joinreq")
async def joinreq(ctx, *, teamname: str = None):
  if teamname == None:
    await ctx.send("usage !joinreq teamname"); return
  teams = getteams()
  tk = next((k for k in teams if k.lower() == teamname.lower()), None)
  if tk == None:
    await ctx.send("team not found"); return
  td = teams[tk]; uid = ctx.author.id
  if not td.get("isapply", False):
    await ctx.send(f"{tk} doesnt need approval just use !join {tk}"); return
  if has(td.get("banned", []), uid):
    await ctx.send("you are BANNED from this team"); return
  if has(td.get("members", []), uid):
    await ctx.send("you are already in this team"); return
  if has(td.get("pendingreqs", []), uid):
    await ctx.send("you already have a pending request for this team"); return
  td["pendingreqs"].append(uid)
  saveteams(teams); await ctx.send(f"requested to join {tk} waiting on owner approval")

@bot.command(name="teamapprove")
async def teamapprove(ctx, userid: str = None):
  teams = getteams(); ot = ownedteam(teams, ctx.author.id)
  if ot == None:
    await ctx.send("you do NOT own a team"); return
  if userid == None:
    await ctx.send("usage !teamapprove idofuser"); return
  m = re.search(r"\d+", userid)
  if not m:
    await ctx.send("invalid user id"); return
  tid = int(m.group()); td = teams[ot]
  if not has(td["pendingreqs"], tid):
    await ctx.send("that user has no pending request for your team personally i would bury myself deep if this was me"); return
  td["pendingreqs"] = [p for p in td["pendingreqs"] if str(p) != str(tid)]
  if not has(td["members"], tid): td["members"].append(tid)
  saveteams(teams); await ctx.send(f"approved <@{tid}> for {ot}")

@bot.command(name="teamban")
async def teamban(ctx, userid: str = None):
  teams = getteams(); ot = ownedteam(teams, ctx.author.id)
  if ot == None:
    await ctx.send("you do NOT own a team"); return
  if userid == None:
    await ctx.send("usage !teamban id"); return
  m = re.search(r"\d+", userid)
  if not m:
    await ctx.send("invalid user id"); return
  tid = int(m.group()); td = teams[ot]
  if has(td["banned"], tid):
    await ctx.send("that user is already banned from your team boohooo"); return
  td["banned"].append(tid)
  td["members"] = [x for x in td["members"] if str(x) != str(tid)]
  td["pendingreqs"] = [p for p in td["pendingreqs"] if str(p) != str(tid)]
  saveteams(teams); await ctx.send(f"banned <@{tid}> from {ot} so harsh dude")

@bot.command(name="teamunban")
async def teamunban(ctx, userid: str = None):
  teams = getteams(); ot = ownedteam(teams, ctx.author.id)
  if ot == None:
    await ctx.send("you do NOT own a team"); return
  if userid == None:
    await ctx.send("usage !teamunban id"); return
  m = re.search(r"\d+", userid)
  if not m:
    await ctx.send("invalid user id"); return
  tid = int(m.group()); td = teams[ot]
  if not has(td["banned"], tid):
    await ctx.send("that user is not banned from your team"); return
  td["banned"] = [b for b in td["banned"] if str(b) != str(tid)]
  saveteams(teams); await ctx.send(f"unbanned <@{tid}> from {ot}")

@bot.event
async def on_message(message):
  if message.content: message.content = re.sub(r'<@!?(\d+)>', r'\1', message.content)
  try:
    if message.author == bot.user: return
    game = games.get(message.channel.id)
    if game and game.get("waiting") and game.get("curans"):
      gid = message.guild.id if message.guild else message.channel.id
      if checkguess(message.content, game["curans"]):
        game["waiting"] = False
        el = max(tm.monotonic() - game.get("rstart", tm.monotonic()), 0.0)
        scores = getscores(); e = uentry(scores, message.author.id, gid)
        e["flagsguessed"] += 1; e["roundsplayed"] += 1; e["totalguesstime"] += el
        e["guildstats"][str(gid)]["flagsguessed"] += 1; e["guildstats"][str(gid)]["roundsplayed"] += 1
        savescores(scores)
        parts = game.setdefault("participants", {}); uid = str(message.author.id)
        parts[uid] = parts.get(uid, 0) + 1
        await message.channel.send(f"{message.author.mention} got it correct it was {game['curans']}, round {game['round'] + 1} in 3 seconds")
        ev = game.get("doneev")
        if ev != None: ev.set()
        return
      elif nearany(message.content) and message.author.id not in game["tried"]:
        pf = game.setdefault("pendingfailed", {})
        pf[message.author.id] = pf.get(message.author.id, 0) + 1
        game["tried"].add(message.author.id)
        game.setdefault("pendingrounds", set()).add(message.author.id)
    await bot.process_commands(message)
  except Exception as e:
    err("on_message", e)

bot.run(token)
