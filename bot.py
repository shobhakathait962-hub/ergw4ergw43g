import os
import asyncio
import discord
from discord.ext import tasks

# Set these as environment variables (see README steps in chat)
TOKEN = os.getenv("DISCORD_TOKEN")
VC_ID = int(os.getenv("VOICE_CHANNEL_ID", "0"))

intents = discord.Intents.default()  # includes voice states
client = discord.Client(intents=intents)


async def join_vc():
    """Join the target voice channel if not already connected."""
    channel = client.get_channel(VC_ID)
    if channel is None or not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
        print("Voice channel not found. Check VOICE_CHANNEL_ID and bot permissions.")
        return

    vc = channel.guild.voice_client

    if vc is not None and vc.is_connected():
        # Already connected; move if it's in the wrong channel
        if vc.channel.id != channel.id:
            await vc.move_to(channel)
        return

    # Clean up any stale connection before reconnecting
    if vc is not None:
        try:
            await vc.disconnect(force=True)
        except Exception:
            pass

    try:
        await channel.connect(reconnect=True, self_deaf=True)
        print(f"Joined voice channel: {channel.name}")
    except Exception as e:
        print(f"Failed to join voice channel: {e}")


@tasks.loop(seconds=10)
async def keep_alive():
    await join_vc()


@client.event
async def on_voice_state_update(member, before, after):
    # Rejoin immediately if the bot itself gets disconnected or moved out
    if client.user and member.id == client.user.id:
        if after.channel is None or after.channel.id != VC_ID:
            await asyncio.sleep(1)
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
