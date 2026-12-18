const n54=(()=>{
const box=document.createElement('dialog');box.className='desk54';document.body.append(box)
let prompt54,lang=localStorage.lang54==='hi',timer
const t=(a,b)=>lang?b:a,call=(op,a={})=>api('desk54',{op,...a}),money=v=>'₹'+(v/100).toFixed(2)
function run(fn){return async e=>{const b=e.currentTarget;b.disabled=true;try{await fn()}catch(x){alert(x.message)}finally{b.disabled=false}}}
function open(title,html){box.innerHTML=`<header><button id="x54">${t('Close','बंद करें')}</button><h2>${esc(title)}</h2></header>${html}`;$('x54').onclick=()=>box.close();if(!box.open)box.showModal();box.scrollTop=0}
function btn(host,label,fn){const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=run(fn);host.append(b);return b}
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();prompt54=e})
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{})
async function hub(){
 const r=user?await api('desk54'):null,o=r?.offers||{}
 open(t('My Notiva','मेरा नोटिवा'),`<section id="tools54" class="tools54"></section><section id="more54"></section>`)
 const host=$('tools54')
 btn(host,lang?'English':'हिंदी',()=>{lang=!lang;localStorage.lang54=lang?'hi':'en';translate();return hub()})
 btn(host,t('Install app','ऐप इंस्टॉल करें'),async()=>{if(prompt54){await prompt54.prompt();prompt54=null}else alert(t('Open your browser menu and choose Install app or Add to Home screen.','ब्राउज़र मेन्यू से होम स्क्रीन पर जोड़ें चुनें।'))})
 btn(host,t('Live support','सहायता'),()=>{box.close();show('Support')})
 if(!r){btn(host,t('Sign in','लॉग इन'),()=>{box.close();show('Profile')});return}
 btn(host,t('My orders','मेरे ऑर्डर'),()=>{box.close();show('History')})
 btn(host,t('Wallet history','वॉलेट इतिहास'),()=>ledger())
 if(o.daily&&!user.is_guest)btn(host,r.member.day===r.day?t('Claimed today','आज मिल गया'):t('Check in +','रोज़ का इनाम +')+money(o.daily),async()=>{await call('daily');await fetchAccount();await hub()}).disabled=r.member.day===r.day
 if('PushManager' in window && 'serviceWorker' in navigator)btn(host,t('Order alerts','ऑर्डर अलर्ट'),async()=>{
 const sw=await navigator.serviceWorker.ready;let sub=await sw.pushManager.getSubscription()
 if(sub&&confirm(t('Disable alerts on this device? Cancel to reconnect.','अलर्ट बंद करें? फिर से जोड़ने के लिए रद्द करें।'))){await call('device',{sub,remove:true});await sub.unsubscribe();return}
 if(!sub){if(await Notification.requestPermission()!=='granted')throw Error('Allow notifications in browser settings');sub=await sw.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:r.key})}
 await call('device',{sub});alert(t('Alerts enabled','अलर्ट चालू हैं'))
 })
 const deals=[r.member.vip?'VIP · '+(o.vip||0)+'%':'',r.member.discount?t('Personal','व्यक्तिगत')+' '+r.member.discount+'%':'',o.first?t('First deposit bonus ','पहली जमा पर बोनस ')+o.first+'%':'',o.bulk&&o.minimum?o.minimum+'+ · '+o.bulk+'%':'',o.flash&&o.end>Date.now()/1000?t('Flash sale ','फ़्लैश सेल ')+o.flash+'% · '+new Date(o.end*1000).toLocaleString():''].filter(Boolean)
 $('more54').innerHTML=deals.map(x=>'<p>'+esc(x)+'</p>').join('')+r.jobs.map(j=>`<p>#NV${j.oid} · ${esc(j.kind)} · ${esc(j.state)}</p>`).join('')||t('Order requests will appear here.','ऑर्डर अनुरोध यहाँ दिखेंगे।')
}
async function ledger(before){
 const r=await call('ledger',{before})
 if(!before)open(t('Wallet history','वॉलेट इतिहास'),'<section id="ledger54"></section>')
 $('older54')?.remove()
 $('ledger54').insertAdjacentHTML('beforeend',r.rows.map(x=>`<div class="line54"><strong>${money(x.amount)}</strong> · ${esc(x.reason)}<br><small>${new Date(x.created*1000).toLocaleString()}</small></div>`).join('')||t('No more entries','और कोई लेनदेन नहीं'))
 if(r.rows.length===50)btn(box,t('Older','पुराने'),()=>ledger(r.rows.at(-1).id)).id='older54'
}
function progress(d){
 const done=d.status==='Complete',known=done||Number.isInteger(d.remaining)
 const amount=done?d.qty:Math.max(0,d.qty-d.remaining)
 return `<p>${esc(d.status)} · ${known?amount+' / '+d.qty:t('Quantity ','मात्रा ')+d.qty}</p>${known?'<progress max="'+d.qty+'" value="'+amount+'"></progress>':''}${!done&&d.eta?'<p>ETA · '+esc(d.eta)+'</p>':''}`
}
function order(host,d){
 const wrap=document.createElement('section');wrap.className='tools54';wrap.innerHTML='<div style="grid-column:1/-1">'+progress(d)+'</div>';host.append(wrap)
 btn(wrap,t('Reorder','फिर से ऑर्डर'),()=>{const item=catalog.find(x=>x.id===d.service);if(!item)throw Error('Service unavailable');openOrder(item);$('orderUrl').value=d.link;$('orderQty').value=d.qty;updateTotal()})
 btn(wrap,t('Invoice','बिल'),()=>{
 open('NOTIVA · #NV'+d.id,`<section><h3>${t('Order invoice','ऑर्डर बिल')}</h3><p>${new Date(d.created*1000).toLocaleString()}</p><p>${esc(d.name)} × ${d.qty}</p><p>${esc(d.status)}</p><h2>${money(d.total)}</h2><small>${t('Wallet order · Not a tax invoice','वॉलेट ऑर्डर · कर चालान नहीं')}</small></section>`)
 btn(box,t('Print / Save PDF','प्रिंट / PDF सेव करें'),()=>window.print())
 })
 btn(wrap,t('Tracking link','ट्रैकिंग लिंक'),async()=>{
 open('#NV'+d.id,`<section id="link54">${t('Anyone with the link can see status and quantity for 7 days. Creating a link replaces the previous one.','लिंक से 7 दिन तक स्थिति और मात्रा दिखेगी। नया लिंक पुराना बदल देगा।')}</section>`)
 btn(box,t('Create link','लिंक बनाएँ'),async()=>{const r=await call('share',{id:d.id});const input=document.createElement('input');input.readOnly=true;input.value=location.origin+'/#track='+r.token;$('link54').replaceChildren(input);input.select();btn($('link54'),t('Copy','कॉपी'),()=>navigator.clipboard.writeText(input.value))})
 btn(box,t('Revoke','लिंक हटाएँ'),async()=>{await call('revoke',{id:d.id});box.close()})
 })
 const kind=d.status==='Complete'?'Refill':/processing|pending|in progress/i.test(d.status)?'Cancel':''
 if(kind)btn(wrap,kind==='Refill'?t('Request refill','रीफ़िल अनुरोध'):t('Request cancellation','रद्द करने का अनुरोध'),async()=>{if(confirm(t('Send request for admin review?','एडमिन को अनुरोध भेजें?'))){await call(kind,{id:d.id});await hub()}})
}
async function track(){
 const token=location.hash.slice(7)
 try{const d=await api('track54',{token});open('#NV'+d.id,'<section>'+progress(d)+'</section>');box.onclose=()=>{box.onclose=null;history.replaceState(null,'','/')};setTimeout(()=>{if(box.open&&location.hash==='#track='+token)track()},30000)}catch(e){open('Tracking','<section>'+esc(e.message)+'</section>')}
}
function translate(){
 const map={'Home':'होम','Wallet':'वॉलेट','Orders':'ऑर्डर','Profile':'प्रोफ़ाइल','Support':'सहायता','History':'इतिहास','All services':'सभी सेवाएँ','Buy':'खरीदें','Order total':'ऑर्डर राशि','Quantity':'मात्रा','Submit order →':'ऑर्डर करें →','Continue to payment →':'भुगतान करें →','Add funds':'पैसे जोड़ें','Sign in':'लॉग इन','Create account':'खाता बनाएँ','My Notiva':'मेरा नोटिवा','Track order →':'ऑर्डर देखें →','Processing':'प्रक्रिया में','Complete':'पूरा हुआ','View subscriptions':'सब्सक्रिप्शन देखें','Coupon (optional)':'कूपन (वैकल्पिक)','Order placed':'ऑर्डर दर्ज हुआ','All statuses':'सभी स्थितियाँ','Payment details':'भुगतान विवरण','Close':'बंद करें','Back':'वापस'}
 const dict=lang?map:Object.fromEntries(Object.entries(map).map(([k,v])=>[v,k]))
 document.documentElement.lang=lang?'hi':'en'
 document.querySelectorAll('nav,button,.heading,.field span,#orderForm .row,#pageTitle,.history-card summary small').forEach(el=>{for(const n of el.childNodes){if(n.nodeType===3&&Object.hasOwn(dict,n.data.trim()))n.data=n.data.replace(n.data.trim(),dict[n.data.trim()])}})
}
$('hub54').onclick=run(hub)
setInterval(()=>{if(!document.hidden&&user)call('pulse').catch(()=>{})},40000)
setTimeout(()=>{if(user)call('pulse').catch(()=>{})},1800)
if(location.hash.startsWith('#track='))track()
translate()
new MutationObserver(()=>{if(lang){clearTimeout(timer);timer=setTimeout(translate,100)}}).observe(document.body,{subtree:true,childList:true})
return {order}
})()
if(location.hash==='#orders54'){setTimeout(()=>{if(user)show('History')},1600)}
