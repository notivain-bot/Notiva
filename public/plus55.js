async function buy55(item){
 try{return await api('order',item)}catch(e){if(e.message.includes('Duplicate order')&&confirm(e.message))return api('order',{...item,repeat:true});throw e}
}
;(()=>{
const admin=!!$('launch54'),modal=document.createElement('dialog'),call=(op,obj={})=>api('plus55',{op,...obj}),money=v=>'₹'+(v/100).toFixed(2),date=v=>new Date(v*1000).toLocaleString()
modal.className='desk54';document.body.append(modal)
let refresh,cart=[],owner
function run(fn){return async e=>{const b=e?.currentTarget;if(b)b.disabled=true;try{await fn()}catch(err){alert(err.message)}finally{if(b)b.disabled=false}}}
function button(host,label,fn){let b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=run(fn);host.append(b);return b}
function panel(title,body=''){const p=document.createElement('section');p.innerHTML='<h3>'+esc(title)+'</h3>'+body;modal.append(p);return p}
function start(title){clearInterval(refresh);modal.innerHTML='<header><button id="close55">Close</button><h2>'+esc(title)+'</h2></header>';$('close55').onclick=()=>modal.close();if(!modal.open)modal.showModal();modal.scrollTop=0}
modal.onclose=()=>{if(modal.open)return;clearInterval(refresh);modal.replaceChildren()}
function field(k,label,v='',type='number'){return `<label>${esc(label)}<input name="${k}" type="${type}" value="${esc(v)}" ${type==='number'?'min="0" step="any"':''}></label>`}
const check=(k,label,val)=>`<label><input type="checkbox" name="${k}" ${val?'checked':''}> ${label}</label>`
function submit(host,label,fn){button(host,label,async()=>{let a={};host.querySelectorAll('[name]').forEach(x=>a[x.name]=x.type==='checkbox'?x.checked:x.value);await fn(a)})}
async function save(op,a){await call(op,a);await home()}
function secret(r){start('Save this privately');panel('Shown once','<input readonly value="'+esc(r.secret)+'"><p>Store it securely. Never share recovery or authenticator codes.</p>')}
async function home(){
 start(admin?'Business centre':'My account')
 if(!admin&&!user){
 const h=panel('Account access');button(h,'Sign in',()=>{modal.close();show('Profile')});recovery();return}
 const r=await call('view')
 if(admin){if(!r.admin)throw Error('Admin only');dashboard(r)}
 else{
 if(owner!==user.id){owner=user.id;cart=[]}
 await fetchAccount()
 const h=panel('Wallet · '+money(user.balance),field('code','Gift code','','text'));submit(h,'Redeem gift',a=>save('redeem',a))
 if(r.points)button(h,'Redeem '+r.points+' points · '+money(r.points),()=>save('points'))
 const tools=panel('Shopping');button(tools,'Cart ('+cart.length+')',basket)
 const items=[...new Set([...(account.saved||[]),...account.orders.map(d=>d.service).slice(0,10)])]
 for(const id of items){const item=catalog.find(x=>x.id===id);if(item)button(tools,(account.saved.includes(id)?'★ ':'Recent · ')+item.name,()=>{modal.close();openOrder(item)})}
 for(const [id,q,pct] of r.packs){const item=catalog.find(x=>x.id===id);if(item)button(tools,item.name+' × '+q+' · '+pct+'% off',()=>{modal.close();openOrder(item);$('orderQty').value=q;updateTotal()})}
 for(const j of r.plans){const a=JSON.parse(j.body);const v=panel('Scheduled · '+date(j.due),esc(a.service)+' × '+esc(a.qty)+' · '+esc(j.state));if(j.state==='Waiting')button(v,'Cancel schedule',()=>save('unschedule',{id:j.id}))}
 const done=account.orders.filter(x=>x.status==='Complete')
 if(done.length){const host=panel('Verified order review','<select name="id">'+done.map(x=>'<option value="'+x.id+'">#'+x.id+' '+esc(x.name)+'</option>').join('')+'</select>'+field('stars','Stars · 1–5',5)+field('body','Public review','','text'));submit(host,'Publish review',a=>save('review',a))}
 if(r.reseller)button(panel('Reseller API','<p>POST /api/reseller · Bearer authentication</p>'),'Generate replacement API key',()=>issue('key'))
 }
 const alerts=panel('Notifications');alerts.innerHTML+=r.notes.map(n=>'<p>'+esc(n.msg)+'<br><small>'+date(n.created)+'</small></p>').join('')||'No alerts'
 const tickets=panel(r.staff?'Support inbox':'Support tickets')
 if(!admin){tickets.innerHTML+='<textarea name="body" placeholder="Describe the issue"></textarea>';submit(tickets,'Open ticket',a=>save('ticket',a))}
 for(const j of r.tickets){const row=panel('#'+j.id+' · User '+j.uid,esc(j.body)+'<p>'+esc(j.reply||'Open')+'</p>');if(r.staff&&!j.reply)button(row,'Reply & close',()=>{const body=prompt('Reply');if(body)return save('reply',{body,id:j.id})})}
 const security=panel('Security')
 if(admin){
 if(!r.otp)button(security,'Enable authenticator',async()=>{await issue('enroll');const h=panel('Add the key above to your authenticator',field('otp','Six-digit code','','text'));submit(h,'Verify & enable',a=>save('confirm',a))})
 else button(security,'Disable authenticator',async()=>{await call('disable',{password:await askPassword(),otp:prompt('Authenticator code')});await home()})
 }else if(!user.is_guest)button(security,'Generate recovery code',()=>issue('backup'))
 for(const d of r.devices){const v=panel(d.device||'Active session','Expires '+date(d.expires));button(v,'Sign out device',async()=>{await call('revoke',{id:d.id});location.reload()})}
 if(!admin)recovery()
}
function recovery(){const p=panel('Forgot password?',field('code','Saved recovery code','','password')+field('password','New password · 10+ characters','','password'));submit(p,'Reset password',async a=>{await call('recover',a);alert('Password reset. Sign in again.');location.reload()})}
function askPassword(){
 return new Promise(resolve=>{
 const d=document.createElement('dialog');d.className='desk54'
 d.innerHTML='<form method="dialog"><h3>Confirm your password</h3><input type="password" autocomplete="current-password" required><button value="ok">Continue</button><button value="cancel" formnovalidate>Cancel</button></form>'
 document.body.append(d);d.onclose=()=>{const pw=d.querySelector('input').value;d.remove();resolve(d.returnValue==='ok'?pw:'')};d.showModal()
 })
}
async function issue(op){const password=await askPassword();if(!password)throw Error('Cancelled');secret(await call(op,{password}))}
function dashboard(r){
 const o=r.opts,s=panel('Sales · last 14 days (IST)')
 function chart(d){const m=Math.max(1,...d.days.map(x=>x.sales));s.innerHTML='<h3>Completed sales · 14 days</h3><div class="bars55">'+Array.from({length:14},(_,n)=>{const day=d.day-13+n,v=d.days.find(y=>y.day===day)?.sales||0;return `<button title="${money(v)}" style="height:${Math.max(5,v*95/m)}%">${new Date(day*86400000).getUTCDate()}</button>`}).join('')+'</div><p>Today · '+money(d.days.find(y=>y.day===d.day)?.sales||0)+'</p><b>Top services · all time</b>'+d.top.map(x=>'<p>'+esc(x.name)+' × '+x.n+'</p>').join('');if(d.slow.length)s.innerHTML+='<b>Delayed services</b>'+d.slow.map(x=>'<p>'+esc(x.name)+' · '+x.n+' delayed</p>').join('');s.querySelectorAll('button').forEach(b=>b.onclick=()=>alert(b.title))}
 chart(r);refresh=setInterval(async()=>{if(modal.open&&!document.hidden)try{chart(await call('stats'))}catch{}},30000)
 button(panel('Checkout'),o.stop?'Resume checkout':'Emergency stop checkout',()=>{if(confirm('Change checkout availability?'))return save('stop')})
 const p=panel('Automation',check('guard','Block loss-making provider orders',o.guard!==false)+check('sync','Sync prices & availability every 30 min',o.sync)+field('hours','Delayed order alert after hours',o.hours||0)+field('low','Low balance threshold · provider currency',o.low||0)+field('cash','Cashback %',o.cash||0)+field('loyal','Points per ₹1 · 100 points = ₹1',o.loyal||0)+field('threshold','Monthly VIP spend ₹',(o.threshold||0)/100)+'<label>Bundles · service ID, quantity, discount %<textarea name="packs" placeholder="123 1000 5">'+esc((o.packs||[]).map(x=>x.join(' ')).join('\n'))+'</textarea></label>')
 submit(p,'Save automation',a=>save('config',a))
 const g=panel('Wallet gift',field('amount','Amount ₹'));submit(g,'Issue one-use code',async a=>{if(confirm('Create a gift worth ₹'+a.amount+'?'))secret(await call('gift',a))})
 const h=panel('Customers by completed spend','<select name="id">'+r.people.map(x=>`<option value="${x.id}">#${x.id} ${esc(x.username||x.name)} · ${money(x.spent)}</option>`).join('')+'</select>'+check('reseller','Reseller')+field('discount','Reseller discount %',0)+check('staff','Ticket staff')+field('msg','Private message','','text'))
 const pick=h.querySelector('select');pick.onchange=()=>{const v=r.people.find(x=>x.id===+pick.value)||{};for(const k of ['staff','reseller'])h.querySelector('[name='+k+']').checked=!!v[k];h.querySelector('[name=discount]').value=v.discount||0};pick.onchange()
 submit(h,'Update customer',a=>{if(confirm('Update access for #'+a.id+'?'))return save('person',a)})
 button(h,'Spending history',async()=>{const d=await call('spend',{id:pick.value});start('Orders · #'+pick.value);panel('History',d.rows.map(x=>`<p>#${x.id} · ${esc(x.name)} · ${money(x.total)} · ${esc(x.status)}<br>${date(x.created)}</p>`).join(''))})
 button(h,'Download Excel',async()=>{const d=await call('export'),a=document.createElement('a');a.download='Notiva.xlsx';a.href='data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,'+d.file;a.click()})
}
async function basket(){
 start('Cart · '+cart.length)
 let sum=0
 for(const it of cart){const p=panel(it.service+' × '+it.qty,esc(it.link)+'<p>'+money(it.quoted_cents)+'</p>');sum+=it.quoted_cents;button(p,'Remove',()=>{cart=cart.filter(x=>x!==it);basket()})}
 if(cart.length)button(panel('Total '+money(sum),'Orders are processed separately. Unsubmitted items remain in this tab.'),'Place orders',async()=>{if(!confirm('Charge up to '+money(sum)+'?'))return;while(cart.length){try{await buy55(cart[0]);cart.shift()}catch(e){basket();throw e}}await fetchAccount();modal.close();show('History')})
}
if(!admin)$('extra55').onclick=run(async()=>{
 await ensureBuyer();const item=selected;start(item.name)
 const v=await call('service',{service:item.id})
 panel('Delivery · '+(v.speed?Math.ceil(v.speed/60)+' min average':item.eta||'No estimate'),v.reviews.map(x=>'<p>★ '+x.stars+' · '+esc(x.body)+'</p>').join('')||'No verified reviews')
 const h=panel('Service tools')
 await fetchAccount()
 if(owner!==user.id){owner=user.id;cart=[]}
 const saved=account.saved.includes(item.id)
 button(h,saved?'Remove favourite':'Save favourite',async()=>{await api('save-service',{service:item.id,saved:!saved});await fetchAccount();modal.close()})
 async function line(){const qty=Number($('orderQty').value),coupon=$('coupon54').value;let link=$('orderUrl').value.trim();if(!/^https?:\/\//i.test(link))link='https://'+link;new URL(link);const q=await api('desk54',{op:'quote',service:item.id,qty,coupon});return {service:item.id,qty,link,coupon,request_id:crypto.randomUUID(),quoted_cents:q.total}}
 button(h,'Add to cart',async()=>{const a=await line();cart.push(a);modal.close();$('orderSheet').close();await basket()})
 const j=panel('Schedule',field('due','Device local time','','datetime-local'))
 submit(j,'Schedule order',async a=>{const l=await line();if(confirm('Charge '+money(l.quoted_cents)+' at the selected time if price and funds allow?')){await call('schedule',{due:Math.floor(Date.parse(a.due)/1000),item:l});modal.close();$('orderSheet').close();alert('Scheduled')}})
})
$('open55').onclick=run(home)
})()
