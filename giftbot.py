import asyncio,json,os,time
from aiogram import Bot,Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Message,InlineKeyboardMarkup,InlineKeyboardButton,CallbackQuery
from aiogram.filters import Command
from aiogram.enums import ParseMode
T=os.getenv("BOT_TOKEN")
if not T:raise RuntimeError("BOT_TOKEN не задан")
M="delicotezx";CH="https://t.me/teamdelicotezx"
CR={"listapadov","delicotezx","psusc"};AD=CR|{"hez1z"};SK=AD
UF="users.json";SF="state.json";LF="admin_log.json"
S={"vip":{"t":"VIP","p":"350 ₽","l":3,"d":"3 лота в день."},"premium":{"t":"PREMIUM","p":"1000 ₽","l":7,"d":"7 лотов в день."},"ultra":{"t":"ULTRA","p":"3000 ₽","l":None,"d":"Безлимит."},"admin":{"t":"ADMIN","p":"10 000 ₽","l":None,"d":"Безлимит+выдача."}}
b=Bot(T,default=DefaultBotProperties(parse_mode=ParseMode.HTML));dp=Dispatcher()
def lj(f):
 if not os.path.exists(f):return{}
 try:
  with open(f,encoding="utf-8")as x:return json.load(x)
 except:return{}
def sj(f,d):
 with open(f,"w",encoding="utf-8")as x:json.dump(d,x,ensure_ascii=False,indent=2)
def lu():return lj(UF)
def su(u):sj(UF,u)
def lg():return lj(LF)if os.path.exists(LF)else[]
def alg(a,ac,t,d=""):
 l=lg();l.append({"ts":int(time.time()),"actor":a,"action":ac,"target":t,"details":d});sj(LF,l[-2000:])
def sh(u):
 st=lj(SF);n=int(time.time());ls=st.get("last_bot_start_ts")
 if ls:
  dt=n-ls
  if dt>0:
   for x in u.values():
    if x.get("sub_until_ts"):x["sub_until_ts"]+=dt
 st["last_bot_start_ts"]=n;sj(SF,st);su(u)
def gu(u,i,un=None):
 if i not in u:u[i]={"subscription":None,"sub_until_ts":None,"lots_today":0,"extra_lots":0,"last_reset_ts":int(time.time()),"username":un or "","can_choose_username":False,"last_seen_ts":int(time.time()),"referred_by":None,"ref_count":0,"bonus_lots":0,"started":False,"subscribed":False}
 else:
  if un:u[i]["username"]=un
  for k,v in{"can_choose_username":False,"sub_until_ts":None,"extra_lots":0,"last_seen_ts":int(time.time()),"referred_by":None,"ref_count":0,"bonus_lots":0,"started":False,"subscribed":False}.items():u[i].setdefault(k,v)
 return u[i]
def rn(x):
 n=int(time.time());l=x.get("last_reset_ts")
 if l is None:x["last_reset_ts"]=n;x["lots_today"]=0
 elif n-l>=86400:x["lots_today"]=0;x["last_reset_ts"]=n
def ce(x):
 n=int(time.time());s=x.get("last_seen_ts")
 if s and n-s>60 and x.get("sub_until_ts"):x["sub_until_ts"]+=n-s
 x["last_seen_ts"]=n
 if x.get("sub_until_ts")and n>=x["sub_until_ts"]:x["subscription"]=None;x["sub_until_ts"]=None
def ic(m):return bool(m.from_user and m.from_user.username and m.from_user.username.lower()in CR)
def ia(m):return bool(m.from_user and m.from_user.username and m.from_user.username.lower()in AD)
def gs(u,m):
 if ia(m):return"admin"
 x=gu(u,str(m.from_user.id),m.from_user.username);ce(x);return x.get("subscription")
def ha(u,m):return ia(m)or gs(u,m)=="admin"
def cc(u,m):
 if ia(m):return True
 return bool(gu(u,str(m.from_user.id),m.from_user.username).get("can_choose_username"))
def sk():return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Перейти на канал",url=CH)],[InlineKeyboardButton(text="Я перешёл",callback_data="check_sub")]])
async def rs(m):
 u=lu();x=gu(u,str(m.from_user.id),m.from_user.username)
 if m.from_user and m.from_user.username and m.from_user.username.lower()in SK:return True
 if ia(m)or x.get("subscribed"):return True
 await m.answer("Для продолжения перейдите на канал.\n\nНажмите «Перейти на канал», затем «Я перешёл».",reply_markup=sk());return False
def pd(s):
 s=s.strip().lower()
 if not s:return None
 try:n=int(s[:-1])
 except:return None
 if n<=0:return None
 return n*{"m":60,"h":3600,"d":86400}.get(s[-1],0)or None
