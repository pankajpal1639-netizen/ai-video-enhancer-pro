import os,asyncio,tempfile
from pathlib import Path
from dotenv import load_dotenv
from telegram import InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import Application,CommandHandler,MessageHandler,CallbackQueryHandler,filters
from compressor import optimize_video,human_size
load_dotenv(); TOKEN=os.getenv("BOT_TOKEN")
async def start(u,c):
 await u.message.reply_text("Video Compressor Studio\nSend a video, then choose Smart Lossless, High Quality or Enhance.")
async def receive(u,c):
 m=u.effective_message; f=m.video or m.document
 if not f:return
 name=Path(getattr(f,"file_name",None) or "video.mp4").name
 if f.file_size and f.file_size>20*1024*1024:
  await m.reply_text("This starter bot downloads up to 20 MB using Telegram cloud API.");return
 c.user_data["fid"]=f.file_id;c.user_data["name"]=name
 kb=[[InlineKeyboardButton("Smart Lossless",callback_data="lossless")],[InlineKeyboardButton("High Quality",callback_data="high")],[InlineKeyboardButton("Enhance (not lossless)",callback_data="enhance")]]
 await m.reply_text("Choose a mode:",reply_markup=InlineKeyboardMarkup(kb))
async def choose(u,c):
 q=u.callback_query;await q.answer();mode=q.data
 if mode not in ("lossless","high","enhance") or not c.user_data.get("fid"):
  await q.edit_message_text("Send a video first.");return
 await q.edit_message_text("Processing video…")
 try:
  with tempfile.TemporaryDirectory() as td:
   src=Path(td)/c.user_data.get("name","video.mp4");dst=Path(td)/"compressed.mkv"
   tf=await c.bot.get_file(c.user_data["fid"]);await tf.download_to_drive(custom_path=str(src))
   await asyncio.to_thread(optimize_video,src,dst,mode)
   if dst.stat().st_size>50*1024*1024:
    await q.message.reply_text("Output exceeds 50 MB bot upload limit.");return
   a,b=src.stat().st_size,dst.stat().st_size;note=f"Saved {human_size(a-b)}" if a>b else "No size reduction."
   with dst.open("rb") as v: await q.message.reply_document(v,filename="compressed.mkv",caption=f"{mode.title()} complete\n{human_size(a)} → {human_size(b)}\n{note}")
 except Exception as e: await q.message.reply_text("Failed: "+str(e)[-500:])
 finally: c.user_data.clear()
def main():
 if not TOKEN: raise RuntimeError("Set BOT_TOKEN in the environment; never commit your token.")
 a=Application.builder().token(TOKEN).build();a.add_handler(CommandHandler("start",start));a.add_handler(MessageHandler(filters.VIDEO|filters.Document.ALL,receive));a.add_handler(CallbackQueryHandler(choose,pattern="^(lossless|high|enhance)$"));a.run_polling()
if __name__=="__main__":main()
