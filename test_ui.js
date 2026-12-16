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
    }
    for(const frame of fixture.frames){
        context.frame=frame[i];
        run('state=frame;renderScreen(frame)');
        assert.equal(elements.app.innerHTML.includes('Private preview'),!i && !!frame[0].upcoming);
        assert.equal(elements.app.innerHTML.includes('Show question & start timer'),!i && !!frame[0].upcoming && frame[0].upcoming.q.kind!=='slide' && frame[0].phase!=='open');
        if(i && frame[i].q?.kind==='slide'){
            assert.match(elements.app.innerHTML,/Time for trivia/);
            assert.match(elements.app.innerHTML,/Leaderboard/);
            assert.doesNotMatch(elements.app.innerHTML,/Lock answer|id="time"|finished/);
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