def fd(s):
 if s%86400==0:return f"{s//86400} дн."
 if s%3600==0:return f"{s//3600} ч."
 if s%60==0:return f"{s//60} мин."
 return f"{s} сек."
def fp(p):return f"{int(p):,}".replace(",",".")if p.is_integer()else f"{p:,.2f}".replace(",","X").replace(".",",").replace("X",".")
def ot(p,c,lg,li,un):
 u="звёзд"if c=="stars"else"граммов";ul=f'<a href="tg://send_gift?to={un}">@{un}</a>'
 if lg=="RU":return f"Пользователь {ul} хочет купить ваш подарок за <b>{fp(p)} {u}</b>\n\n{li}\n\nЗвёзды начисляются автоматически после отправки подарка.\n\nНажмите «Принять», чтобы отправить подарок покупателю."
 ue="stars"if c=="stars"else"grams"
 return f"User {ul} wants to buy your gift for <b>{fp(p)} {ue}</b>\n\n{li}\n\nStars are credited automatically after the gift is sent.\n\nPress «Accept» to send the gift to the buyer."
def ok(un):return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отменить",url="https://t.me/delicotezx"),InlineKeyboardButton(text="Принять",url=f"tg://send_gift?to={un}")]])
@dp.message(Command("start"))
async def cs(m):
 u=lu();i=str(m.from_user.id);x=gu(u,i,m.from_user.username)
 a=m.text.split(maxsplit=1)
 if len(a)==2 and a[1].startswith("ref_"):
  r=a[1][4:]
  if r!=i and r in u and x.get("referred_by")is None:
   x["referred_by"]=r;ru=u[r];ru["ref_count"]=ru.get("ref_count",0)+1
   if ru["ref_count"]%2==0:
    ru["bonus_lots"]=ru.get("bonus_lots",0)+1
    try:await b.send_message(int(r),"По вашей ссылке зашли 2 друга — вам начислен 1 бонусный оффер!")
    except:pass
 x["started"]=True;su(u)
 if not await rs(m):return
 await m.answer("Привет. Это бот для сделок с подарками.\n\nПрофиль и подписка: /myprofile")
@dp.callback_query(lambda c:c.data=="check_sub")
async def cb(c:CallbackQuery):
 u=lu();gu(u,str(c.from_user.id),c.from_user.username)["subscribed"]=True;su(u);await c.message.edit_text("Доступ открыт.\n\nПрофиль: /myprofile");await c.answer("Готово")
@dp.message(Command("z"))
async def cz(m):
 if not ia(m):return await m.answer("Нет доступа.")
 p=m.text.split()
 if len(p)<3:return await m.answer("Формат: <code>/z кол-во username</code>")
 try:c=int(p[1])
 except:return await m.answer("Количество должно быть числом.")
 un=p[2].lstrip("@").strip().lower();u=lu();f=None
 for i,x in u.items():
  if x.get("username","").lower()==un:f=i;break
 if not f:return await m.answer(f"Пользователь @{un} не найден.")
 u[f]["extra_lots"]=max(0,c);su(u);alg(m.from_user.username,"z",un,f"count={c}")
 await m.answer(f"Пользователю @{un} выдано <b>{c}</b> офферов без подписки.")
 try:await b.send_message(int(f),f"Вам выдано <b>{c}</b> офферов без подписки.")
 except:pass
@dp.message(Command("g"))
async def cg(m):
 if not ic(m):return await m.answer("Нет доступа.")
 l=lg()
 if not l:return await m.answer("Действий пока нет.")
 await m.answer("Действия админов (последние 50):\n\n"+"\n".join(f"<code>{time.strftime('%d.%m %H:%M',time.localtime(e.get('ts',0)))}</code> @{e.get('actor','—')} → {e.get('action','—')} @{e.get('target','—')} {e.get('details','')}"for e in l[-50:]))
@dp.message(Command("myprofile"))
async def cm(m):
 if not await rs(m):return
 u=lu();i=str(m.from_user.id);x=gu(u,i,m.from_user.username);rn(x)
 if ia(m):x["subscription"]="admin"
 ce(x);su(u);s=gs(u,m)
 st=f"<b>{S[s]['t']}</b>\nСтоимость: {S[s]['p']}\n{S[s]['d']}"if s else"У вас нет подписки."
 if s and x.get("sub_until_ts"):st+=f"\nОсталось: {fd(max(0,x['sub_until_ts']-int(time.time())))}"
 pt="\n\nПраво указывать юзернейм: <b>есть</b>"if cc(u,m)else""
 et=f"\n\nБонусных офферов без подписки: <b>{x['extra_lots']}</b>"if x.get("extra_lots",0)>0 else""
 bu=(await b.get_me()).username;rl=f"https://t.me/{bu}?start=ref_{i}"
 rt=f"\n\nРеферальная программа\nЗа 2 друга — 1 оффер.\nПриглашено: <b>{x.get('ref_count',0)}</b>\nБонусных: <b>{x.get('bonus_lots',0)}</b>\n{RL}"if False else f"\n\nРеферальная программа\nЗа 2 друга — 1 оффер.\nПриглашено: <b>{x.get('ref_count',0)}</b>\nБонусных: <b>{x.get('bonus_lots',0)}</b>\n{RL}"
 await m.answer(f"<b>Профиль</b>\n━━━━━━━━━━━━━━━━━━━━\n\nID: <code>{i}</code>\nИмя: {m.from_user.full_name}\nЮзернейм: @{m.from_user.username or '—'}\n\n<b>Подписка</b>\n{st}{pt}{et}{rt}\n\nЛотов сегодня: {x['lots_today']}\n\nПо вопросам подписки — @{M}")
