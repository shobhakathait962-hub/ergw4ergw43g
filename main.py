import os
import asyncio
import discord
from discord.ext import tasks

TOKEN = os.getenv("DISCORD_TOKEN")
VC_ID = int(os.getenv("VOICE_CHANNEL_ID", "0"))

intents = discord.Intents.default()
client = discord.Client(intents=intents)

join_lock = asyncio.Lock()  # only one connection attempt at a time
fail_count = 0


async def _join_vc():
    global fail_count
    channel = client.get_channel(VC_ID)
    if channel is None or not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
        print("Voice channel not found. Check VOICE_CHANNEL_ID and bot permissions.")
        return

    vc = channel.guild.voice_client

    if vc is not None and vc.is_connected():
        fail_count = 0
        if vc.channel.id != channel.id:
            await vc.move_to(channel)
        return

    if vc is not None:
        # The library may be reconnecting by itself. Give it time first.
        await asyncio.sleep(15)
        if vc.is_connected():
            fail_count = 0
            return
        try:
            await vc.disconnect(force=True)
        except Exception:
            pass

    # Back off after repeated failures so we never spam Discord
    if fail_count:
        await asyncio.sleep(min(60, 5 * fail_count))

    try:
        await channel.connect(timeout=30, reconnect=True, self_deaf=True)
        fail_count = 0
        print(f"Joined voice channel: {channel.name}")
    except Exception as e:
        fail_count += 1
        print(f"Failed to join voice channel (attempt {fail_count}): {e}")


async def join_vc():
    if join_lock.locked():
        return  # an attempt is already running, don't start another
    async with join_lock:
        await _join_vc()


@tasks.loop(seconds=15)
async def keep_alive():
    await join_vc()


@client.event
async def on_voice_state_update(member, before, after):
    if client.user and member.id == client.user.id:
        if after.channel is None or after.channel.id != VC_ID:
            await asyncio.sleep(2)
            await join_vc()


@keep_alive.before_loop
async def before_keep_alive():
    await client.wait_until_ready()


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")
    if not keep_alive.is_running():
        keep_alive.start()


client.run(TOKEN)
