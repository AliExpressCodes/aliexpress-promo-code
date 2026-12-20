
const picker=document.querySelector('.picker'),trigger=picker.querySelector('summary');
document.addEventListener('click',e=>{if(!picker.contains(e.target)||e.target.closest('a'))picker.open=false});
picker.addEventListener('keydown',e=>{
 if(e.key==='Escape'){picker.open=false;trigger.focus()}
 if(['ArrowDown','ArrowUp'].includes(e.key)){
 e.preventDefault();picker.open=true;
 const items=[...picker.querySelectorAll('a')],i=items.indexOf(document.activeElement);
 items[i<0?(e.key==='ArrowDown'?0:items.length-1):(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length].focus()
 }
});
picker.addEventListener('focusout',e=>{if(e.relatedTarget&&!picker.contains(e.relatedTarget))picker.open=false});

const amount=document.querySelector('input'),group=document.querySelector('nav select'),cards=[...document.querySelectorAll('article:not([data-exclusive])')];
const dateUS=document.getElementById('usDate');
if(dateUS) dateUS.oninput=filter;
function filter(){
 const day=dateUS?.value;
 let count=0;
 for(const card of cards){
 const {min,group:g,off}=card.dataset;
 card.hidden=!!((day&&(day<card.dataset.start||day>card.dataset.end))||(group.value&&g&&group.value!==g)||(amount.value!==''&&(card.dataset.rule==='gte'?+amount.value<+min:+amount.value<=+min)));
 card.style.order=amount.value?-off:0;
 if(!card.hidden)count++;
 }

 const out=document.getElementById('estimate');
 out.textContent='';
 if(group.value && amount.value && amount.validity.valid){
 const top=cards.filter(c=>!c.hidden).sort((a,b)=>b.dataset.off-a.dataset.off)[0];
 const usd=new Intl.NumberFormat(document.documentElement.lang,{style:'currency',currency:'USD'});
 if(top)out.append(out.dataset.best+' '+usd.format(+top.dataset.off)+' ',top.querySelector('.tapcode').cloneNode(true),' · '+out.dataset.total+' '+usd.format(+amount.value-top.dataset.off));
 else out.textContent=out.dataset.empty;
 }
 document.querySelector('#status').textContent=document.getElementById('status').dataset.label+' '+count;
}
amount.oninput=group.onchange=filter;filter();

const notice=document.createElement('output');
notice.id='copyNotice';
notice.setAttribute('role','status');
document.body.append(notice);
document.addEventListener('click',async event=>{
 const target=event.target.closest('.tapcode');
 if(!target)return;
 const value=target.querySelector('code').textContent;
 try{
  await navigator.clipboard.writeText(value);
  notice.textContent=target.dataset.ok+' ✓ '+value;
  clearTimeout(notice.timer);
  notice.timer=setTimeout(()=>notice.textContent='',1800);
 }catch{prompt(target.dataset.copy,value)}
});
