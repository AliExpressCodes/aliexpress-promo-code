(()=>{
const script=document.currentScript
const {site,repository,service}=script.dataset
const lang=document.documentElement.lang.split('-')[0]
const words={
 en:'Checkout reports|Worked|Didn’t work|No reports yet|Unverified visitor reports|Last reported success|Public GitHub report. Sign in and submit without order details.|Reports unavailable|Publisher check|Saved|Try again',
 ar:'تجارب الدفع|نجح|لم ينجح|لا تقييمات بعد|تجارب الزوار غير مؤكدة|آخر نجاح أبلغ عنه زائر|تقييم علني على GitHub. سجّل الدخول وأرسل دون بيانات طلبك.|التقييمات غير متاحة|فحص الناشر|تم الحفظ|حاول مجددًا',
 uk:'Відгуки|Спрацював|Не спрацював|Ще немає відгуків|Неперевірені відгуки|Останній успіх|Публічний відгук у GitHub. Увійдіть і не вказуйте дані замовлення.|Відгуки недоступні|Перевірка автора|Збережено|Спробуйте ще раз',
 fr:'Avis au paiement|Fonctionne|Échec|Aucun avis|Avis non vérifiés|Dernier succès signalé|Avis public sur GitHub. Connectez-vous sans indiquer de données de commande.|Avis indisponibles|Test de l’éditeur|Enregistré|Réessayer',
 es:'Experiencias|Funcionó|No funcionó|Sin opiniones|Opiniones sin verificar|Último éxito comunicado|Informe público en GitHub. Inicia sesión y no incluyas datos del pedido.|Opiniones no disponibles|Prueba del editor|Guardado|Reintentar',
 de:'Erfahrungen|Gültig|Abgelehnt|Noch keine Berichte|Unbestätigte Berichte|Letzter Erfolg|Öffentlicher GitHub-Bericht. Anmelden und keine Bestelldaten angeben.|Berichte nicht verfügbar|Test des Herausgebers|Gespeichert|Erneut versuchen',
 it:'Segnalazioni|Ha funzionato|Non ha funzionato|Nessuna segnalazione|Segnalazioni non verificate|Ultimo successo segnalato|Segnalazione pubblica su GitHub. Accedi senza indicare dati dell’ordine.|Dati non disponibili|Test dell’editore|Salvato|Riprova',
 pt:'Avaliações|Funcionou|Não funcionou|Sem avaliações|Avaliações não verificadas|Último sucesso relatado|Relato público no GitHub. Entre sem informar dados do pedido.|Avaliações indisponíveis|Teste do editor|Salvo|Tentar novamente',
 pl:'Opinie|Działa|Nie działa|Brak opinii|Niezweryfikowane opinie|Ostatni zgłoszony sukces|Publiczna opinia w GitHub. Zaloguj się i nie podawaj danych zamówienia.|Opinie niedostępne|Test wydawcy|Zapisano|Spróbuj ponownie'
}
const [title,yes,no,empty,label,last,notice,offline,check,saved,retry]=(words[lang]||words.en).split('|')
const el=(tag,text)=>{const node=document.createElement(tag);node.textContent=text;return node}
const boxes=[...document.querySelectorAll('[data-report]')]
const json=async(url,init)=>{const r=await fetch(url,init);if(!r.ok)throw Error();return r.json()}
const key=o=>[o.campaign||o.id.split(':')[0],o.code,o.customer].join(':')
function summary(c){
 if(!c)return offline
 if(!c.total)return empty
 return yes+' '+c.worked+' / '+c.total+' ('+c.success_rate_percent+'%) · '+no+' '+c.failed+(c.last_reported_success?' · '+last+' '+c.last_reported_success.slice(0,10):'')
}
function render(box,item){
 const details=el('details','')
 details.className='coupon-proof'
 const header=el('summary',title+(item.community?.total?' · '+item.community.total:''))
 const info=el('span',summary(item.community))
 info.setAttribute('role','status')
 details.append(header,info,el('span',label))
 if(item.publisher_check){
   const evidence=el('a',check+' · '+item.publisher_check.result+' · '+item.publisher_check.checked_at.slice(0,10))
   evidence.href=item.publisher_check.evidence_url
   details.append(evidence)
 }
 if(!service)details.append(el('span',notice))
 const actions=el('div','')
 for(const worked of [true,false]){
   const button=el(service?'button':'a',worked?yes:no)
   if(!service){
     const url=new URL('https://github.com/'+repository+'/issues/new')
     url.searchParams.set('title','[coupon] '+(worked?'worked':'failed')+' '+item.report_id)
     url.searchParams.set('body',item.code+' · '+item.customer+' · '+item.country+' · USD '+item.discount+' · '+item.start+' to '+item.end+'\n\n'+notice)
     button.href=url.href
     button.target='_blank';button.rel='noopener noreferrer'
   }else{
     button.type='button'
     button.onclick=async()=>{
       try{
         for(const b of actions.children)b.disabled=true
         const device=localStorage.getItem('coupon-report-device')||crypto.randomUUID()
         localStorage.setItem('coupon-report-device',device)
         const response=await json(service+'/api/reports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({site,offer:item.id,worked,device})})
         item.community=response
         for(const mirror of boxes.filter(b=>b.dataset.report===box.dataset.report)){
           mirror.querySelector('summary').textContent=title+' · '+response.total
           mirror.querySelector('[role=status]').textContent=saved+' · '+summary(response)
         }
       }catch{info.textContent=retry}
       finally{for(const b of actions.children)b.disabled=false}
     }
   }
   actions.append(button)
 }
 details.append(actions)
 box.replaceChildren(details)
}
const endpoint=new URL('api/v1/coupons.json',script.src)
json(endpoint).then(async data=>{
 let live
 if(service){
  try{live=await json(service+'/api/coupons?site='+site)}catch{}
 }
 for(const box of boxes){
   const found=data.offers.find(item=>key(item)===box.dataset.report)
   if(!found)continue
   const record=live?.offers.find(item=>item.id===found.id)
   if(record)found.community=record.community
   render(box,found)
 }
}).catch(()=>{for(const box of boxes)box.textContent=offline})
})()
