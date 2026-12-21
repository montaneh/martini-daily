// Keep original text intact in both languages. Only the controls are localized.
window.mountMontaneRead = function (anchor, entries, en) {
  if (!Array.isArray(entries) || !entries.length) return;
  const picks = entries.map(({title,author,quote,mark}) => [title,author,quote,mark]);
  const host = document.createElement('div');
  host.className = 'montane-read';
  const root = host.attachShadow({mode:'open'});
  const $ = selector => root.querySelector(selector);
  root.innerHTML = `<style>
:host{display:block;grid-column:1/-1;container-type:inline-size;min-width:0;--sheet:var(--theme-surface,white);--tone:var(--muted,#565c54);--marker:var(--read-marker,#a6ee76);--tint:var(--read-tint,#f4faee);--serif:"Montane Newsprint Fangsong","Songti SC",Georgia,serif;color:var(--ink);overflow-wrap:anywhere}
*{box-sizing:border-box}
.tools,.track,.turn,.credit,.by{display:flex;align-items:center}
.tools{justify-content:space-between}
[hidden]{display:none!important}
h1,h2,h3,p,figure,blockquote{margin:0}
button,select{cursor:pointer;font:inherit;color:inherit;border:none;padding:0;background:transparent}
button:focus-visible,select:focus-visible{outline:3px solid #418e28;outline-offset:4px}
.feature{border:1px solid var(--line);border-radius:var(--read-radius,16px);overflow:hidden;background:var(--sheet)}

.feature{background:linear-gradient(110deg,var(--sheet) 25%,var(--tint));padding:0 clamp(22px,3.6vw,46px);margin-bottom:22px;position:relative}
.feature h2{display:flex;gap:.23em;align-items:center;letter-spacing:-.035em;font:700 clamp(22px,2.25vw,29px) Georgia,"Times New Roman",serif;padding-top:30px}
.feature h2 em{font-weight:500}
.ribbon{margin-right:.25em;color:var(--ink);width:.73em;fill:var(--marker)}
.stage{touch-action:pan-y pinch-zoom;display:grid;grid-template-columns:minmax(0,1fr) 32%;gap:22px;align-items:center;min-height:278px;padding:10px 0 18px}
.art{width:100%;max-width:326px;justify-self:end;transform:translateY(-8px)}
.excerpt{padding:10px 0 12px}
blockquote{font:600 clamp(27px,3vw,39px)/1.61 var(--serif);letter-spacing:.01em;text-wrap:pretty;overflow-wrap:anywhere}
blockquote:lang(en){font:500 clamp(27px,2.7vw,38px)/1.39 Georgia,serif;letter-spacing:-.015em}
blockquote:not(.long){text-wrap:balance}
blockquote:not(.long):lang(zh) mark{display:table;max-width:100%}
blockquote.long{font-size:clamp(22px,2.2vw,30px);line-height:1.62}
blockquote:lang(en).long{font-size:clamp(20px,1.95vw,26px);line-height:1.44}
mark{color:inherit;background:linear-gradient(178deg,transparent 54%,var(--marker) 54%,var(--marker) 91%,transparent 91%);box-decoration-break:clone;-webkit-box-decoration-break:clone}
.credit{margin-top:23px;gap:10px 12px;flex-wrap:wrap;line-height:1.45;font-size:16px}
.credit cite{font-weight:700;font-style:normal}
.credit .author{color:var(--tone);font-size:15px}
.by{height:1px;width:25px;background:currentColor}
.tools{min-height:74px;border-top:1px solid var(--line);gap:14px}
#all{display:inline-flex;align-items:center;gap:9px;font-size:14px;font-weight:600;min-height:44px}
#all:hover{text-decoration:underline;text-underline-offset:3px}
.turn{gap:9px;font:600 14px -apple-system,BlinkMacSystemFont,sans-serif;font-variant-numeric:tabular-nums}
.turn span{color:var(--tone);font-weight:400;margin-right:9px}
.turn b{color:var(--ink)}
.turn button{border:1px solid var(--line);width:40px;height:40px;display:grid;place-items:center;border-radius:50%;background:var(--sheet)}
.turn button:hover{background:var(--marker);border-color:var(--ink)}
.track{gap:5px}
.track button{position:relative;height:35px;width:18px}
.track button::before{content:"";display:block;width:100%;height:3px;background:var(--line);border-radius:4px}
.track button[aria-current=true]::before{background:var(--ink)}
.track button:hover::before{background:#57a731}
.turn svg,#all svg{width:18px;height:18px}
#list{list-style:none;padding:0;margin:0 0 18px}
#list li{border-top:1px solid var(--line)}
#list button{text-align:left;display:grid;grid-template-columns:auto 1fr;gap:18px;width:100%;padding:20px 0}
#list button:hover cite{text-decoration:underline;text-decoration-thickness:2px;text-decoration-color:#73b948}
#list b{color:var(--tone);font:600 13px/1.9 -apple-system,sans-serif}
#list cite{font-style:normal;font-weight:700;font-size:15px}
#list p{font:19px/1.67 var(--serif);margin-top:8px}
#list [aria-current=true] b{background:var(--marker);height:24px;padding:0 3px;color:var(--ink)}
@container(max-width:790px){
.track{display:none}.stage{min-height:250px;grid-template-columns:minmax(0,1fr) 28%}.credit{font-size:15px}
}
@container(max-width:620px){
.feature{padding:0 18px;margin-bottom:16px}.feature h2{font-size:clamp(18px,6cqw,24px);padding-top:21px}
.stage{display:flex;flex-direction:column;gap:0;align-items:stretch;min-height:0;padding:18px 0 0}
.art{width:122px;align-self:flex-end;transform:none;margin:-79px 0 0;pointer-events:none}
.excerpt{padding:4px 0 15px}
blockquote{font-size:clamp(21px,6.5vw,29px);line-height:1.6}
blockquote:lang(en){font-size:25px}blockquote.long,blockquote:lang(en).long{font-size:20px}
.credit{display:block;font-size:14px;max-width:calc(100% - 112px);min-height:58px;margin:22px 0 2px}
.credit cite{display:block}.credit .author{display:block;font-size:13px;margin-top:5px}.by{display:none}
.tools{min-height:62px;gap:5px}.turn{gap:7px;font-size:13px}.turn button{width:38px;height:38px}.turn span{margin-right:3px}#all{font-size:13px;gap:6px}
#list button{gap:10px}#list p{font-size:17px}
}
@container(max-width:320px){
.feature{padding-inline:12px}.feature h2{font-size:5.9cqw}
.turn{gap:4px}.turn button{width:34px;height:34px}#all{font-size:12px}
}
@media(prefers-reduced-motion:no-preference){.fade{animation:fade .24s ease-out}@keyframes fade{from{opacity:.35;transform:translateY(4px)}}}
</style>
<section class="feature" hidden aria-labelledby="title">
<h2 id="title" lang="en"><svg viewBox="0 0 20 26" class="ribbon" aria-hidden="true"><path d="M2 2H18V24L10 18L2 24Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>MontaneRead <em>HIGHLIGHTS</em></h2>
<div class="stage" tabindex="0">
<figure class="excerpt" aria-live="polite" aria-atomic="true">
<blockquote></blockquote><figcaption class="credit"><span class="by"></span><cite></cite><span class="author"></span></figcaption>
</figure>
<svg viewBox="0 0 370 274" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" class="art">
<defs>
 <pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(36)"><path d="M0 0V4" stroke="currentColor" stroke-width="1.55"/></pattern>
 <pattern id="speck" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".68" fill="currentColor"/></pattern>
 <g id="shine" fill="currentColor"><path d="M0-13Q1-1 10 0Q1 1 0 13Q-1 1-10 0Q-1-1 0-13"/></g>
</defs>
<ellipse fill="url(#speck)" transform="rotate(-4 191 228)" cx="191" cy="228" rx="154" ry="13"/>
<g stroke="currentColor" stroke-linejoin="round" stroke-width="2.2" stroke-linecap="round">
 <path d="M55 116Q136 116 194 162Q245 125 318 118L349 215Q252 209 200 242Q191 254 181 244Q105 213 18 202Z" fill="currentColor"/>
 <path d="M55 113Q129 109 195 154Q239 125 316 114L346 209Q248 205 200 236Q190 249 179 238Q111 208 22 198Z" fill="var(--marker)"/>
 <path d="M62 106Q144 107 192 154Q239 111 306 106L336 201Q256 198 189 234Q114 204 34 191Z" fill="var(--sheet)"/>
 <path d="M62 106Q144 107 192 154Q239 111 306 106L336 201Q256 198 189 234Q114 204 34 191Z" fill="url(#hatch)"/>
 <path d="M190 229Q136 191 38 182L65 99Q154 108 192 153Q240 109 302 98L330 193Q249 194 190 229Z" fill="var(--sheet)"/>
 <path d="M46 172Q138 172 190 226Q237 185 322 185L297 95Q230 100 192 151Q153 105 69 93Z" fill="var(--sheet)"/>
 <path d="M190 226L192 151Q153 104 78 82L57 164Q141 175 190 226ZM190 226Q227 180 309 174L288 86Q223 99 192 151Z" fill="var(--sheet)"/>
 <path d="M191 223Q183 171 163 146Q173 150 189 162M195 218Q205 171 235 138" fill="url(#hatch)" stroke="none"/>
 <g stroke-width="1.25" opacity=".82">
  <path d="M90 106Q139 119 169 151M87 113Q131 126 151 146M84 123Q140 142 170 171M82 130Q143 152 159 170M80 137Q109 147 122 155M77 147Q126 161 165 194M70 154Q104 164 126 177"/>
  <path d="M213 157Q236 130 278 117M214 164Q239 140 269 129M216 174Q243 146 286 135M217 181Q243 156 278 146M232 178Q259 157 291 152M249 174Q266 165 291 160"/>
  <path d="M38 187Q125 200 173 226M328 197Q263 193 203 224M43 178Q113 178 166 212M315 180Q263 182 234 195"/>
 </g>
 <path d="M144 198Q133 192 121 189L97 239L113 232L121 246Z" fill="var(--marker)" stroke-width="1.9"/>
 <path d="M123 189Q138 143 160 130" stroke-width="1.4"/>
 <path d="M198 102L193 141L181 144M193 141L200 146M220 105L229 125L216 132M229 125L235 129" stroke-width="2.5"/>
 <path d="M244 105Q252 85 241 68Q229 46 207 49Q188 47 177 65L163 84Q143 99 110 97L67 81L113 113L85 107Q149 137 200 129Q234 126 244 105Z" fill="currentColor"/>
 <path d="M237 64L267 65L243 77Z" fill="var(--marker)"/>
 <path d="M163 89Q197 73 203 90Q208 113 160 113Q125 111 106 98Q139 102 163 89Z" fill="var(--marker)"/>
 <g stroke-width="1.6"><path d="M132 104Q158 104 175 92M150 108Q173 104 183 95M166 109Q184 105 191 98"/></g>
 <g fill="var(--sheet)" stroke="none"><circle cx="224" cy="64" r="5.8"/><path d="M213 118Q225 108 229 95Q229 109 213 118M125 116L161 122L138 120ZM181 76Q185 59 207 54Q189 62 181 76"/></g>
 <circle cx="226" cy="64" r="2" fill="currentColor"/>
 <path d="M257 67Q280 58 306 34M281 53Q296 34 286 21Q272 34 281 53M292 46Q307 48 324 36Q306 30 292 46M270 60Q283 75 301 58Q281 52 270 60" fill="var(--marker)" stroke-width="1.9"/>
 <path d="M149 72Q79 20 48 45Q34 61 58 66Q86 66 78 40Q72 23 45 21" stroke-width="1.4" stroke-dasharray="3 6"/>
</g>
<use href="#shine" x="144" y="43"/><use href="#shine" x="159" y="31" transform="translate(65 13) scale(.6)"/><use href="#shine" x="324" y="85"/><use href="#shine" x="33" y="118"/><use href="#shine" x="42" y="107" transform="translate(19 48) scale(.56)"/>
</svg>

</div>
<div class="tools">
<button id="all" aria-expanded="false" aria-controls="list"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M3 5h.5M3 10h.5M3 15h.5M7 5h10M7 10h10M7 15h10"/></svg><span></span></button>
<div class="track"></div>
<div class="turn"><span></span><button id="prev"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M12.5 4L6.5 10L12.5 16"/></svg></button><button id="next"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M7.5 4L13.5 10L7.5 16"/></svg></button></div>
</div><ol id="list" hidden></ol>
</section>`;
  anchor.before(host);
  const num=n=>String(n).padStart(2,"0");
  const total=picks.length;
  let i=0;
  const label=(zh,english)=>en?english:zh;
  const titleFor=s=>/[一-龥]/.test(s)?'《'+s+'》':s;
  const list=$('#list'), all=$('#all');
  function showAll(open){
    list.hidden=!open;
    all.setAttribute('aria-expanded',String(open));
    $('#all span').textContent=open?label('收起书摘','Collapse'):label('全部 '+total+' 条','All '+total);
  }
  function paint(){
   const [title,author,quote,highlight]=picks[i];
   const block=$('blockquote');
   block.lang=/[一-龥]/.test(quote)?'zh-CN':'en';
   block.classList.toggle('long',quote.length>(block.lang==='en'?104:43));
   const at=highlight ? quote.indexOf(highlight) : -1;
   block.textContent=quote;
   if(at>=0&&highlight){
    const mark=document.createElement('mark');
    mark.textContent=highlight;
    block.replaceChildren(quote.slice(0,at),mark,quote.slice(at+highlight.length));
   }
   $('.credit cite').textContent=titleFor(title);
   $('.author').textContent=author;
   $('.turn span').innerHTML='<b>'+num(i+1)+'</b> / '+num(total);
   root.querySelectorAll('[data-id]').forEach(b=>b.setAttribute('aria-current',String(+b.dataset.id===i)));
   $('.excerpt').classList.remove('fade');void block.offsetHeight;$('.excerpt').classList.add('fade');
  }
  function select(n){i=(n+total)%total;paint()}
  function render(){
   $('.stage').setAttribute('aria-label',label('书摘，左右方向键翻页','Highlights, use left and right arrow keys'));
   $('.feature').hidden=false;
   $('.tools').hidden=total===1;
   $('#prev').setAttribute('aria-label',label('上一条书摘','Previous highlight'));
   $('#next').setAttribute('aria-label',label('下一条书摘','Next highlight'));
   $('.track').replaceChildren();list.replaceChildren();
   picks.forEach(([name,author,q],k)=>{
    const dot=document.createElement('button');
    dot.dataset.id=k;
    dot.setAttribute('aria-label',num(k+1)+' · '+name);
    dot.onclick=()=>select(k);
    if(total<=18) $('.track').append(dot);
    const li=document.createElement('li'),b=document.createElement('button');
    b.dataset.id=k;
    b.innerHTML='<b></b><span><cite></cite><p></p></span>';
    b.querySelector('b').textContent=num(k+1);
    b.querySelector('cite').textContent=titleFor(name)+' · '+author;
    b.querySelector('p').textContent=q;
    b.onclick=()=>{select(k);showAll(false);all.focus({preventScroll:true});$('.feature').scrollIntoView({block:'nearest'})};
    li.append(b);list.append(li)
   });
   showAll(!list.hidden);paint()
  }
  all.onclick=()=>showAll(list.hidden);
  $('#prev').onclick=()=>select(i-1);$('#next').onclick=()=>select(i+1);
  root.addEventListener('keydown',e=>{
   if(!total||e.target.tagName==='SELECT'||e.metaKey||e.altKey||e.ctrlKey)return;
   if(e.key==='ArrowRight')select(i+1);
   if(e.key==='ArrowLeft')select(i-1);
   if(e.key==='Escape'&&!list.hidden){showAll(false);all.focus()}
  });
  let start;
  $('.stage').addEventListener('touchstart',e=>start=e.touches.length===1?e.touches[0]:null,{passive:true});
  $('.stage').addEventListener('touchend',e=>{
   if(!start||total<2)return;
   const t=e.changedTouches[0],dx=t.clientX-start.clientX;
   if(Math.abs(dx)>50&&Math.abs(dx)>Math.abs(t.clientY-start.clientY)*1.4)select(i+(dx>0?-1:1));
   start=null
  },{passive:true});
  render()
};
