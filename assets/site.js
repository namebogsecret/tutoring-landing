/* =========================================================================
   site.js — shared wiring for the content layer.
   Usage on links: <a data-cta="calendly">…</a>  (also: telegram, whatsapp,
   email, preply, linkedin, mainsite, video_physics, video_intro, book).
   Any element with [data-year] gets the current year. Elements with class
   .reveal fade in on scroll.
   ========================================================================= */
(function () {
  var CONTACT = {
    calendly:  "https://calendly.com/vladimir-podlevskikh/30min",
    telegram:  "https://t.me/VladimirPodlevskikh",
    whatsapp:  "https://wa.me/37455873402",
    email:     "vladimir@podlevskikh.com",
    linkedin:  "https://linkedin.com/in/vladimir-podlevskikh",
    preply:    "https://preply.in/VLADIMIR6EN2958527510",
    mainsite:  "https://podlevskikh.com",
    book:      "/#book",
    video_physics: "https://youtu.be/5ESCbijUaT4",
    video_intro:   "https://youtu.be/8dLVHqqmSD8"
  };

  // Оплаты на сайте нет (решение Vladimir 2026-08-19): уроки остаются платными,
  // но цена и оплата обсуждаются лично — сайт только знакомит и записывает.
  // Старые CTA с data-cta="paylink" ведут в блок записи, а не на checkout.

  function wire() {
    document.querySelectorAll('[data-cta]').forEach(function (el) {
      var key = el.getAttribute('data-cta');
      if (key === 'email') {
        var subj = el.getAttribute('data-subject') || 'Tutoring enquiry';
        el.href = 'mailto:' + CONTACT.email + '?subject=' + encodeURIComponent(subj);
      } else if (key === 'paylink') {
        el.href = CONTACT.book;
        el.removeAttribute('target');
        el.removeAttribute('rel');
      } else if (CONTACT[key]) {
        /* zayavka.js мог отработать раньше и уже подставить готовый ?text= — не стираем */
        if ((el.getAttribute('href') || '').indexOf(CONTACT[key] + '?text=') !== 0) el.href = CONTACT[key];
        if (key !== 'book' && /^https?:/.test(CONTACT[key])) { el.target = '_blank'; el.rel = 'noopener'; }
      }
    });
    document.querySelectorAll('[data-year]').forEach(function (el) {
      el.textContent = new Date().getFullYear();
    });
  }

  function reveal() {
    if (!('IntersectionObserver' in window)) {
      document.querySelectorAll('.reveal').forEach(function (el) { el.classList.add('in'); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { threshold: 0, rootMargin: '0px 0px -8% 0px' });   /* threshold 0: блок выше ~7 экранов никогда не набирал 12% и оставался невидимым на телефоне */
    document.querySelectorAll('.reveal').forEach(function (el) { io.observe(el); });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { wire(); reveal(); });
  } else { wire(); reveal(); }
})();

/* analytics: неблокирующая */
window.addEventListener("load",function(){try{window.goatcounter=window.goatcounter||{};window.goatcounter.path=function(p){return location.host+(p==="/"?"/index":p)};var s=document.createElement("script");s.async=true;s.src="https://stats.podlevskikh.com/count.js";s.setAttribute("data-goatcounter","https://stats.podlevskikh.com/count");s.onerror=function(){};document.body.appendChild(s)}catch(e){}});

/* CTA-события: неблокирующий пиксель, не мешает переходу по ссылке */
/* источник визита (first-touch): cookie pdl_ft (общая для сети), один раз за визит; уходит в &r= только у /cta-* */
var __pdlSrc=(function(){try{var K="pdl_ft",N="podlevskikh.com";
function inN(h){h=String(h||"").toLowerCase();return h===N||h.slice(-(N.length+1))==="."+N}
function rd(){try{if(inN(location.hostname)){var m=(document.cookie||"").match(/(?:^|;\s*)pdl_ft=([^;]*)/);return m?decodeURIComponent(m[1]):null}var v=window.sessionStorage.getItem(K);return v===null||v===undefined?null:String(v)}catch(e){return null}}
function wr(v){try{v=String(v).slice(0,200);if(inN(location.hostname)){document.cookie=K+"="+encodeURIComponent(v)+"; Path=/; SameSite=Lax"+(location.protocol==="https:"?"; Secure":"")+"; Domain=."+N}else{window.sessionStorage.setItem(K,v)}}catch(e){}}
function det(){try{var m=(location.search||"").match(/[?&]utm_source=([^&#]*)/);if(m){var u=decodeURIComponent(m[1].replace(/\+/g," ")).trim().toLowerCase();if(u)return u}
var ref=document.referrer||"",r=ref.match(/^https?:\/\/([^\/?#]*)([^?#]*)/i);if(r){var h=r[1].replace(/^.*@/,"").replace(/:\d+$/,"").toLowerCase();if(h&&!inN(h)&&h!==String(location.hostname).toLowerCase())return ref.match(/^https?:\/\/[^\/?#]*/i)[0]+r[2]}}catch(e){}return ""}
var s=rd();if(s===null){s=det();wr(s)}return s}catch(e){return ""}})();
document.addEventListener("click",function(ev){try{
  var a=ev.target.closest("a"); if(!a||!a.href) return;
  if(a.hasAttribute("data-sb-cta")) return; /* блоки StartBlock (напр. «записаться на разбор») считают себя сами — без дубля cta-calendly */
  var href=a.href, name=null;
  if(a.id==="zq-tg"||a.id==="zq-wa"){ /* мессенджеры первого экрана (#fs-lead): одно событие messenger-<канал>-<страница>[-from-<src>[-z<N>]] вместо telegram-personal и out-wa.me */
    var fb=a.closest("[data-page]"),fp=fb?fb.getAttribute("data-page"):"";
    if(/^[a-z0-9-]+$/.test(fp)) name="messenger-"+(a.id==="zq-tg"?"telegram-":"whatsapp-")+fp+(typeof window.pdlPathTail==="function"?window.pdlPathTail():"");
  }
  if(a.id==="zv-tg"||a.id==="zv-wa"){ /* мессенджеры у формы заявки (#zv-msgr): messenger-<канал>-zayavka-<выбранный экзамен|all>[-from-<src>[-z<N>]]; текст ссылки в событие не идёт */
    var sel=document.getElementById("zv-exam"),k=sel?sel.value:"";
    name="messenger-"+(a.id==="zv-tg"?"telegram":"whatsapp")+"-zayavka-"+(/^(ege|oge)-(physics|math|informatics)$/.test(k)?k:"all")+(typeof window.pdlPathTail==="function"?window.pdlPathTail():"");
  }
  if(name){}
  else if(/t\.me\/podlevskikh_consult_bot/.test(href)) name="telegram-consult";
  else if(/t\.me\/VladimirPodlevskikh/.test(href)) name="telegram-personal";
  else if(/calendly\.com/.test(href)) name="calendly";
  else if(a.hasAttribute("data-inf-entry") && /^(home|hub|ege-inf)$/.test(a.getAttribute("data-inf-entry"))) name="inf-python-entry-"+a.getAttribute("data-inf-entry"); /* вход «Репетитор по информатике (Python)» (главная, хаб, /ege-informatics/): cta-inf-python-entry-<home|hub|ege-inf>; класс cta-inf-python-entry — для cta30:tutor */
  else if(a.hasAttribute("data-hub-tile") && /^(oge|ege)-[a-z]+-\d{1,2}$/.test(a.getAttribute("data-hub-tile"))) name="hub-tile-"+a.getAttribute("data-hub-tile"); /* плитки заданий на хабах ЕГЭ/ОГЭ: cta-hub-tile-<экзамен>-<предмет>-<N>, источник — &r= (pdl_ft) */
  else if(a.hasAttribute("data-exam-hub") && /^(ege|oge)-(physics|math|informatics)$/.test(a.getAttribute("data-exam-hub"))) name="exam-hub-"+a.getAttribute("data-exam-hub"); /* хаб «Репетитор по экзамену»: выбор экзамена×предмета → cta-exam-hub-<экзамен>-<предмет>, источник — &r= (pdl_ft) */
  else if(a.hasAttribute("data-tutor-src") && /^(diag|paste)-/.test(a.getAttribute("data-tutor-src"))) name="to-tutor-"+a.getAttribute("data-tutor-src"); /* блок «диагностика за 10 минут»: data-tutor-src="diag-<slug>" → cta-to-tutor-diag-<slug>; блок «задача из ИИ»: paste-<slug> → cta-to-tutor-paste-<slug> (текст задачи в событие не идёт) */
  else if(a.hasAttribute("data-plan-src") && /^[a-z0-9-]+$/.test(a.getAttribute("data-plan-src"))) name="plan-from-"+a.getAttribute("data-plan-src"); /* блок «Свой недельный план» на страницах экзаменов: клик к prep-plan physics/exam/python → cta-plan-from-<slug страницы> */
  else if(a.hasAttribute("data-tutor-src") && /^pillar-/.test(a.getAttribute("data-tutor-src"))) name="to-tutor-"+a.getAttribute("data-tutor-src"); /* страницы экзаменов: pillar-<slug> → cta-to-tutor-pillar-<slug>, не в корзине answers */
  else if(a.hasAttribute("data-tutor-src") && /^task-(oge|ege)-[a-z]+-\d{1,2}$/.test(a.getAttribute("data-tutor-src"))) name="to-tutor-"+a.getAttribute("data-tutor-src"); /* посадочные «задание N»: «Записаться» task-oge-physics-21 → cta-to-tutor-task-oge-physics-21, не в корзине answers */
  else if(a.hasAttribute("data-tutor-src") && /^quiz-(ege|oge)-(physics|math|informatics)-(\d{1,2}|all)$/.test(a.getAttribute("data-tutor-src"))) name="to-tutor-"+a.getAttribute("data-tutor-src"); /* диагностика /diagnostika-zadaniy/: «Репетитор по заданию N» quiz-ege-physics-21 → cta-to-tutor-quiz-ege-physics-21 */
  else if(a.hasAttribute("data-tutor-src")) name="to-tutor-answers-"+a.getAttribute("data-tutor-src"); /* блок «разберём вашу задачу»: источник = slug страницы-ответа */
  else if(/\/exam-prep-online\/?($|[?#])/.test(href) && a.hostname===location.hostname) name="tutor-page";
  else if(/tutor\.podlevskikh\.com/.test(href) && location.host!=="tutor.podlevskikh.com") name="to-tutor";
  var path; if(name){path="/cta-"+name;}
  else if(a.hostname&&a.hostname!==location.hostname&&(a.protocol==="http:"||a.protocol==="https:")){path="/out-"+a.hostname;}
  else return;
  var p=location.host+path;
  var u="https://stats.podlevskikh.com/count?p="+encodeURIComponent(p)+"&e=true";
  if(name&&__pdlSrc){u+="&r="+encodeURIComponent(__pdlSrc)}
  if(navigator.sendBeacon){navigator.sendBeacon(u)}else{(new Image()).src=u}
}catch(e){}},true);

/* событие из других скриптов (заявка из формы #task-intake): тот же формат пути и источника, что у CTA выше */
window.pdlCta=function(name){try{
  var u="https://stats.podlevskikh.com/count?p="+encodeURIComponent(location.host+"/cta-"+name)+"&e=true";
  if(__pdlSrc){u+="&r="+encodeURIComponent(__pdlSrc)}
  if(navigator.sendBeacon){navigator.sendBeacon(u)}else{(new Image()).src=u}
}catch(e){}};

/* AI-рефереры: отдельное событие в GoatCounter, когда визит пришёл из ChatGPT / Claude
   (document.referrer или utm_source). Обычные рефереры GoatCounter пишет сам; это событие
   даёт готовую строку /ai-ref-<источник> для сводки. Неблокирующе, ошибки глотаются. */
(function(){try{
  var src=null, r=document.referrer||"", q=location.search||"";
  if(/(^|\/\/)(chatgpt\.com|chat\.openai\.com)(\/|$)/.test(r)||/[?&]utm_source=chatgpt\.com/.test(q)) src="chatgpt";
  else if(/(^|\/\/)claude\.ai(\/|$)/.test(r)||/[?&]utm_source=claude/.test(q)) src="claude";
  if(!src) return;
  var u="https://stats.podlevskikh.com/count?p="+encodeURIComponent(location.host+"/ai-ref-"+src)+"&e=true";
  window.addEventListener("load",function(){try{if(navigator.sendBeacon){navigator.sendBeacon(u)}else{(new Image()).src=u}}catch(e){}});
}catch(e){}})();
