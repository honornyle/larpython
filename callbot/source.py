import discord, aiohttp
from discord.ext import commands
from logging import basicConfig, INFO
from asyncio import sleep
from random import choice
from time import monotonic
from json import load, dump, JSONDecodeError
from io import BytesIO
from os import path

token = "token" # YOUR ACCOUNT TOKEN FOR THE LOVE OF GOD

basicConfig(level=INFO) # ignore

slist = 'server_list.json' # the server list, please input valid server or channel ids so that it can pick one
callcd = 10 # call cooldown for every time someone uses it (only for the person that used the commands)
channelcd = 20 # call cooldown for the whole channel
ratelimitcd = 0.5 # cooldown for sending too many messages in a row
maxfilesize = 20 * 1024 * 1024 # file size limit
ratelimithandler = "You're being ratelimited, try again in a few seconds!" # ratelimit message


def loadcall():
    if not path.exists(slist):
        ex = [111111111111111111, 222222222222222222, 333333333333333333]
        f = open(slist, 'w')
        dump(ex, f, indent=2)
        f.close()
        return ex
    f = open(slist)
    try:
        d = load(f)
    except JSONDecodeError:
        d = []
    f.close()
    out = []
    for x in d:
        if str(x).isdigit():
            out.append(int(x))
    return out


callslist = loadcall()

client = commands.Bot(command_prefix='!', self_bot=False)

callsactive = {}
channelpastuse = {}
calltimeuser = {}
cooldownRL = {}


async def errorhandler(ch, **kwargs):
    try:
        return await ch.send(**kwargs)
    except Exception as e:
        print('err:', ch.id, e)


async def endcall(cid, origin_text, partner_text=None):
    pid = callsactive.pop(cid, None)
    if pid != None:
        callsactive.pop(pid, None)
    now = monotonic()
    channelpastuse[cid] = now
    if pid != None:
        channelpastuse[pid] = now
    await errorhandler(client.get_channel(cid), content=origin_text)
    if pid != None:
        await errorhandler(client.get_channel(pid), content=partner_text or origin_text)


@client.event
async def on_ready():
    print(f'successfully started as user {client.user}')
    if not callslist:
        print('calls list is empty, input a server or channel id and try again.')


@client.command()
async def call(ctx):
    cid = ctx.channel.id
    if callsactive:
        await errorhandler(ctx.channel, content="Already in a call, try again later!")
        return

    now = monotonic()
    last = calltimeuser.get(ctx.author.id, 0)
    if now - last < callcd:
        await errorhandler(ctx.channel, content=ratelimithandler)
        return
    calltimeuser[ctx.author.id] = now

    opts = []
    for c in callslist:
        if c != cid and now - channelpastuse.get(c, 0) > channelcd:
            opts.append(c)
    if not opts:
        await errorhandler(ctx.channel, content="no servers available to call right now")
        return

    await errorhandler(ctx.channel, content="calling a random server...")
    await sleep(2)

    tid = choice(opts)
    target = client.get_channel(tid)
    if target == None:
        await errorhandler(ctx.channel, content="couldn't reach that server, try again")
        return

    callsactive[cid] = tid
    callsactive[tid] = cid
    channelpastuse[cid] = now
    channelpastuse[tid] = now

    await errorhandler(ctx.channel, content="A call has been made, say hi!")
    await errorhandler(target, content="A call has been made, say hi!")


@client.command()
async def hangup(ctx):
    cid = ctx.channel.id
    if not (cid in callsactive):
        await errorhandler(ctx.channel, content="this channel isn't in a call")
        return
    await endcall(cid, "You hung up on the other side.", "The other side has hung up on you!")


@client.event
async def on_message(message):
    if message.author.id == client.user.id or message.author.bot:
        return

    if message.content.startswith(client.command_prefix):
        await client.process_commands(message)
        return

    cid = message.channel.id
    if cid not in callsactive:
        return

    now = monotonic()
    last = cooldownRL.get(message.author.id, 0)
    if now - last < ratelimitcd:
        await errorhandler(message.channel, content=ratelimithandler)
        return
    cooldownRL[message.author.id] = now

    target = client.get_channel(callsactive[cid])
    if target == None:
        await endcall(cid, "the other side is unreachable, call ended")
        return

    name = message.author.display_name

    if message.attachments:
        files = []
        skipped = []
        sess = aiohttp.ClientSession()
        for a in message.attachments:
            if a.size > maxfilesize:
                skipped.append(a.filename)
                continue
            r = await sess.get(a.url)
            if r.status == 200:
                raw = await r.read()
                files.append(discord.File(BytesIO(raw), filename=a.filename))
            else:
                skipped.append(a.filename)
        await sess.close()

        lines = [f'from {name}:']
        if message.content:
            lines.append(message.content)
        if skipped:
            lines.append(f"(skipped large file:: {', '.join(skipped)})")
        sent = await errorhandler(target, content='\n'.join(lines), files=files or None)
    else:
        if not message.content:
            return
        tag = f'[{name}]({message.author.display_avatar.url})'
        sent = await errorhandler(target, content=f'{message.content}\n{tag}')

    if sent == None:
        await endcall(cid, "the other side is unreachable, call ended")


client.run(token)
