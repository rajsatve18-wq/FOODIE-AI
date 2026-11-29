import os, json, re, secrets, hashlib, hmac, math
from pathlib import Path
from datetime import datetime, timezone
from functools import wraps
from threading import RLock
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024
CORS(app, origins=os.getenv('CLIENT_ORIGIN', '*').split(','))
DATA = Path(__file__).resolve().parent / 'data'
DB = DATA / 'foodie-db.json'
lock = RLock()
admins, customers = set(), {}

def now(): return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def uid(p): return p+'-'+secrets.token_hex(4).upper()
def body():
    b=request.get_json(silent=True)
    return b if isinstance(b,dict) else {}
def err(s,n=400): return jsonify(error=s),n
def num(v,default=0):
    try:
        n=float(v)
        return n if math.isfinite(n) else default
    except (ValueError,TypeError): return default

def blank():
    return dict(menu=json.loads((DATA/'menu.seed.json').read_text(encoding='utf-8')),orders=[],customers=[],groups=[],reviews=[],notifications=[],coupons=[dict(id='cp-foodie10',code='FOODIE10',discount=10,active=True),dict(id='cp-welcome10',code='WELCOME10',discount=10,active=True)])
def save(d):
    DATA.mkdir(parents=True,exist_ok=True)
    tmp=DB.with_suffix('.tmp'); tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(DB)
def read():
    if not DB.exists(): save(blank())
    d=json.loads(DB.read_text(encoding='utf-8'))
    for k in ('orders','customers','groups','reviews','notifications','coupons'): d.setdefault(k,[])
    return d

def token(): return re.sub(r'^Bearer\s+','',request.headers.get('Authorization',''),flags=re.I)
def admin(f):
    @wraps(f)
    def wrapped(*a,**kw):
        if token() not in admins: return err('Admin login required',401)
        return f(*a,**kw)
    return wrapped

def public(c): return {k:c[k] for k in ('id','name','email')}
def password_hash(p,s): return hashlib.pbkdf2_hmac('sha512',str(p).encode(),s.encode(),120000,64).hex()
def find(rows,key,value): return next((x for x in rows if str(x.get(key))==str(value)),None)
def member(b,key='member'): return str(b.get(key) or 'Guest').strip()[:40] or 'Guest'

# Serialize JSON database operations within this local demo process.
def route(path,methods=['GET']):
    def decorate(f):
        @wraps(f)
        def wrapped(*a,**kw):
            with lock: return f(*a,**kw)
        return app.route(path,methods=methods)(wrapped)
    return decorate

@route('/api/health')
def health(): return jsonify(status='ok',project='FOODIE AI',storage='local-json',menuCount=len(read()['menu']))
@route('/api/restaurants')
def restaurants():
    return jsonify(list({x['restaurant']:dict(id=re.sub('[^a-z0-9]+','-',x['restaurant'].lower()),name=x['restaurant'],cuisine=x['cuisine']) for x in read()['menu']}.values()))
@route('/api/menu')
def menu(): return jsonify([x for x in read()['menu'] if x.get('available') is not False])
@route('/api/auth/register',['POST'])
def register():
    b=body(); name=str(b.get('name') or '').strip(); email=str(b.get('email') or '').strip().lower(); p=str(b.get('password') or '')
    if not name or not re.fullmatch(r'\S+@\S+\.\S+',email) or len(p)<6: return err('Name, valid email and password (minimum 6 characters) are required')
    d=read()
    if find(d['customers'],'email',email): return err('An account with this email already exists',409)
    s=secrets.token_hex(16); c=dict(id=uid('CU'),name=name,email=email,passwordSalt=s,passwordHash=password_hash(p,s),createdAt=now()); d['customers'].append(c); save(d)
    t=secrets.token_hex(24); customers[t]=c['id']; return jsonify(token=t,customer=public(c)),201
@route('/api/auth/login',['POST'])
def login():
    b=body(); c=find(read()['customers'],'email',str(b.get('email') or '').strip().lower())
    if not c or not c.get('passwordSalt') or not hmac.compare_digest(password_hash(b.get('password',''),c['passwordSalt']),c.get('passwordHash','')): return err('Invalid email or password',401)
    t=secrets.token_hex(24); customers[t]=c['id']; return jsonify(token=t,customer=public(c))
@route('/api/auth/me')
def me():
    c=find(read()['customers'],'id',customers.get(token())); return jsonify(customer=public(c)) if c else err('Customer login required',401)
