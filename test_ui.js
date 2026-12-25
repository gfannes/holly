// Exercise the actual view templates with a complete simulated session, without a network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const fixture=JSON.parse(fs.readFileSync(0,'utf8'));
for(const [i,mode] of ['host','phone','tv'].entries()){
    const elements = {};
    const document = {getElementById(id){
        return elements[id]??={innerHTML:'',showModal(){},dataset:{}};
    },addEventListener(){},body:{append(){}}};
    const context=vm.createContext({document,URLSearchParams,localStorage:{getItem(){}},
        location:{search:'?room=test'+(mode==='tv'?'&tv':''),hash:i?'':'#host=private',origin:'http://local'}, fixture});
    context.window=context;
    const run=script=>vm.runInContext(script,context);
    run(fs.readFileSync('static/qr.js','utf8'));
    run(fs.readFileSync('static/app.js','utf8').split('init().catch')[0]);
    if(!i){
        run('book=fixture.book;home();setup();deck.questions.forEach((q,i)=>{edit(i);preview(i,false)})');
        assert.match(elements.app.innerHTML,/Guess the X/);
        run("state={mark:{q:{before:'bet',points:12},texts:['guess']}};grade()");
        assert.match(elements.dialog.innerHTML,/award:0:0"[^>]*>Wrong<.*award:0:1"[^>]*>Right</);
        assert.doesNotMatch(elements.dialog.innerHTML,/type="number"/);
        const reserve=run('reserveDisplay');
        const timer={phase:'open',q:{overtime:true},active:['0','1'],done:['1'],deadline:10000,reserves:{0:30000,1:25000,5:30000}};
        assert.equal(reserve(timer,'0',14000).seconds,26);
        assert.equal(reserve(timer,'1',14000).seconds,25);
        assert.equal(reserve(timer,'5',14000).seconds,30);
        timer.q.overtime=false;
        assert.equal(reserve(timer,'0',14000).seconds,30);
        const greed={kind:'greed',greedMax:8,greedMultiplier:2};
        assert.match(run('scoring')(greed),/16 points/);
        assert.match(run('inputs')(greed,[],'lock'),/pick:8/);
        assert.match(run('inputs')({...greed,greedMax:25},[],'lock'),/max="25"/);
        const decimal=run('decimal');
        assert.equal(decimal('1,71'),1.71);
        assert.equal(decimal('1.89'),1.89);
        assert.equal(decimal(''),null);
        assert.equal(decimal('1,2.3'),null);
        const readChoices=run('readChoices'),readMulti=run('readMulti');
        const result=readChoices(' A\r\nB\n \nC\nD\nE\n',5);
        assert.equal(result.choices.length,5);
        assert.equal(result.choices[result.correct],'E');
        assert.throws(()=>readChoices('A\n \n',1),/separate line/);
        assert.throws(()=>readChoices('A\nB\n',3),/1 to 2/);
        const row=(value,checked)=>({querySelector:()=>({value,checked})});
        const multi=readMulti([row('A'),row(' '),row('B',true)]);
        assert.equal(multi.choices[multi.correct[0]],'B');
        assert.throws(()=>readMulti([row('',true)]),/untick/);
    }
    for(const frame of fixture.frames){
        context.frame=frame[i];
        run('state=frame;renderScreen(frame)');
        assert.equal(elements.app.innerHTML.includes('Overtime left'),i===0);
        if(!i && frame[i].q?.kind==='pair' && frame[i].phase==='open'){
            assert.match(elements.app.innerHTML,/data-action="pick:0"[^>]*>Share/);
            assert.match(elements.app.innerHTML,/data-action="pick:1"[^>]*>Steal/);
            assert.match(elements.app.innerHTML,/Lock answer/);
        }
        assert.equal(elements.app.innerHTML.includes('Private preview'),!i && !!frame[0].upcoming);
        assert.equal(elements.app.innerHTML.includes('Show question & start timer'),!i && !!frame[0].upcoming && frame[0].upcoming.q.kind!=='slide' && !(frame[0].upcoming.q.before&&frame[0].upcoming.step===0) && frame[0].phase!=='open');
        if(i && ['bet','predict'].includes(frame[i].q?.kind)){
            assert.doesNotMatch(elements.app.innerHTML,/Private betting target|Private prediction target/);
            if(i===1 && frame[i].phase==='open')assert.match(elements.app.innerHTML,/Lock bet|Lock prediction/);
        }
        if(frame[i].q?.comeback && frame[i].phase!=='final'){
            assert.match(elements.app.innerHTML,/Comeback/);
            if(i)assert.equal(frame[i].comebackSeats,undefined);
            else assert.ok(frame[i].comebackSeats.length);
        }
        if(i && frame[i].q?.kind==='slide'){
            assert.match(elements.app.innerHTML,/Time for trivia/);
            assert.match(elements.app.innerHTML,/Leaderboard/);
            assert.doesNotMatch(elements.app.innerHTML,/Lock answer|id="time"|finished/);
        }
        if(i===1 && frame[i].q?.kind==='measure' && frame[i].phase==='open'){
            assert.match(elements.app.innerHTML,/inputmode="decimal"/);
            assert.match(elements.app.innerHTML,/m · ±5%/);
            assert.doesNotMatch(elements.app.innerHTML,/Draws from|1\.8/);
        }
        if(i===1 && frame[i].q?.kind==='multi' && frame[i].phase==='open'){
            assert.equal((elements.app.innerHTML.match(/name="picks"/g)||[]).length,4);
            assert.match(elements.app.innerHTML,/Lock answer/);
        }
        if(i===1 && frame[i].q?.kind==='pair' && frame[i].step===0)
            assert.match(elements.app.innerHTML,/Star<small>Tibe<\/small>/);
        if(i===1 && frame[i].phase!=='final'){
            assert.doesNotMatch(elements.app.innerHTML,/ pts|Solo prize|Team pool|Both share ·/);
            if(frame[i].outcome)assert.ok(elements.app.innerHTML.includes(run('verdicts[frame.outcome]')));
        }
        assert.doesNotMatch(elements.app.innerHTML,/undefined|NaN/);
        if(i && frame[i].phase!=='final')assert.doesNotMatch(elements.app.innerHTML,/Private · Host only|Final standings/);
    }
    assert.match(elements.app.innerHTML,/standings/i);
    console.log(mode, fixture.frames.length, 'frames OK');
}