@dp.message(Command("stats"))
async def cst(m):
 if not ic(m):return await m.answer("Нет доступа.")
 u=lu();await m.answer(f"<b>Статистика</b>\n\nВсего: <b>{len(u)}</b>\nНажали /start: <b>{sum(1 for x in u.values() if x.get('started'))}</b>\nС подпиской: <b>{sum(1 for x in u.values() if x.get('subscription'))}</b>\n\n"+"\n".join(f"[{'да'if x.get('started')else'—'}] @{x.get('username')or'—'} — {x.get('subscription')or'нет'}"for x in u.values()))
@dp.message(Command("subs"))
async def csu(m):
 if not await rs(m):return
 u=lu()
 if not ha(u,m):return await m.answer("Нет доступа.")
 if not u:return await m.answer("Пользователей пока нет.")
 ls=[]
 for i,x in u.items():
  ce(x);s=x.get("subscription")or"нет";un=x.get("username")or"—";pr=" +право"if x.get("can_choose_username")else""
  if s!="нет"and x.get("sub_until_ts"):s+=f" ({fd(max(0,x['sub_until_ts']-int(time.time())))})"
  ls.append(f"@{un} — {s}{pr}")
 su(u);await m.answer("Подписки пользователей:\n\n"+"\n".join(ls))
@dp.message(Command("give"))
async def cgi(m):
 if not await rs(m):return
 u=lu()
 if not ha(u,m):return await m.answer("Нет доступа.")
 p=m.text.split(maxsplit=3)
 if len(p)<3:return await m.answer("Формат:\n<code>/give vip|premium|ultra|admin username</code>\n<code>/give tempdonate username vip|premium|ultra 2h</code>\n<code>/give prava username</code>")
 a=p[1].lower()
 if a=="prava":
  if not ia(m):return await m.answer("Нет доступа.")
  if len(p)<3:return await m.answer("Формат: <code>/give prava username</code>")
  un=p[2].lstrip("@").strip();f=None
  for i,x in u.items():
   if x.get("username","").lower()==un.lower():f=i;break
  if not f:return await m.answer(f"Пользователь @{un} не найден.")
  u[f]["can_choose_username"]=True;su(u);alg(m.from_user.username,"give prava",un)
  await m.answer(f"Пользователю @{un} выдано право указывать юзернейм.")
  try:await b.send_message(int(f),"Вам выдано право указывать юзернейм в /buy.")
  except:pass
  return
 if a=="tempdonate":
  if not ia(m):return await m.answer("Нет доступа.")
  ar=p[2:]
  if len(ar)<3:return await m.answer("Формат: <code>/give tempdonate username vip|premium|ultra 2h</code>")
  un=sub=sec=None
  for z in ar:
   lo=z.lower().lstrip("@")
   if lo in("vip","premium","ultra","admin")and sub is None:sub=lo;continue
   q=pd(z)
   if q and sec is None:sec=q;continue
   if un is None:un=z.lstrip("@").strip()
  if not un or not sub or not sec:return await m.answer("Не удалось разобрать команду.")
  f=None
  for i,x in u.items():
   if x.get("username","").lower()==un.lower():f=i;break
  if not f:return await m.answer(f"Пользователь @{un} не найден.")
  u[f]["subscription"]=sub;u[f]["sub_until_ts"]=int(time.time())+sec;su(u);alg(m.from_user.username,"give tempdonate",un,f"{sub} {fd(sec)}")
  s=S[sub];await m.answer(f"Пользователю @{un} выдана временная подписка <b>{s['t']}</b> на {fd(sec)}.")
  try:await b.send_message(int(f),f"Вам выдан <b>{s['t']}</b> на {fd(sec)}!\n\nСтоимость: {s['p']}\n{s['d']}\n\n/myprofile")
  except:pass
  return
 sub=p[1].lower()
 if sub not in("vip","premium","ultra","admin"):return await m.answer("Подписка должна быть: vip, premium, ultra или admin.")
 if len(p)<3:return await m.answer("Формат: <code>/give vip|premium|ultra|admin username</code>")
 un=p[2].lstrip("@").strip();f=None
 for i,x in u.items():
  if x.get("username","").lower()==un.lower():f=i;break
 if not f:return await m.answer(f"Пользователь @{un} не найден.")
 u[f]["subscription"]=sub;u[f]["sub_until_ts"]=None;su(u);alg(m.from_user.username,"give",un,sub)
 await m.answer(f"Пользователю @{un} выдана подписка <b>{S[sub]['t']}</b> навсегда.")
 try:await b.send_message(int(f),f"Вам выдана подписка <b>{S[sub]['t']}</b> навсегда!\n\nСтоимость: {S[sub]['p']}\n{S[sub]['d']}\n\n/myprofile")
 except:pass
