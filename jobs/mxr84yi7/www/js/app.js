(function(){
  var $=function(s){return document.querySelector(s)};
  $('#c-js').textContent='✅ ملف JavaScript اشتغل';
  var cs=getComputedStyle(document.body).display==='flex';
  $('#c-css').textContent=cs?'✅ ملف CSS اتطبّق':'❌ ملف CSS ما اتطبّقش';
  var im=new Image();
  im.onload=function(){$('#c-img').textContent='✅ الصورة اتحمّلت'};
  im.onerror=function(){$('#c-img').textContent='❌ الصورة ما اتحمّلتش'};
  im.src='img/logo.png';
  fetch('data/info.json').then(function(r){return r.json()}).then(function(j){
    $('#c-json').textContent='✅ ملف JSON اتقرا: '+j.message;
  }).catch(function(e){
    $('#c-json').textContent='❌ ملف JSON ما اتقراش ('+e.message+')';
  });
  var n=0;try{n=parseInt(localStorage.getItem('n')||'0',10)||0}catch(e){}
  $('#n').textContent=n;
  $('#btn').onclick=function(){n++;$('#n').textContent=n;try{localStorage.setItem('n',n)}catch(e){}};
  $('#note').textContent='العدّاد بيتحفظ لما تقفل التطبيق وتفتحه تاني.';
})();
