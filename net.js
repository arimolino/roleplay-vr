/* Collegamento tra visori e console del master.
   openRoom() restituisce un oggetto con la stessa forma della "room" di claude.ai:
     presence(patch)  imposta il proprio stato (unito al precedente), visto da tutti
     onPeers(fn)      fn({peers:[{peer,presence,kind,sameTab}]}) a ogni cambio
     on(topic,fn)     ascolta i messaggi; fn({data,peer})
     emit(topic,data) invia un messaggio a tutti gli altri
   Ordine: room di claude.ai (se la pagina gira lì), altrimenti un canale locale
   tra le schede dello stesso browser (per provare console e visore sullo stesso PC).
   Qui si aggancerà il servizio di sincronizzazione vero (un solo punto da cambiare). */
(function(){
  function localRoom(){
    if(typeof BroadcastChannel!=='function')return null;
    const ch=new BroadcastChannel('roleplay-vr'),id=Math.random().toString(36).slice(2,10);
    let mine={};const peers=new Map(),peerFns=[],topicFns={};
    const list=()=>({peers:[{peer:id,presence:mine,kind:'viewer',sameTab:true},...[...peers.entries()].map(([k,v])=>({peer:k,presence:v.p,kind:'viewer',sameTab:false}))]});
    const fire=()=>{const l=list();peerFns.forEach(f=>{try{f(l)}catch(e){console.error(e)}})};
    const post=m=>{try{ch.postMessage(Object.assign({from:id},m))}catch(e){}};
    ch.onmessage=e=>{const m=e.data;if(!m||m.from===id)return;
      if(m.t==='pres'){peers.set(m.from,{p:m.p||{},at:Date.now()});fire()}
      else if(m.t==='bye'){peers.delete(m.from);fire()}
      else if(m.t==='hello'){post({t:'pres',p:mine})}
      else if(m.t==='emit'){(topicFns[m.topic]||[]).forEach(f=>{try{f({data:m.data,peer:m.from})}catch(err){console.error(err)}})}};
    setInterval(()=>{post({t:'pres',p:mine});const now=Date.now();let ch2=false;peers.forEach((v,k)=>{if(now-v.at>6000){peers.delete(k);ch2=true}});if(ch2)fire()},2000);
    addEventListener('pagehide',()=>post({t:'bye'}));
    post({t:'hello'});
    return Object.freeze({
      local:true,
      presence(patch){mine=Object.assign({},mine,patch);post({t:'pres',p:mine});return Promise.resolve()},
      onPeers(fn){peerFns.push(fn);setTimeout(()=>fn(list()),0);return()=>{}},
      on(topic,fn){(topicFns[topic]=topicFns[topic]||[]).push(fn);return()=>{}},
      emit(topic,data){post({t:'emit',topic,data});return Promise.resolve()}
    });
  }
  window.openRoom=function(){
    if(window.claude&&typeof window.claude.use==='function')
      return window.claude.use('room').then(r=>r||localRoom()).catch(()=>localRoom());
    return Promise.resolve(localRoom());
  };
})();
