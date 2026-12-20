const byId=id=>document.getElementById(id);
const field=byId('sum'), output=byId('result');
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
fetch('../coupons.json').then(r=>r.json()).then(({offers})=>{
 function update(){
  const v=field.valueAsNumber;
  if(!field.value||!field.validity.valid){output.textContent='Enter a valid subtotal.';return}
  const top=offers.filter(o=>o.scope===byId('market').value &&
      ['any',byId('buyer').value].includes(o.customer) &&
      (o.minimum_inclusive?v>=o.minimum_order:v>o.minimum_order))
      .sort((a,b)=>b.discount-a.discount)[0];
  output.textContent=top?top.code+' · Save '+usd.format(top.discount)+' · Estimated subtotal '+usd.format(v-top.discount):'No matching offer.';
 }
 document.addEventListener('input',update);
 update();
}).catch(()=>output.textContent='Could not load offers. Check the global list.');