@dp.message(Command("take"))
async def ct(m):
 if not await rs(m):return
 u=lu()
 if not ia(m):return await m.answer("Нет доступа.")
 p=m.text.split()
 if len(p)>=3 and p[1].lower()=="prava":
  un=p[2].lstrip("@").strip();f=None
  for i,x in u.items():
   if x.get("username","").lower()==un.lower():f=i;break
  if not f:return await m.answer(f"Пользователь @{un} не найден.")
  if not u[f].get("can_choose_username"):return await m.answer(f"У пользователя @{un} и так нет этого права.")
  u[f]["can_choose_username"]=False;su(u);alg(m.from_user.username,"take prava",un)
  await m.answer(f"У пользователя @{un} снято право указывать юзернейм.")
  try:await b.send_message(int(f),"У вас снято право указывать юзернейм в /buy.")
  except:pass
  return
 if len(p)<2:return await m.answer("Формат:\n<code>/take username</code>\n<code>/take prava username</code>")
 un=p[-1].lstrip("@").strip()
 if un.lower()in CR:return await m.answer(f"С создателя @{un} нельзя снять подписку.")
 f=None
 for i,x in u.items():
  if x.get("username","").lower()==un.lower():f=i;break
 if not f:return await m.answer(f"Пользователь @{un} не найден.")
 if not u[f].get("subscription"):return await m.answer(f"У пользователя @{un} и так нет подписки.")
 u[f]["subscription"]=None;u[f]["sub_until_ts"]=None;su(u);alg(m.from_user.username,"take",un)
 await m.answer(f"У пользователя @{un} подписка снята.")
 try:await b.send_message(int(f),"Ваша подписка была снята.\n\nПо вопросам подписки — @delicotezx")
 except:pass
@dp.message(Command("buy"))
async def cby(m):
 u=lu();i=str(m.from_user.id);x=gu(u,i,m.from_user.username);rn(x)
 if ia(m):x["subscription"]="admin"
 ce(x);s=gs(u,m);ex=x.get("extra_lots",0);ue=False
 if not s:
  if ex>0:ue=True
  else:su(u);return await m.answer(f"У вас нет подписки.\n\nПо вопросам подписки — @{M}")
 ss=S[s]if s else{"l":None}
 if s and ss["l"]is not None and x["lots_today"]>=ss["l"]:
  bn=x.get("bonus_lots",0)
  if bn>0:x["bonus_lots"]=bn-1;su(u)
  elif ex>0:ue=True
  else:su(u);return await m.answer(f"Лимит лотов на сегодня исчерпан ({ss['l']} в день).")
 elif not ue:x["lots_today"]=x.get("lots_today",0)+1
 p=m.text.split(maxsplit=5)
 if len(p)<5:su(u);return await m.answer("Формат: <code>/buy ссылка цена stars|gram RU|EN</code>")
 _,li,pr,cu,lg=p[:5];tu=p[5].lstrip("@").strip()if len(p)==6 else None;cu=cu.lower();lg=lg.upper()
 if cu not in("stars","gram")or lg not in("RU","EN"):su(u);return await m.answer("Валюта: stars|gram, язык: RU|EN")
 try:pr=float(pr)
 except:su(u);return await m.answer("Цена должна быть числом.")
 if ue:x["extra_lots"]=ex-1
 if cc(u,m):
  fu=tu or m.from_user.username
  if not fu:su(u);return await m.answer("У тебя не установлен юзернейм.")
 else:fu=M
 su(u);await m.answer(ot(pr,cu,lg,li,fu),reply_markup=ok(fu))
@dp.message()
async def ec(m):
 if not await rs(m):return
 u=lu();gu(u,str(m.from_user.id),m.from_user.username);su(u)
 await m.answer("Я бот для сделок.\nПрофиль: /myprofile")
async def mn():
 sh(lu())
 while True:
  try:await dp.start_polling(b)
  except Exception as e:print(f"Ошибка: {e}. Ждём 6ч...");await asyncio.sleep(21600)
if __name__=="__main__":asyncio.run(mn())
