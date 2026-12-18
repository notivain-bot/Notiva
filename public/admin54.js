(()=>{
const panel=document.createElement('dialog');panel.className='desk54';document.body.append(panel)
const money=n=>'₹'+(n/100).toFixed(2),get=id=>panel.querySelector('#'+id)
async function load54(){
 const d=await api('admin/desk54'),o=d.options
 const field=(key,label,v=o[key]??0,type='number')=>`<label>${label}<input type="${type}" name="${key}" value="${esc(v)}" ${type==='number'?'min="0" step="any"':''}></label>`
 const check=(key,title,value)=>`<label><input type="checkbox" name="${key}" ${value?'checked':''}> ${title}</label>`
 panel.innerHTML=`<header><button type="button" id="close54">Close</button><h2>Store controls</h2>${d.online} active accounts · last 90 seconds</header>
 <section><h3>Completed orders · IST</h3>${Object.entries(d.stats).map(([k,[count,sales,margin,missing]])=>`<div class="line54"><b>${k} · ${count} orders</b><br>${money(sales)} revenue · ${money(margin)} estimated gross profit<br><small>${missing} missing costs excluded from profit</small></div>`).join('')}<small>By order date. Excludes bonuses, fees and overhead.</small>
 <details><summary>Enter actual fulfilment cost</summary><form data-op="cost">${field('id','Order ID','')}${field('cost','Total cost ₹','')}<button>Save cost</button></form></details></section>
 <section><h3>Customer requests · ${d.jobs.length}</h3>${d.jobs.map(j=>`<div class="line54"><b>${j.kind} · #NV${j.oid}</b><p>${esc(j.name)} · User ${j.uid} · ${esc(j.status)}<br>Service ${esc(j.route||'—')} · Provider order ${esc(j.remote||'—')}<br>${esc(j.link)}</p><button data-job="${j.id}" data-yes="1">${j.kind==='Cancel'?'Confirm cancellation & refund':'Mark refill done'}</button> <button data-job="${j.id}">Decline</button></div>`).join('')||'No pending requests'}</section>
 <section><h3>VIP, pricing & access</h3><form data-op="member" id="member54"><label>Customer<select name="id" required><option value="">Select customer</option>${data.users.filter(x=>x.role==='user').map(x=>`<option value="${x.id}">#${x.id} · ${esc(x.username||x.name)}${d.members.find(y=>y.uid===x.id)?.blocked?' · Suspended':''}</option>`).join('')}</select></label>${field('discount','Personal discount %',0)}${check('vip','VIP member')}${check('blocked','Suspend account')}<button>Update account</button></form></section>
 <section><h3>Store settings</h3><form data-op="settings">${check('maintenance','Pause checkout for maintenance',o.maintenance)}
 ${check("auto_refill","Send refill requests directly to the original provider",o.auto_refill)}
 <p>Use 0 to disable. Only the largest order discount applies. Coupons can be reused.</p>
 <div class="pair54">${field('first','First deposit %')}${field('daily','Daily reward ₹',(o.daily||0)/100)}${field('vip','VIP discount %')}${field('minimum','Bulk minimum qty')}${field('bulk','Bulk discount %')}${field('coupon','Coupon code',o.coupon||'','text')}${field('promo','Coupon %')}${field('flash','Flash sale %')}</div>
 ${field('end','Sale ends (device time)',o.end?new Date(o.end*1000-new Date(o.end*1000).getTimezoneOffset()*60000).toISOString().slice(0,16):'','datetime-local')}
 <label>Backup services · primary ID then equivalent backup ID, one pair per line<textarea name="routes" rows="4" placeholder="123 p2::456">${esc(Object.entries(o.routes||{}).map(x=>x.join(' ')).join('\n'))}</textarea></label><small>Match services carefully. Switches only on explicit availability or balance errors when the backup cost fits the sale price.</small>
 <button>Save store settings</button></form></section><section>Daily local backups · last snapshot ${d.backup?new Date(d.backup*1000).toLocaleString():'pending'}</section>`
 get('close54').onclick=()=>panel.close()
 const f=get('member54'),el=f.elements
 el.id.onchange=()=>{const v=d.members.find(x=>x.uid===+el.id.value)||{};el.vip.checked=!!v.vip;el.blocked.checked=!!v.blocked;el.discount.value=v.discount||0}
 async function send(b,a){b.disabled=true;try{await api('admin/desk54',a);await load54();panel.scrollTop=0;alert('Saved')}catch(e){alert(e.message)}finally{b.disabled=false}}
 panel.querySelectorAll('form').forEach(f=>f.onsubmit=e=>{e.preventDefault();const a=Object.fromEntries(new FormData(f));a.op=f.dataset.op;for(const c of f.querySelectorAll('[type=checkbox]'))a[c.name]=c.checked;if('end' in a)a.end=a.end?Date.parse(a.end)/1000:0;if(confirm('Save these changes?'))send(e.submitter,a)})
 panel.querySelectorAll('[data-job]').forEach(b=>b.onclick=()=>{if(confirm('Verify the provider outcome first. Proceed with '+b.textContent+'?'))send(b,{op:'job',id:b.dataset.job,accept:!!b.dataset.yes})})
 if(!panel.open)panel.showModal()
}
$('launch54').onclick=()=>load54().catch(e=>alert(e.message))
})()