@route('/api/auth/logout',['POST'])
def logout(): customers.pop(token(),None); return jsonify(ok=True)
@route('/api/orders',['POST'])
def orders():
    b=body(); items=b.get('items',[])
    if not isinstance(items,list) or not items: return err('Order must contain at least one item')
    d=read(); total=num(b.get('total')); o=dict(id=uid('FD'),items=items,total=total,subtotal=num(b.get('subtotal',total)),customer=b.get('customer','Demo Customer'),email=b.get('email',''),status='Placed',payment='Demo — not charged',createdAt=now()); d['orders'].insert(0,o); save(d); return jsonify(o),201
@route('/api/orders/<order_id>')
def order(order_id):
    o=find(read()['orders'],'id',order_id); return jsonify(o) if o else err('Order not found',404)
@route('/api/admin/login',['POST'])
def admin_login():
    b=body(); email=os.getenv('ADMIN_EMAIL','admin@foodie.ai'); password=os.getenv('ADMIN_PASSWORD','foodie123')
    if b.get('email')!=email or b.get('password')!=password: return err('Invalid admin email or password',401)
    t=secrets.token_hex(24); admins.add(t); return jsonify(token=t,admin=dict(email=email,name='FOODIE AI Admin'))
@route('/api/admin/logout',['POST'])
@admin
def admin_logout(): admins.discard(token()); return jsonify(ok=True)
@route('/api/admin/summary')
@admin
def summary():
    d=read(); return jsonify(menuCount=len(d['menu']),orderCount=len(d['orders']),customerCount=len(d['customers']),reviewCount=len(d['reviews']),revenue=sum(num(o.get('total')) for o in d['orders'] if o['status']!='Cancelled'),pendingOrders=sum(o['status'] not in ('Delivered','Cancelled') for o in d['orders']))
@route('/api/admin/menu',['GET','POST'])
@admin
def admin_menu():
    d=read()
    if request.method=='GET': return jsonify(d['menu'])
    b=body(); name=str(b.get('name') or '').strip(); price=num(b.get('price'))
    if not name or price<=0: return err('Valid dish name and price are required')
    x=dict(id=int(max([0]+[num(x['id']) for x in d['menu']]))+1,name=name,price=price,restaurant=b.get('restaurant','FOODIE AI Kitchen'),cuisine=b.get('cuisine','Indian'),diet=b.get('diet','Vegetarian'),spice=b.get('spice','Medium'),emoji=b.get('emoji','🍽'),popular=0,available=True); d['menu'].append(x); save(d); return jsonify(x),201
@route('/api/admin/menu/<i>',['PATCH','DELETE'])
@admin
def edit_menu(i):
    d=read(); x=find(d['menu'],'id',i)
    if not x: return err('Menu item not found',404)
    if request.method=='DELETE': d['menu'].remove(x); save(d); return jsonify(ok=True)
    x.update(body()); save(d); return jsonify(x)
@route('/api/admin/orders')
@admin
def admin_orders(): return jsonify(read()['orders'])
@route('/api/admin/orders/<i>',['PATCH'])
@admin
def edit_order(i):
    d=read(); x=find(d['orders'],'id',i); s=body().get('status')
    if not x: return err('Order not found',404)
    if s not in ['Placed','Confirmed','Preparing','Out for Delivery','Delivered','Cancelled']: return err('Invalid order status')
    x['status']=s; save(d); return jsonify(x)
@route('/api/admin/coupons',['GET','POST'])
@admin
def coupons():
    d=read()
    if request.method=='GET': return jsonify(d['coupons'])
    b=body(); c=str(b.get('code') or '').strip().upper(); n=num(b.get('discount'))
    if not c or not 1<=n<=90: return err('Enter a coupon code and discount from 1–90')
    if find(d['coupons'],'code',c): return err('Coupon already exists',409)
    x=dict(id=uid('CP'),code=c,discount=n,active=True); d['coupons'].append(x); save(d); return jsonify(x),201
@route('/api/admin/coupons/<i>',['PATCH'])
@admin
def edit_coupon(i):
    d=read(); x=find(d['coupons'],'id',i)
    if not x: return err('Coupon not found',404)
    x['active']=bool(body().get('active')); save(d); return jsonify(x)
