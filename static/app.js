'use strict';
const $=id=>document.getElementById(id), app=$('app'), dialog=$('dialog');
const query=new URLSearchParams(location.search), room=query.get('room'), tv=query.has('tv');
const key=new URLSearchParams(location.hash.slice(1)).get('host');
const host=!!key&&!tv, seatKey='holly-'+room;
let token=(tv||host)?null:localStorage.getItem(seatKey), state, book, deck, notice, clockOffset=0;
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const kinds={choice:'Multiple choice',multi:'Select multiple answers',slide:'Round announcement',speaker:'Who said it?',exact:'Exact number',closest:'Closest guess',measure:'Measurement · within a percentage',manual:'Written · manual grading',greed:'Greed',average:'Under the average',pair:'Steal or Share',x:'Guess the X',leader:'Guess the leader',rank:'Guess your rank',ghost:'Guess the host’s rank'};
const modes={normal:'Standard',predict:'Predict how many get it right',bet:'Hubris · Bet on your answer'};
const decisions={predict:'Prediction',bet:'Hubris'};
const pre=['measure','choice','multi','speaker','exact','closest','average','greed'];
const btn=(a,t,c='alt',dis=false)=>`<button type="button" class="${c}" data-action="${a}" ${dis?'disabled':''}>${t}</button>`;
const photo=q=>q.image?`<a href="${esc(q.image)}" target="_blank"><img class="photo" ${/niki zijn commentaar/i.test(q.prompt)?'data-comment':''} src="${esc(q.image)}" alt="Question attachment"></a>`:'';
// Fit sideways handwritten comments to the available width, including on phones.
document.addEventListener('load',event=>{
 const img=event.target;
 if(!img.matches?.('img[data-comment]')||img.naturalHeight<=img.naturalWidth)return;
 const frame=img.parentElement;
 frame.classList.add('comment-frame');
 frame.style.aspectRatio=img.naturalHeight+'/'+img.naturalWidth;
 frame.addEventListener('click',e=>{
   e.preventDefault();
   frame.classList.toggle('zoomed');
 });
},true);
const forest=`<svg viewBox="0 0 310 204" aria-hidden="true"><circle cx="192" cy="96" r="68" fill="#ffcf74"/><path d="M0 204Q116 92 310 168V204" fill="#9dc6af"/>${[56,109,245,283].map((x,i)=>`<path transform="translate(${x} 187) scale(${[.65,1,1.3,.74][i]})" d="M0 -123L-28 -65H-17L-40 -26H-26L-47 4H47L26 -26H40L17 -65H28Z" fill="#0a362e"/>`).join('')}<path fill="ivory" d="M0 204Q57 157 152 183T310 165V204"/><text x="24" y="46" font-size="29" fill="white">✧　·　　　✴</text></svg>`;
function qr(text){
 const code=new QRCode(0,1);code.addData(text);code.make();
 let path='';
 code.modules.forEach((row,y)=>row.forEach((b,x)=>{if(b)path+=`M${x+4} ${y+4}h1v1h-1z`}));
 const n=code.modules.length+8;
 return `<svg class="qr" viewBox="0 0 ${n} ${n}" shape-rendering="crispEdges"><path d="${path}"/></svg><p>${esc(text)}</p>`;
}
function toast(msg){
 let el=$('toast'); (dialog.open?dialog:document.body).append(el);
 el.textContent=msg;el.hidden=false;clearTimeout(notice);notice=setTimeout(()=>el.hidden=true,4500);
}
function modal(html){
 document.body.append($('toast'));
 dialog.innerHTML=html; if(!dialog.open)dialog.showModal();dialog.scrollTop=0;
}
async function request(op='poll',extra={}){
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),op==='upload'?60000:5000);
 let r;
 try{r=await fetch('/api',{signal:controller.signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op,room,key,token,...extra})})}finally{clearTimeout(timeout)}
 const data=await r.json();
 if(!r.ok)throw Error(data.error);
 return data;
}
function home(){
 deck=JSON.parse(JSON.stringify(book.deck));
 $('nav').innerHTML=btn('setup','Seats & timing');
 app.innerHTML=`<section class="card hero">${forest}<small>Christmas night · Five players</small><h1>Your family quiz</h1>
 <p>${deck.questions.length} questions · ${deck.reserve}s personal reserve</p>
 <div class="row">${btn('create','Start live quiz','')}${btn('practice','Practice','ghost')}</div></section>
 <div class="grid"><section class="card"><div class="row"><h2>Questions</h2><div class="end">${btn('add','+ Add question','red')}</div></div>
 ${deck.questions.map((q,i)=>`<div class="row item"><div class="number">${i+1}</div><div class="flex"><small class="badge">${q.comeback?'Comeback ×2 · ':''}${decisions[q.before]?decisions[q.before]+' · ':''}${kinds[q.kind]} · ${q.kind==="slide"?"Untimed":q.seconds+"s"}</small><p>${esc(q.prompt)}</p></div>
 <div class="actions">${btn('up:'+i,'↑','alt',!i)}${btn('down:'+i,'↓','alt',i===deck.questions.length-1)}${btn('edit:'+i,'Edit')}${btn('preview:'+i,'Preview','ghost')}</div></div>`).join('')}</section>
 <aside><section class="card"><h2>Play in advance</h2><p class="muted">Your locked guesses count only for the host comparison. Both rounds of Steal or Share count for everyone too.</p>
 ${deck.questions.map((q,i)=>q.preplay?`<div class="row item"><b class="flex">${i+1}. ${kinds[q.kind]}</b>${btn('prior:'+i,q.prior===null?'Answer':'✓ Locked','alt',q.prior!==null)}</div>`:'').join('')}
 </section><section class="card"><h2>Saved sessions</h2>
 ${book.games.map(g=>`<a class="item" style="display:block" href="?room=${g.room}#host=${key}">${g.practice?'Practice':'Live'} · ${g.date}</a>`).join('')||'Your sessions will appear here.'}</section></aside></div>`;
}
async function save(){
 book=await request('save',{deck,revision:book.revision});dialog.close();home();
}
const field=(id,label,value,min=-1000000,max=1000000)=>`<label>${label}<input id="${id}" type="number" value="${value}" min="${min}" max="${max}"></label>`;
const toggle=(id,label,value)=>`<label><input id="${id}" type="checkbox" ${value?'checked':''}>${label}</label>`;
const select=(id,label,opts,v)=>`<label>${label}<select id="${id}">${Object.entries(opts).map(([k,t])=>`<option value="${k}" ${k==v?'selected':''}>${esc(t)}</option>`).join('')}</select></label>`;
function setup(){
 modal(`<h2>Seats around the table</h2><p>Enter clockwise order, with you last. The first two players pair up first.</p>
 <div class="two">${deck.names.map((n,i)=>`<label>${i==5?'Host':'Seat '+(i+1)}<input id="n${i}" maxlength="30" value="${esc(n)}"></label>`).join('')}</div>
 ${field('reserve','Personal reserve · seconds',deck.reserve,0,3600)}
 <h3>Hubris</h3>
 <div class="two">
 ${field('betBudget','Total budget per player',deck.betBudget??20,1)}
 ${field('betMax','Max bet per question',deck.betMax??5,1)}
 </div>
 <p class="muted">Each bet is limited by the maximum and the player’s remaining budget. Winnings do not refill the budget.</p>
 <p>Changes apply to new sessions only.</p><div class="row">${btn('settings','Save settings','')}${btn('close','Cancel')}</div>`);
}
let editing,index;
function edit(i){
 index=i;editing={...(deck.questions[i]||{...book.defaults,kind:'choice'})};
 const q=editing;
 modal(`<h2>${i<deck.questions.length?'Edit':'New'} question</h2>
 ${select('kind','Type',kinds,q.kind)}
 <label>Question<textarea id="prompt" rows="3">${esc(q.prompt)}</textarea></label>
 <div id="attachment">${photo(q)}</div><label>Optional photo<input id="file" type="file" accept="image/png,image/jpeg,image/webp"></label>
 ${btn('removePhoto','Remove photo','ghost')}
 <div id="rules"></div><div id="challenge"></div>
 <div id="timing">
 ${toggle('comeback','Comeback · Double points for last place',q.comeback)}
 <p class="muted">At the start of this question, everyone tied for last gets double gains. Penalties stay the same.</p>
 <div class="two">${field('seconds','Answer time · seconds',q.seconds,1)}<div id="prize"></div></div>
 ${toggle('overtime','Allow personal overtime',q.overtime)}</div><div id="visibility"></div>
 <div class="row">${btn('commit','Save question','')}${btn('close','Cancel')}${i<deck.questions.length?btn('copy','Duplicate')+btn('delete','Delete','ghost'):''}</div>`);
 $('kind').onchange=()=>{
   editing={...book.defaults,kind:$('kind').value,image:editing.image};
   if(editing.kind==='multi'){editing.choices=['','',''];editing.correct=[]}
   if(editing.kind==='x'){editing.high=999;editing.points=12}
   if(editing.kind==='manual')editing.points=2;
   if(['closest','exact'].includes(editing.kind))editing.correct=1;
   rules();
 };
 rules();
}
function choiceRow(text='',correct=false){
 return `<div class="choice-row"><input type="checkbox" aria-label="Correct choice" ${correct?'checked':''}>
 <input type="text" aria-label="Choice" placeholder="Choice" value="${esc(text)}">
 ${btn('removeOption','Remove','ghost')}</div>`;
}
function rules(){
 const q=editing,k=q.kind;
 $('challenge').innerHTML='';
 $('timing').hidden=k==='slide';
 if(k==='slide'){
   $('rules').innerHTML='<p class="hint">This stays on screen until you move on. No answers or timer.</p>';
   $('visibility').innerHTML=toggle('showBoard','Show leaderboard with scores',q.showBoard);
   $('prize').innerHTML='';
   return;
 }
 let html='';
 if(k==='multi')html=`<p>Tick every correct choice. Each correct pick earns 1 point and each wrong pick loses 1.</p>
 <div id="multiRows">${q.choices.map((t,i)=>choiceRow(t,q.correct.includes(i))).join('')}</div>
 ${btn('addOption','+ Add choice')}`;
 if(k==='choice')html=`<label>Choices · one per line, blank lines ignored<textarea rows="6" id="choices">${esc(q.choices.join('\n'))}</textarea></label>${field('correct','Correct choice number (first = 1)',q.correct+1,1)}`;
 if(k==='speaker')html=select('correct','Speaker',deck.names,q.correct);
 if(['average','closest','exact','x'].includes(k))html=`<div class="two">${field('low','Minimum',q.low)}${field('high','Maximum',q.high)}</div>`;
 if(['closest','exact'].includes(k))html+=field('correct','Correct number',q.correct);
 if(k==='measure')html=`<label>Target measurement<input id="measurement" inputmode="decimal" value="${esc(q.correct||'')}" placeholder="e.g. 1.75"></label>
 <div class="two"><label>Unit<input id="unit" maxlength="24" value="${esc(q.unit)}" placeholder="cm, kg, m…"></label>${field('tolerance','Tolerance %',q.tolerance,0,100)}</div>
 <p>Every guess within the percentage above or below the target counts.</p>`;
 if(k==='average')html+=field('offset','Add to average',q.offset);
 if(k==='pair')html=`<p>Points for your decision and your partner’s decision</p><div class="two">${['share','lose','steal','both'].map((f,i)=>field(f,['Share / Share','Share / Steal','Steal / Share','Steal / Steal'][i],q[f])).join('')}</div>`;
 if(k==='x')html+=`<div class="two">${field('samples','Number of draws',q.samples,1,50)}${field('tolerance','Tolerance %',q.tolerance,0,100)}${field('solo','Solo prize',q.solo)}${field('pickTime','Pick time · seconds',q.pickTime,1)}</div>`;
 if(k==='greed')html=`<div class="two">${field('greedMax','Highest number',q.greedMax??5,2)}${field('greedMultiplier','Point multiplier',q.greedMultiplier??1,1)}</div>
 <p id="greedSummary"></p><span class="muted">The most popular repeated pick scores zero. Highest breaks a tie.</span>`;
 $('rules').innerHTML=`<div class="hint">${html||kinds[k]}</div>`;
 if(k==='greed'){
   let oldMax=q.greedMax??5;
   const refresh=()=>{
     const max=Number($('greedMax').value), multiplier=Number($('greedMultiplier').value);
     $('greedSummary').textContent=max>=2&&multiplier>=1?greedRule(max,multiplier):'Enter a maximum of at least 2 and a multiplier of at least 1.';
   };
   $('greedMax').oninput=$('greedMultiplier').oninput=refresh;
   $('greedMax').onchange=()=>{
     const max=Number($('greedMax').value);
     if(max<2||!$('greedMax').checkValidity())return;
     // Keep a literal range such as "kies 1-5" in sync when the host changes it.
     $('prompt').value=$('prompt').value.replace(/\b1(\s*[-–]\s*)(\d+)\b/, (text,dash,n)=>Number(n)===oldMax?'1'+dash+max:text);
     oldMax=max;
   };
   refresh();
 }
 $('prize').innerHTML=['pair','greed','multi'].includes(k)?'':field('points',k==='x'?'Group pool':k==='manual'?'Maximum points':'Points',q.points,0);
 $('visibility').innerHTML=(pre.includes(k)||k==='x'?toggle('live',k==='x'?'Reveal X after each duel':'Show live result after locking',q.live):'')+(pre.includes(k)?toggle('preplay','Include in host preplay',q.preplay):'')+(q.prior!==null?'<p>Saving resets the locked host guess.</p>':'');
 if(['measure','choice','speaker','multi','exact','manual'].includes(k)){
   $('challenge').innerHTML=select('before','Round mode',modes,q.before||'normal')+
     '<div id="decisionSettings"></div>';
   const renderDecision=()=>{
     const mode=$('before').value,bet=mode==='bet';
     $('prize').hidden=bet;
     if($('preplay')){
       $('preplay').disabled=bet;
       if(bet)$('preplay').checked=false;
     }
     $('decisionSettings').innerHTML=mode==='normal'?'':field('decisionTime','Time to '+(bet?'bet':'predict')+' · seconds',q.decisionTime??15,1,3600)+
       (bet?`<p>Gain or lose your stake instead of normal points. Each player has ${deck.betBudget??20} to spend across the round and can bet up to ${Math.min(deck.betBudget??20,deck.betMax??5)} per question. Change this in Seats & timing.</p>`
       :field('bonus','Bonus for exact prediction',q.bonus??3,0)+'<p>Count all five players. Normal answer scoring still applies.</p>')+
       (k==='manual'?(bet?'<p>Mark each answer Right or Wrong.</p>':'<p>Only full marks count as correct.</p>'):k==='multi'?'<p>Only an exact set of choices counts as correct.</p>':'');
   };
   $('before').onchange=renderDecision;
   renderDecision();
 }
}
function readChoices(text,number){
 const choices=text.split(/\r\n?|\n/).map(line=>line.trim()).filter(Boolean);
 if(choices.length<2)throw Error('Enter at least two choices, each on a separate line.');
 if(!Number.isInteger(number)||number<1||number>choices.length)
   throw Error('Choose a correct answer from 1 to '+choices.length+'. Count only filled lines.');
 return {choices,correct:number-1};
}
function readMulti(rows){
 const choices=[],correct=[];
 for(const row of rows){
   const text=row.querySelector('input[type=text]').value.trim();
   const checked=row.querySelector('input[type=checkbox]').checked;
   if(checked&&!text)throw Error('Fill in the blank choice marked correct or untick it.');
   if(!text)continue;
   if(checked)correct.push(choices.length);
   choices.push(text);
 }
 if(choices.length<2)throw Error('Fill in at least two choices.');
 return {choices,correct};
}
function decimal(text){
 const value=text.trim().replace(',','.');
 if(!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(value))return null;
 const n=Number(value);
 return n<=1e100?n:null;
}
async function commit(){
 const q={...editing,prior:null,prompt:$('prompt').value.trim()};
 q.before=$('before')?.value||'normal';
 q.comeback=q.kind!=='slide'&&$('comeback').checked;
 for(const id of ['greedMax','greedMultiplier','decisionTime','bonus','low','high','correct','points','seconds','solo','pickTime','share','lose','steal','both','offset','samples','tolerance']){
   if($(id)){
     if(!$(id).value||!$(id).checkValidity())throw Error('Check '+id);
     q[id]=Number($(id).value);
   }
 }
 if(q.kind==='manual'&&q.before==='bet')q.points=1;
 for(const id of ['live','preplay','overtime'])q[id]=!!$(id)?.checked;
 if(q.kind==='measure'){
   q.correct=decimal($('measurement').value);
   if(!q.correct)throw Error('Enter a positive target measurement.');
   q.unit=$('unit').value.trim();
 }
 if(q.kind==='slide')q.showBoard=$('showBoard').checked;
 if(q.kind==='multi')Object.assign(q,readMulti($('multiRows').children));
 if(q.kind==='choice')Object.assign(q,readChoices($('choices').value,q.correct));
 if($('file').files.length){
   const image=await new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result);reader.onerror=fail;reader.readAsDataURL($('file').files[0])});
   q.image=(await request('upload',{image})).image;
 }
 deck.questions[index]=q;
 await save();
}
function greedRule(max,multiplier){
 return `Pick 1–${max}. Each scoring pick earns ${multiplier} × its value, up to ${max*multiplier} points.`;
}
function options(q,names){
 if(q.kind==='greed'){
   const max=q.greedMax??5;
   return max<=10?Array.from({length:max},(_,i)=>i+1):null;
 }
 return {predict:[0,1,2,3,4,5],choice:q.choices,multi:q.choices,speaker:names,leader:names.slice(0,5),rank:[1,2,3,4,5],ghost:[1,2,3,4,5,6],pair:['Share','Steal']}[q.kind];
}
function answerLabel(q,names,v){
 if(v==null)return 'No answer';
 const opts=options(q,names);
 return opts&&typeof opts[0]!=='number'?opts[v]:v;
}
let answer=null;
function person(s,seat){
 const real=esc(s.names[seat]),nick=s.nicknames?.[seat];
 return `<span class="person" data-seat="${seat}">${nick?esc(nick)+'<small>'+real+'</small>':real}</span>`;
}
function optionText(s,q,i,t){
 return s&&['speaker','leader'].includes(q.kind)?person(s,i):esc(t);
}
function chooseNickname(seat){
 const claiming=state.me===null;
 modal(`<h2>Playing as ${esc(state.names[seat])}</h2>
 <label>Choose a nickname<input id="nickname" autocomplete="nickname" maxlength="24" value="${esc(state.nicknames[seat])}" placeholder="Your nickname"></label>
 <p class="muted">Everyone will see your real name underneath.</p>
 ${btn((claiming?'claim:':'nickname:')+seat,claiming?'Join quiz':'Save nickname','red')} ${btn('close','Cancel')}`);
 $('nickname').focus();
}
function inputs(q,names,mode,s){
 if(q.kind==='slide')return slideNote(q);
 const opts=options(q,names);
 let control;
 if(q.kind==='bet')control=`<p><b>${s.remaining} left</b> · ${s.betsLeft} more after this</p>
 <p class="muted">Win or lose your stake. Choose 0 to pass.</p>
 <label>Stake · 0 to ${q.high}<input id="entry" inputmode="numeric" min="0" max="${q.high}" step="1" type="number" value="${esc(answer)}"></label>`;
 else if(q.kind==='measure')control=`<label>Your guess ${esc(q.unit)} · ±${q.tolerance}%<input id="entry" inputmode="decimal" value="${esc(answer)}"></label>`;
 else if(q.kind==='multi')control=`<p class="muted">${q.before==='bet'?'Select exactly the correct set to win your bet.':'Select all that apply. Wrong picks count against you.'}</p>
 <div class="multi-picks">${opts.map((t,i)=>`<label><input type="checkbox" name="picks" value="${i}" ${answer?.includes(i)?'checked':''}><span>${esc(t)}</span></label>`).join('')}</div>`;
 else if(opts)control=`<div class="opts">${opts.map((t,i)=>{
   const val=typeof t==='number'?t:i;
   return btn('pick:'+val,optionText(s,q,i,t),answer===val?'chosen':'');
 }).join('')}</div>`;
 else if(q.kind==='greed')control=`<label>1 to ${q.greedMax}<input id="entry" inputmode="numeric" type="number" step="1" min="1" max="${q.greedMax}" value="${esc(answer)}"></label>`;
 else if(q.kind==='manual')control=`<textarea id="entry" aria-label="Your answer" maxlength="500" rows="4" placeholder="Your guess">${esc(answer)}</textarea>`;
 else control=`<label>${q.low} to ${q.high}<input aria-label="Number" id="entry" inputmode="${q.low<0?'text':'numeric'}" type="number" step="1" min="${q.low}" max="${q.high}" value="${esc(answer)}"></label>`;
 return control+btn(mode,mode==='previewOnly'?'Preview only':q.kind==='bet'?'Lock bet':q.kind==='predict'?'Lock prediction':'Lock answer','wide red',answer===null||mode==='previewOnly');
}
function preview(i,prior){
 index=i;answer=null;
 const q=deck.questions[i];
 modal(`<section class="center"><p class="badge">${prior?'Host preplay':'Preview'} · ${kinds[q.kind]}</p><h2>${esc(q.prompt)}</h2>${photo(q)}
 ${inputs(q,deck.names,prior?'savePrior':'previewOnly')}<p></p>${prior?'':btn('single:'+i,'Practice this question','')} ${btn('close','Close')}</section>`);
}
function face(steal){
 return `<svg width="150" viewBox="0 0 160 150" role="img" aria-label="${steal?'Devil':'Angel'}">
 ${steal?'<path fill="#8a1633" d="M25 71Q5 40 18 10Q28 38 60 41H100Q132 38 142 10Q155 40 135 71Z"/>':'<ellipse cx="80" cy="21" rx="45" ry="12" stroke="#efac18" stroke-width="8" fill="none"/>'}
 <circle cx="80" cy="87" r="55" fill="${steal?'#ed5264':'#ffd584'}"/>
 <g stroke="#402338" stroke-width="6" stroke-linecap="round" fill="none"><path d="M56 78v8M104 78v8M61 104Q80 125 101 101"/>
 ${steal?'<path d="M45 59l21 10M115 59L94 69"/>':''}</g>
 <path d="M39 98h9M112 98h9" stroke="#ff9179" stroke-width="9" stroke-linecap="round"/></svg>`;
}
const verdicts={
 won:'✓ You won!',lost:'✕ You lost',correct:'✓ Correct!',wrong:'✕ Incorrect',
 partial:'Partly correct',grading:'Waiting for the host to mark it',
 timeout:'Time’s up · No answer',
 unplayed:'Your partner didn’t answer'
};
function result(s){
 const q=s.q, pending=s.phase==='open';
 const title=verdicts[s.outcome]||(s.value==null?'Time’s up':'✓ Locked in');
 if(q.kind==='multi'&&s.value!=null){
   const rows=s.value.map((i,j)=>{
     const mark=s.pickResults?(s.pickResults[j]?'✓ ':'✕ '):'';
     return `<p class="${mark==='✕ '?'warn':''}">${mark}${esc(q.choices[i])}</p>`;
   }).join('');
   return `<div class="verdict ${s.outcome||''}" role="status"><h1>${title}</h1></div>
   ${rows}${s.missed?`<p class="muted">Correct choices missed · ${s.missed}</p>`:''}`;
 }
 const own=s.value!=null&&['speaker','leader'].includes(q.kind)?person(s,s.value):esc(answerLabel(q,s.names,s.value));
 let detail='';
 if(q.kind==='measure'&&s.right!=null){
   detail=`Target · <b>${s.right} ${esc(q.unit)}</b> · ±${q.tolerance}%`;
 }else if(s.right!=null&&s.outcome!=='correct'){
   detail=`Correct answer · <b>${s.speakerSeat!=null?person(s,s.speakerSeat):esc(s.right)}</b>`;
 }
 if(s.counts){
   detail=`<div class="votes">${(options(q,s.names)??Object.keys(s.counts).map(Number)).map(n=>`<span class="${s.bad===n?'warn':''}"><b>${n}</b><br>×${s.counts[n]||0}</span>`).join('')}</div>${s.bad?'Losing number · '+s.bad:'All picks count'}`;
 }
 if(s.mean!=null)detail=`Average ${s.mean.toFixed(2)} · Target <b>${s.target.toFixed(2)}</b>`;
 if(s.leaders)detail='In first place when the question began<br>'+s.leaders.map(p=>person(s,p)).join(' · ');
 if(s.place!=null)detail=(q.kind==='ghost'?'Host’s':'Your')+' place when the question began · <b>'+s.place+'</b>';
 if(q.kind==='x'&&Object.hasOwn(s,'secret'))detail=s.secret==null?'Challenger forfeited':'X = '+s.secret;
 if(q.kind==='pair'){
   detail=`With ${person(s,s.partner)}`;
   if(s.phase==='between')detail+=`<div class="hint">Up next · ${person(s,s.nextPartner)}<br>Previously chose <b>${esc(answerLabel(q,s.names,s.previous))}</b></div>`;
 }
 return `<div class="verdict ${s.outcome||''}" role="status"><h1>${title}</h1>
 ${s.value!=null?`<p>You chose <b>${own}</b></p>`:''}</div>
 ${q.kind==='pair'&&s.value!=null?face(s.value):''}
 ${detail?`<div class="result-detail">${detail}</div>`:''}
 ${pending?`<p class="muted">${s.count} / ${s.active.length} finished</p>`:''}`;
}
function challengeResult(s){
 if(s.actual!=null&&Object.hasOwn(s,'predicted'))return `<div class="hint"><b>${s.predicted===s.actual?'✓ Correct prediction':s.predicted==null?'No prediction':'Prediction missed'}</b><br>${s.predicted==null?'':'You predicted '+s.predicted+' · '}${s.actual} of 5 correct</div>`;
 if(s.stake!=null)return `<div class="hint">${s.delta==null?'Your stake · '+s.stake:s.delta===0?'No points wagered':(s.delta>0?'+':'')+s.delta+' points'}</div>`;
 return '';
}
function phoneRound(s,playing){
 if(s.locked||s.outcome)return result(s)+challengeResult(s);
 if(!playing)return s.q.kind==='x'?details(s):'<p>Waiting for the next turn…</p>';
 return `${s.stake!=null?'<small>Stake · '+s.stake+'</small>':''}<h1>${esc(s.q.prompt)}</h1>${photo(s.q)}${details(s)}${inputs(s.q,s.names,'lock',s)}`;
}
function scores(s){
 return Object.keys(s.scores).sort((a,b)=>s.scores[b]-s.scores[a]).map(p=>`<div class="row item"><b class="number">${1+Object.values(s.scores).filter(n=>n>s.scores[p]).length}</b><b>${person(s,p)}</b><span class="score end">${s.scores[p]}</span></div>`).join('')+(s.ghostRanks?.length?'<div class="hint">Host comparison rank · '+s.ghostRanks.join(', ')+'</div>':'');
}
function details(s){
 if(s.q.kind==='measure'&&(host||tv))return `<p>Answer in ${esc(s.q.unit)||'numbers'} · ±${s.q.tolerance}%</p>`;
 if(s.q.kind==='x'){
   const picking=s.phase==='open'&&s.step%2===0;
   return `<div class="hint"><b>Duel ${1+Math.floor(s.step/2)} / 5 · ${person(s,s.challenger)}</b><p>${picking?(s.me===s.challenger?'Choose your secret X':'Choosing a secret X…'):'Guess X within ±'+s.q.tolerance+'%'}</p>
   ${s.draws.length?`<small>Draws from 1 to X</small><h2>${s.draws.join(' · ')}</h2>`:''}
   ${Object.hasOwn(s,'secret')?`<b>${s.secret===null?'Forfeit':'X = '+s.secret+' · '+(s.groupWon?'Team wins':'Challenger wins')}</b>`:''}</div>`;
 }
 if(s.q.kind==='pair'){
   if(host&&s.locked)return '';
   return `<p>Round ${s.step+1} of 2 ${s.partner!=null?' · With '+person(s,s.partner):''}</p>${s.nextPartner!=null?`<div class="hint">${person(s,s.nextPartner)} previously chose <b>${esc(answerLabel(s.q,s.names,s.previous))}</b></div>`:''}`;
 }
 return '';
}
function scoring(q){
 if(q.kind==='bet'||q.before==='bet')return 'Correct · win your stake. Incorrect or blank · lose it.';
 if(q.kind==='predict')return q.points+' bonus points for predicting the exact count';
 if(q.kind==='multi')return '+1 per correct pick · −1 per wrong pick';
 if(q.kind==='greed')return greedRule(q.greedMax??5,q.greedMultiplier??1);
 if(q.kind==='pair')return 'Both share · '+q.share+' each. One steals · '+q.steal+' for stealing, '+q.lose+' for sharing. Both steal · '+q.both+' each.';
 if(q.kind==='x')return 'Solo prize · '+q.solo+' pts. Team pool · '+q.points+' pts shared equally.';
 if(q.kind==='average')return 'Target · average '+(q.offset<0?'−':'+')+' '+Math.abs(q.offset)+' · '+q.points+' pts to split';
 if(q.kind==='closest')return 'Closest wins · '+q.points+' pts to split';
 return (q.kind==='manual'?'Up to ':'')+q.points+' pts';
}
function slideNote(q){
 return q.showBoard?'Shows the leaderboard and scores':'Announcement only';
}
function slide(q){
 return `<h1 style="white-space:pre-line">${esc(q.prompt)}</h1>${photo(q)}`;
}
function heading(s){
 if(s.q.kind==='slide')return slide(s.q)+'<p class="muted">'+slideNote(s.q)+'</p>';
 return `<p class="badge">${s.practice?'Practice · ':''}${s.q.comeback?'Comeback · ':''}Question ${s.i+1} / ${s.total} · ${decisions[s.q.kind]||kinds[s.q.kind]}</p><h1>${esc(s.q.prompt)}</h1>${photo(s.q)}${details(s)}<p class="muted">${scoring(s.q)}</p>${s.actual!=null?`<h2>${s.actual} of 5 correct</h2>`:''}`;
}
function hostPreview(s){
 if(!s.upcoming)return '';
 const {q,i,step}=s.upcoming,opts=options(q,s.names);
 if(q.kind==='slide')return `<section class="hint preview"><small class="badge">Private preview · Round announcement</small>
   ${slide(q)}<p>${slideNote(q)}</p>
   ${s.phase==='open'?'':btn('start',q.showBoard?'Show announcement & leaderboard':'Show announcement','red')}</section>`;
 const first=q.before&&step===0;
 const label=first?(q.before==='bet'?'Start betting':'Start predictions'):'Show question & start timer';
 let info=q.seconds+'s to answer';
 if(first)info=q.decisionTime+'s to '+(q.before==='bet'?'bet':'predict')+' · '+info;
 if(q.comeback)info='Comeback ×2 · '+info;
 if(q.before==='predict')info+=' · Exact prediction +'+q.bonus;
 if(q.kind==='measure')info+=' · ±'+q.tolerance+'% '+esc(q.unit);
 if(q.low!=null)info+=' · '+q.low+' to '+q.high;
 if(q.kind==='pair')info+=' · Round '+(step+1)+' of 2';
 if(q.kind==='x')info+=` · ${person(s,step/2)} picks X in ${q.pickTime}s · ${q.samples} draws · ±${q.tolerance}%`;
 return `<section class="hint preview"><small class="badge">Private preview · Question ${i+1} · ${kinds[q.kind]}</small>
 ${first?'<p>Read the question aloud. Players lock their '+(q.before==='bet'?'bets':'predictions')+' before you show the question.</p>':''}
 <h2>${esc(q.prompt)}</h2>${photo(q)}
 ${opts?`<div class="opts">${opts.map((o,j)=>`<b>${optionText(s,q,j,o)}</b>`).join('')}</div>`:''}
 <p>${scoring(q)}</p><p class="muted">${info} · ${q.overtime?'Overtime allowed':'No overtime'}</p>
 ${s.phase==='open'?'':btn('start',label,'red')}</section>`;
}
function hostSeat(s){
 if(s.q?.kind!=='pair'||s.phase==='final')return '';
 if(s.locked)return `<div class="center">${result(s)}</div>`;
 answer=s.value??null;
 return `<section class="hint"><small class="badge">Your turn · ${person(s,'5')}</small>
 ${inputs(s.q,s.names,'lock',s)}${s.practice?'<small>Lock your choice before filling the other seats.</small>':''}</section>`;
}
function reserveDisplay(s,p,now){
 const running=s.phase==='open'&&s.q.overtime&&s.active.includes(p)&&!s.done.includes(p)&&now>s.deadline;
 const left=Math.max(0,s.reserves[p]-(running?now-s.deadline:0));
 return {running,seconds:Math.ceil(left/1000)};
}
function overtimePanel(s){
 return `<section class="card"><small class="badge">Host only</small><h2>Overtime left</h2>
 ${s.names.map((_,i)=>`<div class="row reserve-row">${person(s,i)}<b class="end" id="reserve-${i}">${reserveDisplay(s,String(i),s.now).seconds}s</b></div>`).join('')}</section>`;
}
function controller(s){
 $('nav').innerHTML=`<a class="btn alt" href="/#host=${key}">Editor</a><a class="btn alt" target="_blank" href="?room=${room}&tv">TV view ↗</a>`;
 const open=s.phase==='open',last=s.phase==='review'&&s.i+1===s.total;
 app.innerHTML=`<div class="grid"><div><section class="card">
 ${s.q?heading(s):'<small>Waiting room</small><h1>Gather everyone</h1><p>Open the TV view or have your family scan below. Keep this dashboard private.</p>'+qr(s.url)}
 ${s.q?.comeback?`<div class="hint"><b>Comeback ×2</b> · ${s.comebackSeats.map(p=>person(s,p)).join(' · ')}</div>`:''}
 ${hostSeat(s)}
 <div class="row item">${open?`<span class="time" id="time"></span><b>${s.count} / ${s.active.length} finished</b>${s.practice?btn('simulate','Fill remaining seats','red',s.q.kind==='pair'&&!s.locked):''}`:
 s.phase==='final'?'<h2>Results revealed</h2>':last?btn('reveal','Reveal final standings','red',!!s.pending):''}
 ${btn('invite','Join links')}${s.mark?btn('grade','Mark answers ('+s.pending+')'):''}</div>${hostPreview(s)}</section>
 <section class="card"><h2>Seats</h2>${s.names.map((n,p)=>`<div class="row item"><b>${person(s,p)}</b><span class="muted">${p===5?'Host seat':s.joined.includes(String(p))?'Joined':'Unclaimed'}</span><div class="end">${s.done.includes(String(p))?'✓ Locked ':''}${p<5&&s.joined.includes(String(p))?btn('release:'+p,'Release','ghost'):''}</div></div>`).join('')}</section></div>
 <aside>${overtimePanel(s)}<div class="card"><small class="badge">${s.practice?'Practice':'Private'} · Host only</small><h2>Standings</h2>${scores(s)}
 ${s.snapshot?`<p>Host comparison rank · ${s.snapshot.ghost}</p>`:''}</div>
 ${s.practice?'<div class="card"><h3>Practice controls</h3><p>Claim any seat in a player tab. Fill the rest with simulated answers.</p><a target="_blank" href="?room='+room+'">Open player tab ↗</a></div>':''}</aside></div>`;
}
function grade(){
 const m=state.mark, bet=m.q.before==='bet';
 const instructions=bet?'Right wins the player’s bet. Wrong loses it.':`Give each guess 0–${m.q.points} points.`;
 function controls(i){
   if(!bet&&m.q.points>8)return field('grade'+i,'Points','',0,m.q.points);
   const labels=bet?['Wrong','Right']:Array.from({length:m.q.points+1},(_,n)=>n);
   return `<div class="actions" id="grade${i}">${labels.map((label,n)=>btn('award:'+i+':'+n,label)).join('')}</div>`;
 }
 modal(`<h2>${esc(m.q.prompt)}</h2>${photo(m.q)}<p>${instructions}</p>
 ${m.texts.map((t,i)=>`<div class="item"><p>${esc(t)}</p>${controls(i)}</div>`).join('')}
 <p></p>${btn('mark','Save scores','')} ${btn('close','Cancel')}`);
}
function roster(s){
 const seats=s.names.map((_,i)=>i).filter(i=>s.nicknames[i]);
 return seats.length?`<div class="opts">${seats.map(i=>`<b class="hint">${person(s,i)}</b>`).join('')}</div>`:'';
}
function renderScreen(s){
 if(host)return controller(s);
 if(s.phase==='final'){
   app.innerHTML=`<div class="player card"><h1>Final standings</h1>${scores(s)}
   ${s.delayed?.length?'<h2>Your results</h2>'+s.delayed.map(d=>`<p>Question ${d.number} · ${verdicts[d.outcome]}</p>${challengeResult(d)}`).join(''):''}</div>`;return;
 }
 if(s.q?.kind==='slide'&&(tv||s.me!==null)){
   app.innerHTML=`<section class="${tv?'tv':'player center'} card">${slide(s.q)}
   ${s.scores?'<h2>Leaderboard</h2>'+scores(s):''}</section>`;
   return;
 }
 if(tv){
   const opts=s.q&&options(s.q,s.names);
   app.innerHTML=`<section class="tv card">${s.q?heading(s)+(opts?`<div class="opts">${opts.map((o,i)=>`<p class="hint">${optionText(s,s.q,i,o)}</p>`).join('')}</div>`:'')+`<p>${s.count} / ${s.active.length} finished</p>`:'<h1>Join the Christmas quiz</h1>'+qr(location.origin+'/?room='+room)+roster(s)}</section>`;return;
 }
 if(s.me===null){
   app.innerHTML=`<div class="player"><section class="card hero">${forest}<small>Christmas night</small><h1>Take a seat</h1></section>
   <div class="card"><p>Choose your name to join.</p><div class="opts">${s.names.slice(0,5).map((n,i)=>btn('join:'+i,person(s,i),'',s.joined.includes(String(i)))).join('')}</div></div></div>`;return;
 }
 if(!s.nicknames[s.me]){
   app.innerHTML=`<div class="player card center"><h2>Welcome, ${esc(s.names[s.me])}</h2>${btn('join:'+s.me,'Choose a nickname','red')}</div>`;
   return;
 }
 const playing=s.phase==='open'&&s.active.includes(s.me)&&!s.locked;
 const signature=[s.me,s.turn,s.phase,s.locked,s.me==='5'?s.value:null].join('/');
 if(playing&&$('entryArea')?.dataset.signature===signature){
   app.querySelectorAll('[data-seat]').forEach(el=>{el.outerHTML=person(s,el.dataset.seat)});
   return;
 }
 answer=s.value??null;
 app.innerHTML=`<div class="player center"><div class="card">
 ${s.q?`<div class="round-top"><small>${s.q.comeback?'Comeback · ':''}${s.i+1} / ${s.total}</small>
 ${playing?'<div class="time" id="time"></div><small id="bank"></small>':''}</div>
 <div id="entryArea" data-signature="${signature}">${phoneRound(s,playing)}</div>`:'<h1>You’re in!</h1><p>Waiting for the host to start…</p>'+btn('join:'+s.me,'Edit nickname')+roster(s)}</div></div>`;
}
function tick(){
 if(!state?.q)return;
 if(host&&state.reserves){
   const now=Date.now()+clockOffset;
   for(const p of Object.keys(state.reserves)){
     const el=$('reserve-'+p),display=reserveDisplay(state,p,now);
     el.textContent=display.seconds+'s';
     el.classList.toggle('warn',display.running);
   }
 }
 const left=state.deadline-Date.now()-clockOffset,late=left<0;
 if($('time')){
   const n=Math.ceil(Math.abs(left)/1000);
   $('time').textContent=(late?'−':'')+String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
   $('time').classList.toggle('warn',late);
 }
 if($('bank'))$('bank').textContent='Reserve · '+Math.ceil(Math.max(0,state.bank-(state.q.overtime&&$('time')&&late?-left:0))/1000)+'s';
}
let queue=Promise.resolve(),pending=0;
function update(op,extra={}){
 pending++;
 const next=queue.then(async()=>{
   const data=await request(op,extra);
   if(data.token){token=data.token;localStorage.setItem(seatKey,token)}
   clockOffset=data.now-Date.now();
   const changed=JSON.stringify({...data,now:0})!==JSON.stringify({...state,now:0});
   state=data;
   if(changed)renderScreen(state);
   tick();
 });
 queue=next.catch(()=>{}).finally(()=>pending--);
 return next;
}
function change(){
 const lock=document.querySelector('[data-action="lock"],[data-action="savePrior"]');
 if(!lock)return;
 lock.disabled=answer===null;
 if(room)update('draft',{turn:state.turn,value:answer}).catch(e=>toast(e.message));
}
document.addEventListener('input',e=>{
 if(e.target.name==='picks'){
   const selected=[...e.target.closest('.multi-picks').querySelectorAll('input:checked')].map(el=>Number(el.value));
   answer=selected.length?selected:null;
   return change();
 }
 if(e.target.id!=='entry')return;
 const el=e.target;
 answer=el.inputMode==='decimal'?decimal(el.value):el.value.trim()&&el.checkValidity()?(el.type==='number'?Number(el.value):el.value):null;
 change();
});
async function action(a,i,n){
 const qs=deck?.questions;
 switch(a){
 case 'close':dialog.close();return;
 case 'setup':return setup();
 case 'settings':
   deck.names=deck.names.map((_,j)=>$('n'+j).value.trim());deck.reserve=Number($('reserve').value);deck.betBudget=Number($('betBudget').value);
   deck.betMax=Number($('betMax').value);return save();
 case 'addOption':
   $('multiRows').insertAdjacentHTML('beforeend',choiceRow());
   $('multiRows').lastElementChild.querySelector('input[type=text]').focus();return;
 case 'add':return edit(qs.length);
 case 'edit':return edit(i);
 case 'removePhoto':editing.image='';$('attachment').innerHTML='';$('file').value='';return;
 case 'commit':return commit();
 case 'copy':qs.splice(index+1,0,{...qs[index],prior:null});return save();
 case 'delete':if(confirm('Delete this question?')){qs.splice(index,1);return save()}return;
 case 'up':case 'down':qs.splice(i+(a==='up'?-1:1),0,qs.splice(i,1)[0]);return save();
 case 'preview':case 'prior':return preview(i,a==='prior');
 case 'savePrior':qs[index].prior=answer;return save();
 case 'create':case 'practice':case 'single':{
   const b=await request('create',{practice:a!=='create',only:a==='single'?i:undefined,revision:book.revision});
   location.href='?room='+b.games[0].room+'#host='+key;return;
 }
 case 'pick':
   if(host&&room)return update('draft',{turn:state.turn,value:i});
   answer=i;
   document.querySelectorAll('.opts button').forEach(b=>b.classList.toggle('chosen',b.dataset.action==='pick:'+i));
   return change();
 case 'join':return chooseNickname(i);
 case 'claim':case 'nickname':
   await update(a==='claim'?'join':'nickname',{seat:String(i),nickname:$('nickname').value});
   dialog.close();return;
 case 'lock':return update(a,{turn:state.turn,value:answer});
 case 'invite':
   return modal(`<h2>Player link</h2>${qr(state.url)}<details><summary>Private host seat for Steal or Share</summary>${qr(state.url+'#seat='+state.hostToken)}</details><p></p>${btn('close','Close')}`);
 case 'release':
   if(confirm('Let this player reclaim the seat? Their saved answers remain.'))return update(a,{seat:String(i),turn:state.turn});
   return;
 case 'grade':return grade();
 case 'award':
   $('grade'+i).value=n;
   [...$('grade'+i).children].forEach((el,j)=>el.classList.toggle('chosen',j===n));return;
 case 'mark':{
   const m=state.mark;
   const grades=m.texts.map((_,j)=>{
     const v=$('grade'+j).value;
     if(v==null||v==='')throw Error('Mark each guess first');
     return Number(v);
   });
   await update(a,{turn:state.turn,i:m.i,grades});dialog.close();return;
 }
 case 'reveal':if(!confirm('Show standings to everyone?'))return;
 case 'simulate':case 'start':return update(a,{turn:state.turn});
 }
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button[data-action]');
 if(!b)return;
 const [a,i,n]=b.dataset.action.split(':');
 if(a==='removeOption'){
   if($('multiRows').children.length<=2)return toast('Keep at least two choices');
   b.closest('.choice-row').remove();return;
 }
 b.disabled=true;
 try{await action(a,Number(i),Number(n))}
 catch(err){
   if(book)deck=JSON.parse(JSON.stringify(book.deck));
   toast(err.message);
 }finally{b.disabled=false}
});
async function init(){
 if(!room){
   if(!host){app.textContent='Scan the room QR code to join. Hosts can use the private link printed in the terminal.';return}
   book=await request();home();return;
 }
 const seat=new URLSearchParams(location.hash.slice(1)).get('seat');
 if(seat&&!host&&!tv){
   token=seat;localStorage.setItem(seatKey,seat);history.replaceState(null,'',location.pathname+location.search);
 }
 const poll=async()=>{
   if(!pending){
     try{await update('poll')}
     catch(e){toast('Reconnecting · '+e.message)}
   }
   setTimeout(poll,650);
 };
 setInterval(tick,150);poll();
}
init().catch(e=>toast(e.message));