@route('/api/admin/reviews')
@admin
def admin_reviews(): return jsonify(read()['reviews'])
@route('/api/reviews',['POST'])
def reviews():
    b=body(); n=num(b.get('rating'))
    if not b.get('dish') or not b.get('text') or not 1<=n<=5 or n%1: return err('Dish, review and rating 1–5 required')
    d=read(); x=dict(id=uid('RV'),dish=b['dish'],dishId=b.get('dishId'),rating=int(n),text=str(b['text'])[:1000],createdAt=now()); d['reviews'].insert(0,x); save(d); return jsonify(x),201
@route('/api/admin/customers')
@admin
def admin_customers(): return jsonify([dict(public(c),createdAt=c.get('createdAt')) for c in read()['customers']])
@route('/api/support',['POST'])
def support():
    b=body()
    if not b.get('subject') or not b.get('message'): return err('Subject and message required')
    d=read(); x=dict(id=uid('SP'),subject=b['subject'],message=b['message'],email=b.get('email',''),status='Open',createdAt=now()); d['notifications'].insert(0,x); save(d); return jsonify(x),201
@route('/api/admin/support')
@admin
def admin_support(): return jsonify(read()['notifications'])
@route('/api/admin/support/<i>',['PATCH'])
@admin
def edit_support(i):
    d=read(); x=find(d['notifications'],'id',i)
    if not x: return err('Support request not found',404)
    x['status']=body().get('status') or 'Open'; save(d); return jsonify(x)
@route('/api/forecast-demo')
def forecast(): return jsonify(label='Illustrative sample only',history=[12,15,14,18,16,20,19],nextPeriodEstimate=18,method='3-period moving average')
@route('/api/groups',['POST'])
def create_group():
    d=read(); g=dict(code='FD'+secrets.token_hex(3).upper(),createdAt=now(),members=[dict(name=member(body(),'name'),joinedAt=now())],votes={},cart=[],closed=False); d['groups'].insert(0,g); save(d); return jsonify(g),201
@route('/api/groups/<code>')
def get_group(code):
    g=find(read()['groups'],'code',code.upper()); return jsonify(g) if g else err('Group room not found',404)
@route('/api/groups/<code>/<action>',['POST'])
def group_action(code,action):
    d=read(); g=find(d['groups'],'code',code.upper()); b=body()
    if action=='checkout':
        if not g or g['closed'] or not g['cart']: return err('Group not found or shared cart is empty')
        items=[dict(dish=x['name'],qty=x['qty'],price=x['price'],addedBy=x['member']) for x in g['cart']]; total=sum(x['price']*x['qty'] for x in items); o=dict(id=uid('FD'),items=items,total=total,subtotal=total,customer='Group '+g['code'],email='',status='Placed',payment='Demo — not charged',groupCode=g['code'],createdAt=now()); d['orders'].insert(0,o); g.update(closed=True,orderId=o['id']); save(d); return jsonify(order=o,group=g),201
    if not g or g['closed']: return err('Group room not found or closed',404)
    if action=='join':
        name=member(b,'name')
        if not any(m['name'].lower()==name.lower() for m in g['members']): g['members'].append(dict(name=name,joinedAt=now()))
    elif action in ('vote','cart'):
        dish=find(d['menu'],'id',b.get('dishId')); name=member(b)
        if not dish or dish.get('available') is False: return err('Choose an available menu item' if action=='vote' else 'Menu item unavailable')
        if action=='vote':
            k=str(dish['id']); g['votes'][k]=[x for x in g['votes'].get(k,[]) if x['member'].lower()!=name.lower()]+[dict(member=name,at=now())]
        else:
            qty=max(1,min(20,num(b.get('qty'),1) or 1)); row=next((x for x in g['cart'] if str(x['dishId'])==str(dish['id']) and x['member']==name),None)
            if row: row['qty']=min(50,row['qty']+qty)
            else: g['cart'].append(dict(dishId=dish['id'],name=dish['name'],price=dish['price'],qty=qty,member=name))
    else: return err('Not found',404)
    save(d); return jsonify(g)
@route('/api/customer/orders')
def customer_orders():
    email=request.args.get('email','').strip().lower()
    if not email: return err('Customer email required')
    return jsonify([o for o in read()['orders'] if str(o.get('email') or '').lower()==email])

if __name__=='__main__':
    read()
    app.run(host='127.0.0.1',port=int(os.getenv('PORT','5000')),debug=False)
